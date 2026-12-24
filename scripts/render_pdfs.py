import json
import re
from pathlib import Path
from PIL import Image
import pypdfium2 as pdfium

PDF_DIR = Path("pdfs")
OUT_DIR = Path("pages")
MANIFEST_PATH = Path("media_index.json")
SCALE = 2.0  # ~144 DPI, crisp enough for ledger/maths reading without huge files


def parse_slug(stem: str):
    # Expected: <subject>-<year>-<source> e.g. accounts-2026-specimen
    parts = stem.lower().split("-")
    subject = parts[0] if len(parts) > 0 else "unknown"
    year = parts[1] if len(parts) > 1 else "unknown"
    source = "-".join(parts[2:]) if len(parts) > 2 else "unknown"
    return subject, year, source


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"papers": {}}

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))
    for pdf_path in pdf_files:
        slug = pdf_path.stem.lower()
        subject, year, source = parse_slug(slug)
        paper_out = OUT_DIR / slug
        paper_out.mkdir(parents=True, exist_ok=True)

        doc = pdfium.PdfDocument(str(pdf_path))
        page_count = len(doc)
        text_pages = []
        q_hits = {}

        for i in range(page_count):
            page = doc[i]
            bitmap = page.render(scale=SCALE)
            pil_img = bitmap.to_pil().convert("RGB")
            out_file = paper_out / f"p{i + 1:03d}.webp"
            pil_img.save(out_file, format="WEBP", quality=85, method=6)

            # Best-effort text-layer check (Specimen/CFQ have text; scanned PYQs won't)
            textpage = page.get_textpage()
            txt = textpage.get_text_range() or ""
            cleaned = " ".join(txt.split())
            if cleaned:
                text_pages.append(i + 1)
                for m in re.finditer(r"\bQuestion\s+(\d+)\b", cleaned, re.IGNORECASE):
                    q_num = m.group(1)
                    q_hits.setdefault(q_num, []).append(i + 1)

        manifest["papers"][slug] = {
            "pdf": str(pdf_path),
            "subject": subject,
            "year": year,
            "source": source,
            "page_count": page_count,
            "has_text_layer": len(text_pages) > 0,
            "ak_start_page": None,
            "q_text_hits": q_hits,
            "pages": [f"pages/{slug}/p{i + 1:03d}.webp" for i in range(page_count)],
        }

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Rendered {len(pdf_files)} PDFs into {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
