"""Standalone PDF OCR using macOS Live Text (VKCImageAnalyzer)."""

from __future__ import annotations

import platform
import tempfile
from collections.abc import Iterator
from pathlib import Path

import fitz
from pikepdf import Pdf

from common import Textbox, lang_codes_to_locales
from livetext import livetext_supported, ocr_image
from pdf_overlay import generate_text_overlay_pdf


def _check_supported() -> None:
    if not livetext_supported:
        version = platform.mac_ver()[0]
        raise RuntimeError(
            f"Live Text OCR requires macOS 13 (Ventura) or later (found {version})"
        )


def iter_pdf_page_textboxes(
    input_pdf: str | Path,
    *,
    languages: list[str] | None = None,
    dpi: int = 300,
) -> Iterator[tuple[int, list[Textbox]]]:
    """OCR each page and yield ``(page_index, textboxes)`` pairs."""
    _check_supported()

    input_pdf = Path(input_pdf)
    locales = lang_codes_to_locales(languages or ["eng"])

    render_doc = fitz.open(input_pdf)
    try:
        with tempfile.TemporaryDirectory() as tmpdir_name:
            tmpdir = Path(tmpdir_name)
            for page_index in range(len(render_doc)):
                fitz_page = render_doc[page_index]
                matrix = fitz.Matrix(dpi / 72, dpi / 72)
                pixmap = fitz_page.get_pixmap(matrix=matrix, alpha=False)
                image_path = tmpdir / f"page-{page_index:04d}.png"
                pixmap.save(image_path)

                textboxes = ocr_image(
                    image_path,
                    pixmap.width,
                    pixmap.height,
                    locales,
                )
                yield page_index, textboxes
    finally:
        render_doc.close()


def extract_pdf_text(
    input_pdf: str | Path,
    *,
    languages: list[str] | None = None,
    dpi: int = 300,
    page_separator: str = "\n\n",
) -> str:
    """OCR a PDF and return the extracted plain text."""
    pages: list[str] = []
    for _, textboxes in iter_pdf_page_textboxes(
        input_pdf, languages=languages, dpi=dpi
    ):
        pages.append("\n".join(tb.text for tb in textboxes))
    return page_separator.join(pages)


def ocr_pdf(
    input_pdf: str | Path,
    output_pdf: str | Path,
    *,
    languages: list[str] | None = None,
    dpi: int = 300,
) -> Path:
    """OCR a PDF and write a searchable copy with an invisible text layer.

    Args:
        input_pdf: Path to the input PDF.
        output_pdf: Path for the OCR'd output PDF.
        languages: ISO 639-2/Tesseract-style language codes (e.g. ``["eng"]``,
            ``["jpn"]``). Pass Apple locale codes directly if you prefer
            (e.g. ``["ja-JP"]``).
        dpi: Resolution used when rasterizing pages for OCR.

    Returns:
        Path to the written output PDF.
    """
    _check_supported()

    input_pdf = Path(input_pdf)
    output_pdf = Path(output_pdf)
    locales = lang_codes_to_locales(languages or ["eng"])

    render_doc = fitz.open(input_pdf)
    try:
        with Pdf.open(input_pdf) as pdf, tempfile.TemporaryDirectory() as tmpdir_name:
            tmpdir = Path(tmpdir_name)
            for page_index, page in enumerate(pdf.pages):
                fitz_page = render_doc[page_index]
                matrix = fitz.Matrix(dpi / 72, dpi / 72)
                pixmap = fitz_page.get_pixmap(matrix=matrix, alpha=False)
                image_path = tmpdir / f"page-{page_index:04d}.png"
                pixmap.save(image_path)

                textboxes = ocr_image(
                    image_path,
                    pixmap.width,
                    pixmap.height,
                    locales,
                )
                overlay_path = tmpdir / f"overlay-{page_index:04d}.pdf"
                generate_text_overlay_pdf(
                    (dpi, dpi),
                    pixmap.width,
                    pixmap.height,
                    textboxes,
                    overlay_path,
                )

                with Pdf.open(overlay_path) as overlay:
                    page.add_overlay(overlay.pages[0])

            pdf.save(output_pdf)
    finally:
        render_doc.close()

    return output_pdf


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="OCR a PDF with macOS Live Text")
    parser.add_argument("input_pdf", type=Path)
    parser.add_argument(
        "output_pdf",
        type=Path,
        nargs="?",
        help="Output PDF path (required unless --text-only is set)",
    )
    parser.add_argument(
        "-l",
        "--language",
        action="append",
        dest="languages",
        default=["eng"],
        help="OCR language code (repeatable, default: eng)",
    )
    parser.add_argument("--dpi", type=int, default=300, help="Render DPI (default: 300)")
    parser.add_argument(
        "-t",
        "--text-only",
        action="store_true",
        help="Print OCR text to stdout instead of creating a PDF",
    )
    args = parser.parse_args()

    if args.text_only:
        if args.output_pdf is not None:
            parser.error("output_pdf cannot be used with --text-only")
        sys.stdout.write(
            extract_pdf_text(
                args.input_pdf,
                languages=args.languages,
                dpi=args.dpi,
            )
        )
        if not sys.stdout.isatty():
            sys.stdout.write("\n")
    else:
        if args.output_pdf is None:
            parser.error("output_pdf is required unless --text-only is set")
        result = ocr_pdf(
            args.input_pdf,
            args.output_pdf,
            languages=args.languages,
            dpi=args.dpi,
        )
        print(f"Wrote {result}")
