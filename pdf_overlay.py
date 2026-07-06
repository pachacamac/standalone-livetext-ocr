# Adapted from ocrmypdf-appleocr (MIT License) / OCRmyPDF-EasyOCR (MIT License)

from __future__ import annotations

import math
from collections.abc import Iterable
from pathlib import Path

from pikepdf import (
    ContentStreamInstruction,
    Dictionary,
    Name,
    Operator,
    Pdf,
    unparse_content_stream,
)

from common import Textbox

FONT_PATH = Path(__file__).with_name("pdf.ttf")
GLYPHLESS_FONT = FONT_PATH.read_bytes()
CHAR_ASPECT = 2
FONT_NAME = Name("/f-0-0")


def register_glyphlessfont(pdf: Pdf):
    PLACEHOLDER = Name.Placeholder

    basefont = pdf.make_indirect(
        Dictionary(
            BaseFont=Name.GlyphLessFont,
            DescendantFonts=[PLACEHOLDER],
            Encoding=Name("/Identity-H"),
            Subtype=Name.Type0,
            ToUnicode=PLACEHOLDER,
            Type=Name.Font,
        )
    )
    cid_font_type2 = pdf.make_indirect(
        Dictionary(
            BaseFont=Name.GlyphLessFont,
            CIDToGIDMap=PLACEHOLDER,
            CIDSystemInfo=Dictionary(
                Ordering="Identity",
                Registry="Adobe",
                Supplement=0,
            ),
            FontDescriptor=PLACEHOLDER,
            Subtype=Name.CIDFontType2,
            Type=Name.Font,
            DW=1000 // CHAR_ASPECT,
        )
    )
    basefont.DescendantFonts = [cid_font_type2]
    cid_font_type2.CIDToGIDMap = pdf.make_stream(b"\x00\x01" * 65536)
    basefont.ToUnicode = pdf.make_stream(
        b"/CIDInit /ProcSet findresource begin\n"
        b"12 dict begin\n"
        b"begincmap\n"
        b"/CIDSystemInfo\n"
        b"<<\n"
        b" /Registry (Adobe)\n"
        b" /Ordering (UCS)\n"
        b" /Supplement 0\n"
        b">> def\n"
        b"/CMapName /Adobe-Identify-UCS def\n"
        b"/CMapType 2 def\n"
        b"1 begincodespacerange\n"
        b"<0000> \n"
        b"endcodespacerange\n"
        b"1 beginbfrange\n"
        b"<0000> <0000>\n"
        b"endbfrange\n"
        b"endcmap\n"
        b"CMapName currentdict /CMap defineresource pop\n"
        b"end\n"
        b"end\n"
    )
    font_descriptor = pdf.make_indirect(
        Dictionary(
            Ascent=1000,
            CapHeight=1000,
            Descent=-1,
            Flags=5,
            FontBBox=[0, 0, 1000 // CHAR_ASPECT, 1000],
            FontFile2=PLACEHOLDER,
            FontName=Name.GlyphLessFont,
            ItalicAngle=0,
            StemV=80,
            Type=Name.FontDescriptor,
        )
    )
    font_descriptor.FontFile2 = pdf.make_stream(GLYPHLESS_FONT)
    cid_font_type2.FontDescriptor = font_descriptor
    return basefont


class ContentStreamBuilder:
    def __init__(self, instructions=None):
        self._instructions = instructions or []

    def q(self):
        inst = [ContentStreamInstruction([], Operator("q"))]
        return ContentStreamBuilder(self._instructions + inst)

    def Q(self):
        inst = [ContentStreamInstruction([], Operator("Q"))]
        return ContentStreamBuilder(self._instructions + inst)

    def BT(self):
        inst = [ContentStreamInstruction([], Operator("BT"))]
        return ContentStreamBuilder(self._instructions + inst)

    def ET(self):
        inst = [ContentStreamInstruction([], Operator("ET"))]
        return ContentStreamBuilder(self._instructions + inst)

    def BDC(self, mctype: Name, mcid: int):
        inst = [ContentStreamInstruction([mctype, Dictionary(MCID=mcid)], Operator("BDC"))]
        return ContentStreamBuilder(self._instructions + inst)

    def EMC(self):
        inst = [ContentStreamInstruction([], Operator("EMC"))]
        return ContentStreamBuilder(self._instructions + inst)

    def Tf(self, font: Name, size: int):
        inst = [ContentStreamInstruction([font, size], Operator("Tf"))]
        return ContentStreamBuilder(self._instructions + inst)

    def Tm(self, a: float, b: float, c: float, d: float, e: float, f: float):
        inst = [ContentStreamInstruction([a, b, c, d, e, f], Operator("Tm"))]
        return ContentStreamBuilder(self._instructions + inst)

    def Tr(self, mode: int):
        inst = [ContentStreamInstruction([mode], Operator("Tr"))]
        return ContentStreamBuilder(self._instructions + inst)

    def Tz(self, scale: float):
        inst = [ContentStreamInstruction([scale], Operator("Tz"))]
        return ContentStreamBuilder(self._instructions + inst)

    def TJ(self, text):
        inst = [ContentStreamInstruction([[text.encode("utf-16be")]], Operator("TJ"))]
        return ContentStreamBuilder(self._instructions + inst)

    def add(self, other: ContentStreamBuilder):
        return ContentStreamBuilder(self._instructions + other._instructions)

    def build(self):
        return self._instructions


def generate_text_content_stream(
    results: Iterable[Textbox],
    scale: tuple[float, float],
    height: int,
):
    cs = ContentStreamBuilder()
    cs = cs.add(cs.q())
    for n, result in enumerate(results):
        text = result.text
        bbox = result.bb
        box_width = bbox.true_width() * scale[0]
        box_height = bbox.true_height() * scale[1]
        angle = -bbox.angle()
        ulx = bbox.ul.x * scale[0]
        uly = (height - bbox.ul.y) * scale[1]
        llx = bbox.ll.x * scale[0]
        lly = (height - bbox.ll.y) * scale[1]

        if len(text) == 0 or box_width <= 0 or box_height <= 0:
            continue

        if result.is_vertical:
            font_size = box_width
            stretch = 100.0 * box_height / len(text) / font_size * CHAR_ASPECT
            tm_args = (
                font_size * math.sin(angle),
                -font_size * math.cos(angle),
                font_size * math.cos(angle),
                -font_size * math.sin(angle),
                ulx,
                uly,
            )
        else:
            font_size = box_height
            stretch = 100.0 * box_width / len(text) / font_size * CHAR_ASPECT
            tm_args = (
                font_size * math.cos(angle),
                font_size * math.sin(angle),
                -font_size * math.sin(angle),
                font_size * math.cos(angle),
                llx,
                lly,
            )

        cs = cs.add(
            ContentStreamBuilder()
            .BT()
            .BDC(Name.Span, n)
            .Tr(3)
            .Tm(*tm_args)
            .Tf(FONT_NAME, 1)
            .Tz(stretch)
            .TJ(text)
            .EMC()
            .ET()
        )

    cs = cs.Q()
    return cs.build()


def generate_text_overlay_pdf(
    dpi: tuple[float, float],
    width: int,
    height: int,
    results: Iterable[Textbox],
    output_pdf: Path,
) -> Path:
    scale = 72.0 / dpi[0], 72.0 / dpi[1]

    with Pdf.new() as pdf:
        pdf.add_blank_page(page_size=(width * scale[0], height * scale[1]))
        pdf.pages[0].Resources = Dictionary(
            Font=Dictionary({str(FONT_NAME): register_glyphlessfont(pdf)})
        )
        cs = generate_text_content_stream(results, scale, height)
        pdf.pages[0].Contents = pdf.make_stream(unparse_content_stream(cs))
        pdf.save(output_pdf)

    return output_pdf
