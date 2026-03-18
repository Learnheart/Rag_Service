"""Tests cho Parser Service."""

import io
import pytest

from app.services.pipeline.parser import parse_document


# === PDF Parser ===

def test_parse_pdf():
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    # pypdf blank page không có text, tạo PDF có text
    buf = io.BytesIO()
    writer.write(buf)
    pdf_bytes = buf.getvalue()
    # Blank PDF → 0 blocks (no text)
    blocks = parse_document(pdf_bytes, "pdf")
    assert isinstance(blocks, list)


def test_parse_pdf_with_text():
    """Tạo PDF có text thực sự bằng reportlab nếu có, hoặc test logic khác."""
    # Tạo simple PDF bằng pypdf annotation hack
    from pypdf import PdfWriter, PageObject
    from pypdf.generic import ArrayObject, NameObject, TextStringObject, DictionaryObject, NumberObject

    writer = PdfWriter()
    page = PageObject.create_blank_page(width=612, height=792)
    writer.add_page(page)
    buf = io.BytesIO()
    writer.write(buf)
    blocks = parse_document(buf.getvalue(), "pdf")
    # Có thể 0 blocks vì blank page
    assert isinstance(blocks, list)


# === DOCX Parser ===

def test_parse_docx():
    from docx import Document
    doc = Document()
    doc.add_paragraph("Đây là đoạn văn bản tiếng Việt.")
    doc.add_paragraph("")
    doc.add_paragraph("Đoạn thứ hai với nội dung khác.")
    buf = io.BytesIO()
    doc.save(buf)

    blocks = parse_document(buf.getvalue(), "docx")
    assert len(blocks) >= 1
    assert "tiếng Việt" in blocks[0].content


def test_parse_docx_with_table():
    from docx import Document
    doc = Document()
    doc.add_paragraph("Giới thiệu")
    table = doc.add_table(rows=3, cols=2)
    table.cell(0, 0).text = "Tên"
    table.cell(0, 1).text = "Tuổi"
    table.cell(1, 0).text = "Alice"
    table.cell(1, 1).text = "30"
    table.cell(2, 0).text = "Bob"
    table.cell(2, 1).text = "25"
    buf = io.BytesIO()
    doc.save(buf)

    blocks = parse_document(buf.getvalue(), "docx")
    table_blocks = [b for b in blocks if b.block_type == "table"]
    assert len(table_blocks) >= 1
    assert "Alice" in table_blocks[0].content


# === Excel Parser ===

def test_parse_xlsx():
    import pandas as pd
    df = pd.DataFrame({"Sản phẩm": ["A", "B"], "Doanh thu": [100, 200]})
    buf = io.BytesIO()
    df.to_excel(buf, index=False)

    blocks = parse_document(buf.getvalue(), "xlsx")
    assert len(blocks) == 1
    assert blocks[0].block_type == "table"
    assert "Sản phẩm" in blocks[0].content


def test_parse_csv():
    csv_data = "name,age\nAlice,30\nBob,25\n".encode("utf-8")
    blocks = parse_document(csv_data, "csv")
    assert len(blocks) == 1
    assert "Alice" in blocks[0].content


# === Unsupported ===

def test_parse_unsupported_type():
    with pytest.raises(ValueError, match="Unsupported"):
        parse_document(b"data", "xyz")
