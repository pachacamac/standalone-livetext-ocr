# livetext-ocr

Standalone PDF OCR for macOS using Apple's **Live Text** engine (`VKCImageAnalyzer`).

Turn scanned PDFs into searchable documents, or extract plain text to stdout — no OCRmyPDF, no Tesseract, no cloud API.

## Requirements

- **macOS 13 (Ventura) or later**
- Python 3.10+

Live Text uses a private Apple API via PyObjC. This only works on Mac.

## Install

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Searchable PDF

Creates a copy of your PDF with an invisible text layer overlaid on each page. The original appearance is preserved; the text becomes selectable and searchable.

```bash
python ocr_pdf.py input.pdf output.pdf
python ocr_pdf.py scan.pdf output.pdf -l eng
python ocr_pdf.py manga.pdf output.pdf -l jpn
```

### Text only

Print OCR results to the terminal instead of writing a PDF:

```bash
python ocr_pdf.py input.pdf --text-only
python ocr_pdf.py input.pdf -t -l eng
```

### Options

| Flag | Description |
|------|-------------|
| `-l`, `--language` | OCR language code (repeatable). Default: `eng` |
| `-t`, `--text-only` | Print text to stdout; no output PDF |
| `--dpi` | Render resolution for OCR. Default: `300` |

## Python API

```python
from ocr_pdf import ocr_pdf, extract_pdf_text

# Searchable PDF
ocr_pdf("input.pdf", "output.pdf", languages=["eng"])

# Plain text
text = extract_pdf_text("input.pdf", languages=["jpn"])
print(text)
```

For lower-level access (per-page bounding boxes):

```python
from ocr_pdf import iter_pdf_page_textboxes

for page_index, textboxes in iter_pdf_page_textboxes("input.pdf", languages=["eng"]):
    for box in textboxes:
        print(page_index, box.text, box.bb)
```

## Supported languages

Pass Tesseract-style ISO 639-2 codes or Apple locale strings directly:

| Code | Language |
|------|----------|
| `eng` | English |
| `deu` | German |
| `fra` | French |
| `spa` | Spanish |
| `ita` | Italian |
| `por` | Portuguese |
| `jpn` | Japanese |
| `kor` | Korean |
| `chi_sim` | Chinese (Simplified) |
| `chi_tra` | Chinese (Traditional) |
| `rus` | Russian |
| `ukr` | Ukrainian |
| `ara` | Arabic |
| `tha` | Thai |
| `vie` | Vietnamese |
| `tur` | Turkish |
| `ind` | Indonesian |
| `pol` | Polish |
| `nld` | Dutch |
| `swe` | Swedish |
| `dan` | Danish |
| `nor` | Norwegian |
| `ces` | Czech |
| `ron` | Romanian |
| `msa` | Malay |

See `common.py` for the full mapping.

## How it works

1. Each PDF page is rasterized to an image (PyMuPDF)
2. macOS Live Text OCR runs on the image (`VKCImageAnalyzer`)
3. Either:
   - **PDF mode** — invisible text is embedded over the original pages (pikepdf + glyphless font)
   - **Text mode** — recognized lines are joined and printed

Live Text handles vertical CJK text layout better than the older Vision Framework OCR APIs.

## Project layout

```
livetext.py      # Live Text OCR for a single image
ocr_pdf.py       # PDF pipeline + CLI
pdf_overlay.py   # Invisible text layer generation
common.py        # Types and language mapping
pdf.ttf          # Glyphless font for invisible PDF text
```

## Credits

Adapted from [OCRmyPDF-AppleOCR](https://github.com/mkyt/OCRmyPDF-AppleOCR) by Masahiro Kiyota, with PDF overlay code derived from [OCRmyPDF-EasyOCR](https://github.com/ocrmypdf/OCRmyPDF-EasyOCR).

## License

MIT
