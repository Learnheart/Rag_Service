"""Parser Service — trích xuất nội dung từ file gốc.

Hỗ trợ Phase 2: PDF, DOCX, Excel (XLSX/CSV).
"""

import csv
import io
import logging

from app.services.pipeline.models import ContentBlock

logger = logging.getLogger(__name__)

# Mapping file type → parser function
_FILE_TYPE_MAP = {
    "pdf": "pdf",
    "docx": "document",
    "doc": "document",
    "xlsx": "spreadsheet",
    "xls": "spreadsheet",
    "csv": "spreadsheet",
    "html": "html",
    "htm": "html",
    "py": "code",
    "js": "code",
    "ts": "code",
    "java": "code",
    "go": "code",
    "cpp": "code",
    "c": "code",
    "rb": "code",
    "rs": "code",
    "php": "code",
    "sql": "code",
    "sh": "code",
    "yaml": "code",
    "yml": "code",
    "json": "code",
    "xml": "code",
    "md": "document",
    "txt": "plaintext",
}


def parse_document(file_data: bytes, file_type: str, config: dict | None = None) -> list[ContentBlock]:
    """Parse file data thành danh sách ContentBlock."""
    category = _FILE_TYPE_MAP.get(file_type)
    if category is None:
        raise ValueError(f"Unsupported file type: {file_type}")

    parser_fn = _PARSERS[category]
    blocks = parser_fn(file_data, config or {})
    logger.info(f"Parsed {file_type} → {len(blocks)} content blocks")
    return blocks


# === PDF Parser ===

def _parse_pdf(file_data: bytes, config: dict) -> list[ContentBlock]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(file_data))
    blocks = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text and text.strip():
            blocks.append(ContentBlock(
                content=text.strip(),
                page=i + 1,
                block_type="text",
                metadata={"source_page": i + 1},
            ))
    return blocks


# === DOCX Parser ===

def _parse_docx(file_data: bytes, config: dict) -> list[ContentBlock]:
    from docx import Document

    doc = Document(io.BytesIO(file_data))
    blocks = []
    current_text = []
    block_idx = 0

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            if current_text:
                blocks.append(ContentBlock(
                    content="\n".join(current_text),
                    block_type="text",
                    metadata={"block_index": block_idx},
                ))
                current_text = []
                block_idx += 1
            continue
        current_text.append(text)

    if current_text:
        blocks.append(ContentBlock(
            content="\n".join(current_text),
            block_type="text",
            metadata={"block_index": block_idx},
        ))

    # Trích xuất tables
    for i, table in enumerate(doc.tables):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(cells)
        if rows:
            # Chuyển thành markdown table
            header = rows[0]
            md = "| " + " | ".join(header) + " |\n"
            md += "| " + " | ".join(["---"] * len(header)) + " |\n"
            for row in rows[1:]:
                # Pad row nếu thiếu cells
                padded = row + [""] * (len(header) - len(row))
                md += "| " + " | ".join(padded[:len(header)]) + " |\n"
            blocks.append(ContentBlock(
                content=md.strip(),
                block_type="table",
                metadata={"table_index": i},
            ))

    return blocks


# === Excel/CSV Parser ===

def _parse_spreadsheet(file_data: bytes, config: dict) -> list[ContentBlock]:
    import pandas as pd

    blocks = []

    # Thử CSV trước (kiểm tra xem có decode được UTF-8 không)
    is_csv = False
    try:
        text = file_data.decode("utf-8")
        # Heuristic: CSV thường có dấu phẩy hoặc tab ở dòng đầu
        first_line = text.split("\n")[0] if text else ""
        if "," in first_line or "\t" in first_line:
            is_csv = True
    except UnicodeDecodeError:
        pass

    if is_csv:
        df = pd.read_csv(io.StringIO(text))
        if not df.empty:
            md = df.to_markdown(index=False)
            blocks.append(ContentBlock(
                content=md,
                block_type="table",
                metadata={"rows": len(df), "cols": len(df.columns)},
            ))
        return blocks

    # Excel (XLSX/XLS)
    try:
        xls = pd.ExcelFile(io.BytesIO(file_data))
        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name)
            if df.empty:
                continue
            md = df.to_markdown(index=False)
            blocks.append(ContentBlock(
                content=md,
                block_type="table",
                metadata={"sheet_name": sheet_name, "rows": len(df), "cols": len(df.columns)},
            ))
    except Exception as e:
        raise ValueError(f"Cannot parse spreadsheet: {e}")

    return blocks


# === HTML Parser ===

def _parse_html(file_data: bytes, config: dict) -> list[ContentBlock]:
    from bs4 import BeautifulSoup

    try:
        text = file_data.decode("utf-8")
    except UnicodeDecodeError:
        text = file_data.decode("latin-1")

    soup = BeautifulSoup(text, "lxml")

    # Loại bỏ script, style, nav, footer
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    blocks = []

    # Trích xuất tables
    for i, table in enumerate(soup.find_all("table")):
        rows = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if cells:
                rows.append(cells)
        if rows:
            header = rows[0]
            md = "| " + " | ".join(header) + " |\n"
            md += "| " + " | ".join(["---"] * len(header)) + " |\n"
            for row in rows[1:]:
                padded = row + [""] * (len(header) - len(row))
                md += "| " + " | ".join(padded[:len(header)]) + " |\n"
            blocks.append(ContentBlock(content=md.strip(), block_type="table", metadata={"table_index": i}))
        table.decompose()

    # Trích xuất code blocks
    for i, code in enumerate(soup.find_all(["pre", "code"])):
        code_text = code.get_text()
        if code_text.strip() and len(code_text.strip()) > 20:
            blocks.append(ContentBlock(content=code_text.strip(), block_type="text", metadata={"code_block": i}))
            code.decompose()

    # Text còn lại
    main_text = soup.get_text(separator="\n")
    # Clean up whitespace
    lines = [line.strip() for line in main_text.split("\n") if line.strip()]
    if lines:
        blocks.insert(0, ContentBlock(content="\n".join(lines), block_type="text"))

    return blocks


# === Code Parser ===

def _parse_code(file_data: bytes, config: dict) -> list[ContentBlock]:
    try:
        text = file_data.decode("utf-8")
    except UnicodeDecodeError:
        text = file_data.decode("latin-1")

    if not text.strip():
        return []

    return [ContentBlock(
        content=text,
        block_type="text",  # Segmenter sẽ detect là CODE
        metadata={"is_source_code": True},
    )]


# === Plaintext Parser ===

def _parse_plaintext(file_data: bytes, config: dict) -> list[ContentBlock]:
    try:
        text = file_data.decode("utf-8")
    except UnicodeDecodeError:
        text = file_data.decode("latin-1")

    if not text.strip():
        return []

    return [ContentBlock(content=text.strip(), block_type="text")]


_PARSERS = {
    "pdf": _parse_pdf,
    "document": _parse_docx,
    "spreadsheet": _parse_spreadsheet,
    "html": _parse_html,
    "code": _parse_code,
    "plaintext": _parse_plaintext,
}
