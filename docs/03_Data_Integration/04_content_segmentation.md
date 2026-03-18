# Đặc tả Phân đoạn Nội dung (Content Segmentation)

[CẬP NHẬT: 15/03/2026]

---

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
- [2. Vị trí trong Pipeline](#2-vị-trí-trong-pipeline)
- [3. Các loại nội dung hỗ trợ](#3-các-loại-nội-dung-hỗ-trợ)
- [4. Phương pháp phát hiện](#4-phương-pháp-phát-hiện)
  - [4.1 Phase 1 — Rule-based Detection](#41-phase-1--rule-based-detection)
  - [4.2 Phase 2 — ML-enhanced Detection](#42-phase-2--ml-enhanced-detection)
- [5. Xử lý ranh giới giữa các đoạn](#5-xử-lý-ranh-giới-giữa-các-đoạn)
- [6. Đầu ra của Content Segmenter](#6-đầu-ra-của-content-segmenter)
- [7. Ánh xạ Content Type → Chunking Strategy & Embedding Model](#7-ánh-xạ-content-type--chunking-strategy--embedding-model)
- [8. Quy trình xử lý chi tiết](#8-quy-trình-xử-lý-chi-tiết)
- [9. Các trường hợp đặc biệt (Edge Cases)](#9-các-trường-hợp-đặc-biệt-edge-cases)
- [10. Cấu hình & Tùy chỉnh](#10-cấu-hình--tùy-chỉnh)

---

## 1. Tổng quan

Content Segmenter là module chịu trách nhiệm **nhận diện và phân loại** các đoạn nội dung khác nhau trong một tài liệu. Đây là bước quan trọng nằm giữa Parser và Chunker trong Ingestion Pipeline, đảm bảo mỗi đoạn nội dung được xử lý bằng chiến lược chunking và embedding model phù hợp nhất.

**Tại sao cần Content Segmenter?**

Một tài liệu thực tế thường chứa nhiều loại nội dung khác nhau: đoạn văn bản giải thích xen kẽ với bảng số liệu, đoạn code minh họa, chú thích ảnh. Nếu xử lý tất cả bằng cùng một strategy, chất lượng chunking và embedding sẽ giảm đáng kể — đặc biệt với dữ liệu bảng và code.

**Mục tiêu:**

- Tự động nhận diện loại nội dung trong mỗi đoạn
- Gắn nhãn `content_type` cho mỗi segment
- Giữ nguyên ngữ cảnh tại ranh giới giữa các loại nội dung
- Chi phí thấp, latency thấp, kết quả xác định (deterministic)

---

## 2. Vị trí trong Pipeline

```
┌────────────────────────────────────────────────────────────────────┐
│                     INGESTION PIPELINE                             │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ┌──────────┐    ┌──────────────────┐    ┌──────────────────┐    │
│  │  Parser  │───▶│ Content Segmenter│───▶│  Chunker Service │    │
│  │  Service │    │                  │    │                  │    │
│  └──────────┘    └──────────────────┘    └──────────────────┘    │
│       │                   │                       │               │
│       ▼                   ▼                       ▼               │
│  Nội dung thô       Danh sách segments      Danh sách chunks    │
│  (text/structured)  với content_type label   sẵn sàng embedding  │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

**Đầu vào:** Nội dung đã trích xuất từ Parser Service (text thuần, HTML, AST, JSON)

**Đầu ra:** Danh sách các segment, mỗi segment gồm nội dung + nhãn `content_type` + metadata vị trí

---

## 3. Các loại nội dung hỗ trợ

| Content Type | Label | Mô tả | Ví dụ |
|---|---|---|---|
| Văn bản thuần | `TEXT` | Đoạn văn, tiêu đề, danh sách, bullet points | Mô tả sản phẩm, hướng dẫn sử dụng, bài viết |
| Bảng biểu / Dữ liệu có cấu trúc | `TABLE` | Dữ liệu dạng bảng với hàng và cột | Bảng tài chính, danh sách nhân sự, so sánh sản phẩm |
| Mã nguồn | `CODE` | Đoạn code, script, cấu hình | Hàm Python, SQL query, YAML config |
| Chú thích ảnh / Văn bản OCR | `IMAGE_TEXT` | Văn bản trích xuất từ hình ảnh qua OCR/VLM | Chú thích hình, text trên screenshot, biểu đồ |
| Hỗn hợp | `MIXED` | Tài liệu chứa nhiều loại xen kẽ mà không thể tách rõ ràng | Trang tài liệu có cả text, bảng nhỏ, và code snippet |

---

## 4. Phương pháp phát hiện

### 4.1 Phase 1 — Rule-based Detection

**Ưu tiên sử dụng** trong phiên bản đầu vì: chi phí thấp, latency thấp, kết quả xác định (deterministic), không cần training data.

#### Quy tắc phát hiện theo nguồn dữ liệu

**Từ HTML (Parser output cho PDF/DOCX/HTML):**

| Dấu hiệu (Structural Cue) | Content Type được gán | Độ tin cậy |
|---|---|---|
| Thẻ `<table>`, `<thead>`, `<tbody>`, `<tr>`, `<td>` | `TABLE` | Cao |
| Thẻ `<code>`, `<pre>`, `<samp>` | `CODE` | Cao |
| Thẻ `<p>`, `<h1>`-`<h6>`, `<ul>`, `<ol>`, `<li>` | `TEXT` | Cao |
| Thẻ `<img>` với `alt` text hoặc `<figcaption>` | `IMAGE_TEXT` | Cao |
| Không có thẻ đặc biệt — nội dung hỗn hợp | `MIXED` | Trung bình |

**Từ PDF Layout Analysis:**

| Dấu hiệu | Content Type được gán | Phương pháp phát hiện |
|---|---|---|
| Bounding boxes tạo thành lưới đều (grid) | `TABLE` | Phân tích tọa độ bounding box |
| Font monospace + indentation đều | `CODE` | Phân tích font metadata |
| Font thay đổi, khoảng cách dòng bình thường | `TEXT` | Mặc định khi không khớp rule khác |
| Vùng có hình ảnh + text nhỏ bên dưới | `IMAGE_TEXT` | Phân tích vùng ảnh + proximity |

**Từ File Metadata:**

| Loại file | Content Type mặc định | Ghi chú |
|---|---|---|
| `.xlsx`, `.xls`, `.csv` | `TABLE` | Toàn bộ file là dữ liệu bảng |
| `.py`, `.js`, `.java`, `.go`, v.v. | `CODE` | Toàn bộ file là mã nguồn |
| `.png`, `.jpg` (qua VLM/OCR) | `IMAGE_TEXT` | Toàn bộ output là text từ ảnh |
| `.mp3`, `.wav` (qua Whisper) | `TEXT` | Phiên âm luôn là text thuần |
| `.pdf`, `.docx`, `.html` | Phân tích nội bộ | Cần phân tích cấu trúc bên trong |

#### Luồng quyết định Rule-based

```
Nội dung từ Parser
        │
        ├── File type = spreadsheet?
        │   └── ✅ → Toàn bộ = TABLE
        │
        ├── File type = code?
        │   └── ✅ → Toàn bộ = CODE
        │
        ├── File type = image (qua VLM/OCR)?
        │   └── ✅ → Toàn bộ = IMAGE_TEXT
        │
        ├── File type = audio (qua Whisper)?
        │   └── ✅ → Toàn bộ = TEXT
        │
        └── File type = pdf/docx/html?
            └── Phân tích cấu trúc nội bộ:
                │
                ├── Quét từng block/section
                │   ├── Tìm thấy <table> / grid pattern? → TABLE
                │   ├── Tìm thấy <code> / monospace font? → CODE
                │   ├── Tìm thấy <img> + caption? → IMAGE_TEXT
                │   └── Còn lại → TEXT
                │
                └── Nếu tài liệu có > 1 loại → đánh dấu các vùng riêng
                    hoặc MIXED nếu không tách được
```

---

### 4.2 Phase 2 — ML-enhanced Detection

**Trạng thái:** Tùy chọn (optional) — bổ sung cho Phase 1 khi gặp edge cases.

**Khi nào cần ML?**

Rule-based không xử lý tốt các trường hợp:
- Bảng được format bằng spaces/tabs thay vì HTML tags hoặc bounding boxes
- Code inline nằm xen kẽ trong đoạn văn mà không có thẻ `<code>`
- Dữ liệu có cấu trúc nhưng không dùng format bảng truyền thống (ví dụ: key-value pairs)

**Giải pháp:** Lightweight text classifier

| Tham số | Chi tiết |
|---|---|
| Kiến trúc | Classifier nhẹ (ví dụ: FastText hoặc small transformer) |
| Đầu vào | Đoạn text + context xung quanh |
| Đầu ra | Xác suất cho mỗi content_type |
| Threshold | Nếu confidence > 0.8 → dùng kết quả ML; ngược lại → fallback về rule-based |
| Latency mục tiêu | < 50ms / đoạn |

**Luồng kết hợp Phase 1 + Phase 2:**

```
Nội dung
   │
   ▼
Phase 1: Rule-based
   │
   ├── Confidence cao (khớp rule rõ ràng)
   │   └── ✅ Gán content_type → hoàn thành
   │
   └── Confidence thấp (ambiguous / không khớp rule)
       │
       ▼
   Phase 2: ML Classifier
       │
       ├── Confidence > 0.8
       │   └── ✅ Gán content_type từ ML → hoàn thành
       │
       └── Confidence ≤ 0.8
           └── Fallback → gán TEXT (mặc định an toàn)
```

---

## 5. Xử lý ranh giới giữa các đoạn

### Vấn đề ranh giới (Boundary Problem)

Khi tài liệu có nhiều loại nội dung, ranh giới giữa chúng thường không rõ ràng. Ví dụ:

```
[Đoạn văn giải thích bảng phía dưới...]     ← TEXT
[Caption: Bảng 1 - Doanh thu theo quý]      ← Ranh giới
[═══════════════════════════════════]
[| Quý  | Doanh thu | Tăng trưởng |]         ← TABLE
[| Q1   | 100 tỷ    | 10%         |]
[| Q2   | 120 tỷ    | 20%         |]
[═══════════════════════════════════]
[Như bảng trên cho thấy, doanh thu...]       ← TEXT
```

### Giải pháp: Overlap Context

Khi phát hiện ranh giới giữa 2 loại nội dung khác nhau, hệ thống **giữ overlap context** để bảo toàn ngữ cảnh:

| Quy tắc | Mô tả |
|---|---|
| Text trước Table | Segment TEXT bao gồm 1-2 câu cuối → Segment TABLE bao gồm caption/header text phía trên |
| Text trước Code | Segment TEXT bao gồm câu mô tả → Segment CODE bao gồm comment/description phía trên |
| Table trước Text | Segment TABLE giữ nguyên → Segment TEXT bao gồm 1-2 câu đầu sau bảng |
| Giữa 2 đoạn cùng loại | Không cần overlap đặc biệt (chunker sẽ xử lý overlap) |

### Ví dụ Overlap Context

Với tài liệu ở ví dụ trên:

**Segment 1 (TEXT):**
```json
{
  "content": "Đoạn văn giải thích bảng phía dưới...",
  "content_type": "TEXT",
  "context_after": "Caption: Bảng 1 - Doanh thu theo quý"
}
```

**Segment 2 (TABLE):**
```json
{
  "content": "| Quý | Doanh thu | Tăng trưởng |\n| Q1 | 100 tỷ | 10% |\n| Q2 | 120 tỷ | 20% |",
  "content_type": "TABLE",
  "context_before": "Caption: Bảng 1 - Doanh thu theo quý",
  "context_after": "Như bảng trên cho thấy, doanh thu..."
}
```

**Segment 3 (TEXT):**
```json
{
  "content": "Như bảng trên cho thấy, doanh thu...",
  "content_type": "TEXT",
  "context_before": "| Q2 | 120 tỷ | 20% |"
}
```

---

## 6. Đầu ra của Content Segmenter

### Cấu trúc một Segment

Mỗi segment output bao gồm các trường:

```json
{
  "segment_id": "seg_001",
  "content": "Nội dung đoạn text, bảng, hoặc code...",
  "content_type": "TEXT",
  "source_location": {
    "page": 5,
    "position": {
      "start": 1200,
      "end": 1850
    }
  },
  "context_before": "1-2 câu văn bản trước segment này (overlap context)",
  "context_after": "1-2 câu văn bản sau segment này (overlap context)",
  "detection_method": "rule_based",
  "confidence": 0.95
}
```

### Mô tả các trường

| Trường | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `segment_id` | `string` | Có | Định danh duy nhất segment trong document |
| `content` | `string` | Có | Nội dung văn bản của segment |
| `content_type` | `string` | Có | Nhãn loại: `TEXT`, `TABLE`, `CODE`, `IMAGE_TEXT`, `MIXED` |
| `source_location.page` | `integer` | Có | Trang chứa segment (bắt đầu từ 1) |
| `source_location.position.start` | `integer` | Có | Vị trí ký tự bắt đầu trong tài liệu |
| `source_location.position.end` | `integer` | Có | Vị trí ký tự kết thúc trong tài liệu |
| `context_before` | `string` | Không | 1-2 câu trước segment (nếu có ranh giới với loại khác) |
| `context_after` | `string` | Không | 1-2 câu sau segment (nếu có ranh giới với loại khác) |
| `detection_method` | `string` | Có | Phương pháp phát hiện: `rule_based`, `ml_classifier`, `file_metadata` |
| `confidence` | `float` | Có | Độ tin cậy của phát hiện (0.0 - 1.0) |

### Ví dụ đầu ra đầy đủ

Một tài liệu PDF 3 trang có cả text, bảng, và code:

```json
{
  "document_id": "doc_hash_abc",
  "total_segments": 5,
  "segments": [
    {
      "segment_id": "seg_001",
      "content": "Hệ thống RAG Service QuickWin được thiết kế để xử lý nhiều loại tài liệu...",
      "content_type": "TEXT",
      "source_location": { "page": 1, "position": { "start": 0, "end": 850 } },
      "context_before": null,
      "context_after": "Bảng sau đây tổng hợp các thành phần chính:",
      "detection_method": "rule_based",
      "confidence": 0.98
    },
    {
      "segment_id": "seg_002",
      "content": "| Thành phần | Công nghệ | Vai trò |\n| API | FastAPI | Framework |\n| DB | PostgreSQL | Metadata |",
      "content_type": "TABLE",
      "source_location": { "page": 1, "position": { "start": 851, "end": 1200 } },
      "context_before": "Bảng sau đây tổng hợp các thành phần chính:",
      "context_after": "Chi tiết cài đặt được trình bày trong đoạn code sau:",
      "detection_method": "rule_based",
      "confidence": 0.99
    },
    {
      "segment_id": "seg_003",
      "content": "def create_knowledge_base(name: str, user_id: str):\n    kb = KnowledgeBase(name=name, owner=user_id)\n    db.session.add(kb)\n    return kb",
      "content_type": "CODE",
      "source_location": { "page": 2, "position": { "start": 1201, "end": 1500 } },
      "context_before": "Chi tiết cài đặt được trình bày trong đoạn code sau:",
      "context_after": null,
      "detection_method": "rule_based",
      "confidence": 0.97
    },
    {
      "segment_id": "seg_004",
      "content": "Kết quả kiểm thử cho thấy hệ thống đạt được hiệu năng mong đợi...",
      "content_type": "TEXT",
      "source_location": { "page": 2, "position": { "start": 1501, "end": 2200 } },
      "context_before": null,
      "context_after": null,
      "detection_method": "rule_based",
      "confidence": 0.95
    },
    {
      "segment_id": "seg_005",
      "content": "[Text trích xuất từ biểu đồ hiệu năng: P50 = 3.2s, P95 = 8.5s, P99 = 12.1s]",
      "content_type": "IMAGE_TEXT",
      "source_location": { "page": 3, "position": { "start": 2201, "end": 2400 } },
      "context_before": "Biểu đồ hiệu năng:",
      "context_after": null,
      "detection_method": "rule_based",
      "confidence": 0.90
    }
  ]
}
```

---

## 7. Ánh xạ Content Type → Chunking Strategy & Embedding Model

Mỗi `content_type` được ánh xạ đến chiến lược chunking và embedding model cụ thể:

| Content Type | Chunking Strategy | Tham số Chunking chính | Embedding Model | Milvus Collection | ES Index |
|---|---|---|---|---|---|
| `TEXT` | `recursive_semantic` | 512 tokens, overlap 50 | jinaai-v3 | `kb_text` | `kb_text_keyword` |
| `TABLE` | `row_group` | 20 rows/chunk, overlap 2 rows | embed-multilingual-v3.0 | `kb_table` | `kb_table_keyword` |
| `CODE` | `ast_semantic` | function-level, max 1000 tokens | voyage_code | `kb_code` | `kb_code_keyword` |
| `IMAGE_TEXT` | `recursive_semantic` | 512 tokens, overlap 50 | jinaai-v3 | `kb_text` | `kb_text_keyword` |
| `MIXED` | `adaptive` | Tự động phát hiện boundary | Theo segment sau khi tách | Tùy segment | Tùy segment |

**Ghi chú về MIXED:**

- Khi content_type là `MIXED`, Chunker Service sẽ cố gắng tách thành các sub-segment nhỏ hơn
- Mỗi sub-segment được áp dụng strategy phù hợp
- Nếu không tách được, fallback về strategy `TEXT` (recursive_semantic)

---

## 8. Quy trình xử lý chi tiết

### Bước 1: Nhận đầu vào từ Parser

```
Parser Service output:
├── Nội dung đã trích xuất (text/HTML/AST/JSON)
├── Thông tin file metadata (file_type, file_size, page_count)
└── Structural hints (HTML tags, bounding boxes, font info)
```

### Bước 2: Phân loại cấp file

Kiểm tra file type để xác định có cần phân tích nội bộ hay không:

```python
# Pseudo-code
if file_type in ['xlsx', 'xls', 'csv']:
    return [Segment(content=all_content, type='TABLE')]
elif file_type in ['py', 'js', 'java', 'go', ...]:
    return [Segment(content=all_content, type='CODE')]
elif file_type in ['png', 'jpg', 'jpeg']:
    return [Segment(content=all_content, type='IMAGE_TEXT')]
elif file_type in ['mp3', 'wav', 'flac']:
    return [Segment(content=all_content, type='TEXT')]
else:
    # pdf, docx, html → cần phân tích cấu trúc nội bộ
    return analyze_internal_structure(content, structural_hints)
```

### Bước 3: Phân tích cấu trúc nội bộ (cho PDF/DOCX/HTML)

```
Quét nội dung theo block/section:
│
├── Block chứa HTML table tags?
│   └── Tạo segment TABLE
│
├── Block chứa code tags hoặc monospace font?
│   └── Tạo segment CODE
│
├── Block là image caption / OCR text?
│   └── Tạo segment IMAGE_TEXT
│
├── Block là text bình thường?
│   └── Tạo segment TEXT
│
└── Block không rõ ràng?
    ├── Phase 2 ML bật? → Gọi classifier
    └── Phase 2 ML tắt? → Mặc định TEXT
```

### Bước 4: Xử lý ranh giới và overlap

Với mỗi cặp segment liền kề có content_type khác nhau:
- Thêm `context_before` cho segment sau (1-2 câu cuối của segment trước)
- Thêm `context_after` cho segment trước (1-2 câu đầu của segment sau)

### Bước 5: Trả kết quả

Trả danh sách segments với đầy đủ thông tin cho Chunker Service.

---

## 9. Các trường hợp đặc biệt (Edge Cases)

### Bảng format bằng spaces/tabs

| Vấn đề | Giải pháp |
|---|---|
| Bảng không dùng HTML/border mà căn cột bằng spaces | Phase 2 ML classifier phát hiện pattern cột đều |
| Dữ liệu CSV nhúng trong text | Phát hiện qua ký tự phân cách lặp lại (comma, tab, pipe) |

### Code inline trong văn bản

| Vấn đề | Giải pháp |
|---|---|
| Đoạn code ngắn nằm trong câu văn (ví dụ: `print("hello")`) | Giữ nguyên trong segment TEXT — quá nhỏ để tách riêng |
| Block code dài (> 3 dòng) không có thẻ `<code>` | Phát hiện qua indentation đều + syntax patterns |

### Tài liệu một loại duy nhất

| Vấn đề | Giải pháp |
|---|---|
| PDF chỉ chứa text thuần | Trả 1 segment duy nhất với type `TEXT` |
| Excel file | Trả 1 segment duy nhất với type `TABLE` |
| Source code file | Trả 1 segment duy nhất với type `CODE` |

### Tài liệu rỗng hoặc quá ngắn

| Vấn đề | Giải pháp |
|---|---|
| Nội dung rỗng sau khi parse | Trả danh sách segments rỗng, document status → `FAILED` |
| Nội dung < 10 ký tự | Trả 1 segment `TEXT`, ghi warning log |

### Ranh giới không rõ ràng

| Vấn đề | Giải pháp |
|---|---|
| Text và table xen kẽ liên tục trên 1 trang | Tách thành nhiều segment nhỏ, mỗi segment một loại |
| Không thể xác định loại | Mặc định gán `TEXT` — strategy an toàn nhất |

---

## 10. Cấu hình & Tùy chỉnh

### Cấu hình mặc định

```json
{
  "content_segmenter": {
    "enabled": true,
    "phase": 1,
    "rule_based": {
      "html_detection": true,
      "pdf_layout_analysis": true,
      "file_metadata_detection": true,
      "min_segment_length": 10
    },
    "ml_enhanced": {
      "enabled": false,
      "model_path": "models/content_classifier_v1",
      "confidence_threshold": 0.8,
      "fallback_type": "TEXT"
    },
    "boundary_handling": {
      "overlap_context": true,
      "context_sentences_before": 2,
      "context_sentences_after": 2
    }
  }
}
```

### Tham số tùy chỉnh cho Power Users

| Tham số | Mặc định | Mô tả |
|---|---|---|
| `enabled` | `true` | Bật/tắt Content Segmenter (nếu tắt, toàn bộ content mặc định là TEXT) |
| `phase` | `1` | Phase phát hiện: `1` (rule-based only) hoặc `2` (rule-based + ML) |
| `min_segment_length` | `10` | Số ký tự tối thiểu cho 1 segment (đoạn ngắn hơn sẽ merge vào segment liền kề) |
| `overlap_context` | `true` | Bật/tắt overlap context tại ranh giới |
| `context_sentences_before` | `2` | Số câu context trước segment |
| `context_sentences_after` | `2` | Số câu context sau segment |
| `confidence_threshold` | `0.8` | Ngưỡng tin cậy cho ML classifier (Phase 2) |
| `fallback_type` | `TEXT` | Content type mặc định khi không xác định được |

### Tắt Content Segmenter

Nếu người dùng biết tài liệu chỉ chứa một loại nội dung duy nhất, có thể tắt Content Segmenter để giảm latency:

```json
{
  "content_segmenter": {
    "enabled": false
  }
}
```

Khi tắt, toàn bộ nội dung từ Parser được coi là `TEXT` và chuyển thẳng đến Chunker Service với strategy `recursive_semantic`.
