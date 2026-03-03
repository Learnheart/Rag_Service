# UX Design Document — RAG Service QuickWin

**Version:** 1.0
**Date:** 2026-03-03
**Author:** UX/UI Designer Agent
**Input:** `01_prd.md`, `02_srs.md`, `00-project-brief-v2.md`
**Status:** Draft — Pending Human Review

> **Core UX Vision:** "Config as Pipeline" — Cho phep knowledge workers xay dung luong RAG hoan chinh chi bang cach lua chon cac config co san, khong can viet code. Smart defaults de bat dau nhanh, advanced options cho power users.

---

## Table of Contents

- [1. User Flows](#1-user-flows)
- [2. Screen Inventory](#2-screen-inventory)
- [3. Component Specification](#3-component-specification)
- [4. Information Architecture](#4-information-architecture)
- [5. Design System Hints](#5-design-system-hints)
- [6. Interaction Specifications](#6-interaction-specifications)

---

# 1. User Flows

## UF-001: Authentication — Login

> PRD: MVP-001 | SRS: SRS-AUTH-001

**Trigger:** User truy cap he thong lan dau hoac session het han

```
1. User truy cap URL he thong
2. System kiem tra JWT token
   ├─ [Co token hop le] → Redirect toi Dashboard (UF-001 ket thuc)
   └─ [Khong co / het han] → Redirect toi SSO Login page
3. SSO Login page hien thi (Keycloak OIDC)
4. User nhap credentials
5. SSO xac thuc
   ├─ [Thanh cong] → SSO tra ve identity → System issue JWT → Redirect toi Dashboard
   └─ [That bai] → Hien thi error message: "Thong tin dang nhap khong chinh xac. Vui long thu lai."
       → User nhap lai (quay ve buoc 4)
```

**Success state:** User dang nhap thanh cong, thay Dashboard tuong ung voi role (Admin/User)
**Error states:**
- SSO khong kha dung → Hien thi: "He thong xac thuc tam thoi khong kha dung. Vui long thu lai sau."
- Account bi deactivate → Hien thi: "Tai khoan da bi vo hieu hoa. Vui long lien he admin."
- Account DORMANT → Cho phep dang nhap binh thuong, cap nhat last_login

**Edge cases:**
- First-time user: SSO auto-provision → default role = User → redirect toi Dashboard
- Returning user: Token con hieu luc → skip SSO, vao thang Dashboard

---

## UF-002: Knowledge Base — Tao moi KB

> PRD: MVP-002 | SRS: SRS-KB-001

**Trigger:** User click nut "Tao Knowledge Base" tren Dashboard hoac KB List

```
1. User click "Tao Knowledge Base"
2. Modal/Dialog hien thi form tao KB:
   - Ten KB (bat buoc, max 255 ky tu)
   - Mo ta (tuy chon, max 2000 ky tu)
   - Pipeline preset (dropdown): General (default) | Technical Docs | Legal/Compliance | Customer Support
3. User dien thong tin
4. User click "Tao"
5. System validate input
   ├─ [Hop le] → Tao KB (visibility = private) + Tao default pipeline configs + Log audit
   │   → Redirect toi KB Detail page
   └─ [Khong hop le]
       ├─ Ten trong → Hien thi error: "Ten KB khong duoc de trong"
       ├─ Ten > 255 ky tu → Hien thi error: "Ten KB khong duoc vuot qua 255 ky tu"
       └─ Vuot quota → Hien thi error: "Ban da dat gioi han so luong KB (50). Vui long xoa bot KB cu."
```

**Success state:** KB moi duoc tao, user duoc chuyen toi KB Detail page voi smart defaults da san sang. Co the bat dau upload document ngay.
**Error states:** Quota exceeded (HTTP 429), Validation fail (HTTP 400)

**Edge cases:**
- First-time user: Hien thi tooltip "Ban co the bat dau bang cach upload tai lieu vao KB nay"
- Empty state: KB Detail hien thi huong dan upload document dau tien

---

## UF-003: Document — Upload tai lieu

> PRD: MVP-003 | SRS: SRS-DOC-001, SRS-DOC-002

**Trigger:** User click "Upload" trong KB Detail page

```
1. User click "Upload tai lieu"
2. File picker mo ra (ho tro drag & drop hoac click chon)
   - Accepted: PDF, XLSX, XLS, CSV, DOCX, DOC
   - Max size: 200MB per file
3. User chon 1 hoac nhieu file
4. System validate tung file:
   ├─ [File type khong ho tro] → Hien thi loi: "Dinh dang {type} khong duoc ho tro"
   ├─ [File > 200MB] → Hien thi loi: "File vuot qua gioi han 200MB"
   └─ [Hop le] → Tien hanh upload
5. Upload progress hien thi per file (progress bar + %)
6. Kiem tra conflict (filename trung trong KB):
   ├─ [Khong conflict] → Upload thanh cong → Status = UPLOADED → Push to Ingestion Queue
   ├─ [Conflict] → Hien thi Conflict Resolution Dialog:
   │   ┌─────────────────────────────────────────────────┐
   │   │ File "report.pdf" da ton tai trong KB nay.      │
   │   │                                                  │
   │   │  [Bo qua]  [Doi ten]  [Ghi de]                  │
   │   └─────────────────────────────────────────────────┘
   │   ├─ [Bo qua / SKIP] → Giu nguyen file cu, khong upload
   │   ├─ [Doi ten / RENAME] → Hien thi input doi ten → Upload voi ten moi
   │   └─ [Ghi de / REPLACE] → Overwrite file cu, huy bo chunks cu, chay lai pipeline
   └─ [File da soft-deleted] → Reactivate + Overwrite → Push to Ingestion Queue
7. Upload hoan tat → Document xuat hien trong danh sach voi status "Dang xu ly..."
8. Ingestion pipeline tu dong chay (xem UF-006)
```

**Success state:** Tat ca file duoc upload thanh cong, hien thi trong document list voi status tuong ung
**Error states:**
- Network loi giua chung → "Upload that bai. Vui long thu lai." (EC-011: MinIO atomic upload)
- Storage quota het → "Dung luong luu tru da het. Con lai: {remaining}MB, can: {file_size}MB." (EC-013)

**Edge cases:**
- Filename co Unicode/emoji: Hien thi ten goc trong UI, normalize cho storage
- Upload dong thoi cung file: First wins, second nhan HTTP 409 (EC-001)
- Upload khi quota gan het: Optimistic check → re-check voi lock (EC-013)

---

## UF-004: Document — Quan ly trang thai & Retry

> PRD: MVP-010 | SRS: SRS-DOC-007, SRS-ING-001

**Trigger:** User xem danh sach document trong KB

```
1. User vao KB Detail → Tab "Tai lieu"
2. Danh sach document hien thi voi cac trang thai:
   - ✅ COMPLETED — "Hoan tat" (chunk_count hien thi)
   - 🔄 PROCESSING — "Dang xu ly: {current_step}" (voi progress indicator)
   - ❌ FAILED — "That bai tai buoc: {error_step}"
   - ⚠️ PARTIAL_FAILED — "Hoan tat mot phan: {success}/{total} chunks"
   - 🚫 CANCELLED — "Da huy"
3. Voi document FAILED hoac PARTIAL_FAILED:
   a. User click vao document → Xem chi tiet loi (error_step, error_message, retry_count)
   b. User click "Thu lai" (Retry)
   c. System push lai job tu buoc bi loi (khong chay lai tu dau)
   d. Status → PROCESSING
   e. Neu thanh cong → COMPLETED
   f. Neu fail > 3 lan → Chuyen vao DLQ, thong bao Admin
```

**Success state:** Document FAILED duoc retry thanh cong → COMPLETED
**Error states:**
- AIEP down khi retry → Status giu PROCESSING, se retry khi AIEP recover (EC-004)
- Document co 0 chunks sau ingestion → COMPLETED voi warning icon (EC-006)

---

## UF-005: Document — Xoa va Khoi phuc (Trash)

> PRD: MVP-003 | SRS: SRS-DOC-004, SRS-DOC-005, SRS-DOC-006

**Trigger:** User muon xoa document hoac khoi phuc tu Trash

### Flow A: Xoa document
```
1. User chon 1 hoac nhieu document trong danh sach
2. User click "Xoa"
3. Confirmation dialog:
   "Ban co chac chan muon xoa {count} tai lieu? Tai lieu se duoc chuyen vao Thung rac
    va tu dong xoa vinh vien sau 30 ngay."
   [Huy] [Xoa]
4. User xac nhan
5. System soft-delete: is_active = FALSE, chunks deactivate
6. Document bien mat khoi danh sach chinh, xuat hien trong Trash
```

### Flow B: Khoi phuc tu Trash
```
1. User click tab "Thung rac" trong KB
2. Danh sach document da xoa hien thi voi: ten, ngay xoa, so ngay con lai truoc khi xoa vinh vien
3. User chon document → Click "Khoi phuc"
4. Document quay lai danh sach chinh, chunks duoc reactivate
5. Status giu nguyen (COMPLETED, v.v.)
```

**Success state:** Document duoc xoa/khoi phuc thanh cong
**Edge cases:**
- Xoa KB khi dang ingestion → Ingestion worker check is_active, skip neu FALSE (EC-002)
- Retention het han → Auto purge, khong the khoi phuc

---

## UF-006: Pipeline Configuration — "Config as Pipeline"

> PRD: MVP-009 | SRS: SRS-CFG-001, SRS-CFG-002
> **Day la core UX flow cua san pham — "No-Code Pipeline Builder"**

**Trigger:** User muon cau hinh pipeline cho KB

```
1. User vao KB Detail → Tab "Cau hinh Pipeline"
2. Giao dien chia 2 phan chinh:

   ┌──────────────────────────────────────────────────────────────────┐
   │  CAU HINH PIPELINE                                               │
   ├──────────────────────────────────────────────────────────────────┤
   │                                                                   │
   │  📋 PRESET NHANH                                                  │
   │  ┌──────────┐ ┌──────────────┐ ┌─────────────┐ ┌──────────────┐  │
   │  │ General  │ │Technical Docs│ │Legal/Comply │ │Customer Spt  │  │
   │  │(mac dinh)│ │              │ │             │ │              │  │
   │  └──────────┘ └──────────────┘ └─────────────┘ └──────────────┘  │
   │                                                                   │
   │  Chon preset de bat dau nhanh, hoac tuy chinh chi tiet ben duoi.  │
   │                                                                   │
   ├──────────────────────────────────────────────────────────────────┤
   │                                                                   │
   │  ⚙️ INGESTION PIPELINE                        [Thu gon ▼]        │
   │  ┌─────────────────────────────────────────────────────────────┐  │
   │  │ Chunking                                                     │  │
   │  │   Phuong phap: [Tu dong theo loai noi dung ▼]               │  │
   │  │   Kich thuoc chunk: [===●=======] 512 tokens                │  │
   │  │   Do chong lap:    [=●=========] 50 tokens                  │  │
   │  │                                                              │  │
   │  │ Embedding                                                    │  │
   │  │   Model: [Tu dong theo loai noi dung ▼]                     │  │
   │  │   ┌────────────────────────────────────────────────────┐    │  │
   │  │   │ TEXT     → jinaai-v3                                │    │  │
   │  │   │ TABLE    → embed-multilingual-v3.0                  │    │  │
   │  │   │ CODE     → voyage_code                              │    │  │
   │  │   └────────────────────────────────────────────────────┘    │  │
   │  └─────────────────────────────────────────────────────────────┘  │
   │                                                                   │
   │  🔍 RETRIEVAL PIPELINE                        [Thu gon ▼]        │
   │  ┌─────────────────────────────────────────────────────────────┐  │
   │  │ Search                                                       │  │
   │  │   Che do: (●) Hybrid  ( ) Vector only  ( ) Fulltext only    │  │
   │  │   Trong so Vector: [======●====] 0.6                        │  │
   │  │   Trong so Fulltext:[====●======] 0.4                       │  │
   │  │   Top K tim kiem: [===●=======] 20                          │  │
   │  │                                                              │  │
   │  │ Reranker                                                     │  │
   │  │   [✓] Bat reranker                                          │  │
   │  │   Model: bge-reranker-v2-m3                                 │  │
   │  │   Top K sau rerank: [=●=========] 10                        │  │
   │  │   Nguong diem: [===●=======] 0.3                            │  │
   │  │                                                              │  │
   │  │ LLM Generation                                               │  │
   │  │   Model: GPT-4 (via AIEP)                                   │  │
   │  │   Temperature: [=====●=====] 0.7                            │  │
   │  │   Max tokens:  [===●=======] 2048                           │  │
   │  │   Top K cuoi cung: [●=========] 5                           │  │
   │  └─────────────────────────────────────────────────────────────┘  │
   │                                                                   │
   │         [Khoi phuc mac dinh]              [Luu cau hinh]          │
   └──────────────────────────────────────────────────────────────────┘

3. User chon Preset:
   a. Click vao 1 trong 4 preset cards
   b. Tat ca config tu dong dien voi gia tri cua preset
   c. Badge "Preset: Technical Docs" hien thi tren dau
   d. User co the tiep tuc chinh sua tung tham so (badge doi thanh "Tuy chinh")

4. Hoac User tuy chinh thu cong:
   a. Mo rong section "Ingestion Pipeline" hoac "Retrieval Pipeline"
   b. Chinh tung tham so bang slider / dropdown / toggle
   c. Moi tham so hien thi tooltip giai thich y nghia + gia tri khuyen nghi
   d. Validation real-time:
      ├─ chunk_size ngoai khoang 64-2048 → Hien thi loi
      ├─ overlap > 50% chunk_size → Hien thi loi
      ├─ vector_weight + text_weight != 1.0 → Tu dong dieu chinh
      └─ temperature ngoai 0.0-2.0 → Hien thi loi

5. User click "Luu cau hinh"
6. System validate toan bo config
   ├─ [Hop le] → Luu config → Toast: "Cau hinh da duoc luu thanh cong"
   │   → Config moi ap dung cho lan upload / query tiep theo
   └─ [Khong hop le] → Highlight field loi + hien thi error message

7. (Tuy chon) User click "Khoi phuc mac dinh" → Reset ve system defaults → Confirmation truoc khi reset
```

**Success state:** Pipeline config duoc luu thanh cong, san sang ap dung cho document moi / query moi
**Error states:** Validation fail → highlight field loi

**Edge cases:**
- Thay doi config khi dang ingestion → Config cu van dung cho documents dang xu ly (EC-009)
- First-time user: Preset "General" da chon san, tat ca config la smart defaults
- User khong hieu tham so: Tooltip + link toi documentation

---

## UF-007: Query — Truy van Knowledge Base

> PRD: MVP-006, MVP-007 | SRS: SRS-RET-001, SRS-RET-005

**Trigger:** User muon hoi dap tren KB

```
1. User vao KB Detail → Tab "Truy van" (hoac tu sidebar chon KB → Query)
2. Giao dien Query hien thi:
   ┌──────────────────────────────────────────────────┐
   │  TRUY VAN KNOWLEDGE BASE: {KB Name}              │
   │                                                   │
   │  ┌─────────────────────────────────────────────┐  │
   │  │ Nhap cau hoi cua ban...                     │  │
   │  │                                             │  │
   │  └────────────────────────────────── [Gui ▶] ──┘  │
   │                                                   │
   │  ┌─ CAU TRA LOI ─────────────────────────────────┐│
   │  │                                                ││
   │  │  [Noi dung cau tra loi tu LLM]                ││
   │  │                                                ││
   │  │  📎 Nguon tham khao:                           ││
   │  │  ┌────────────────────────────────────────┐   ││
   │  │  │ 1. report.pdf (trang 5) — Score: 0.92  │   ││
   │  │  │    "...doan trich dan lien quan..."     │   ││
   │  │  ├────────────────────────────────────────┤   ││
   │  │  │ 2. data.xlsx (dong 12) — Score: 0.85   │   ││
   │  │  │    "...doan trich dan lien quan..."     │   ││
   │  │  └────────────────────────────────────────┘   ││
   │  │                                                ││
   │  │  ⏱ Thoi gian: 4.5s | Che do: Hybrid          ││
   │  │  | Reranker: Co | Ket qua: 5 sources          ││
   │  └────────────────────────────────────────────────┘│
   └──────────────────────────────────────────────────┘

3. User nhap cau hoi (max 10,000 ky tu)
4. User click "Gui" hoac nhan Enter
5. Loading state hien thi:
   - Skeleton loader cho vung cau tra loi
   - Text: "Dang tim kiem va phan tich..."
6. System xu ly:
   a. Permission check → Embedding → Hybrid Search → Reranking → LLM Generation
7. Ket qua tra ve:
   ├─ [Co ket qua] → Hien thi cau tra loi + sources (voi scores, metadata)
   ├─ [Khong co ket qua] → "Khong tim thay tai lieu lien quan. Thu dien dat lai cau hoi
   │   hoac upload them tai lieu phu hop." (EC-005)
   └─ [Loi] → "Dich vu tam thoi khong kha dung. Vui long thu lai sau." (EC-004)
8. User co the click vao source → Mo chi tiet chunk (noi dung, trang, vi tri)
```

**Success state:** User nhan cau tra loi co nguon tham khao ro rang
**Error states:**
- AIEP down → HTTP 503 → "Dich vu tam thoi khong kha dung" (EC-004)
- Ca Milvus va ES down → HTTP 503 → "Dich vu tim kiem khong kha dung" (BR-055)
- Timeout > 30s → "Yeu cau mat qua nhieu thoi gian. Vui long thu lai."

**Edge cases:**
- KB chua co document nao → Empty state: "KB chua co tai lieu. Hay upload tai lieu truoc khi truy van."
- KB co document nhung chua COMPLETED → Warning: "Mot so tai lieu dang duoc xu ly, ket qua co the chua day du."
- Query tieng Viet → System ho tro Vietnamese analyzer
- Graceful degradation: ES down → vector-only (hien thi badge "Che do: Vector only")

---

## UF-008: KB Sharing — Chia se Knowledge Base

> PRD: MVP-008 | SRS: SRS-PERM-001, SRS-PERM-002

**Trigger:** KB owner muon chia se KB cho nguoi khac

```
1. User (owner) vao KB Detail → Tab "Chia se" hoac click icon Share
2. Giao dien hien thi:

   ┌──────────────────────────────────────────────────┐
   │  QUYEN TRUY CAP — {KB Name}                      │
   │                                                   │
   │  Che do hien thi:                                 │
   │  (●) Rieng tu  ( ) Cong khai  ( ) Tuy chinh      │
   │                                                   │
   │  [Khu vuc nay chi hien khi chon "Tuy chinh"]     │
   │  ┌─────────────────────────────────────────────┐  │
   │  │ Tim kiem nguoi dung...          [Them ▶]    │  │
   │  │                                             │  │
   │  │ Nguoi co quyen truy cap:                    │  │
   │  │ ┌─────────────────────────────────────────┐ │  │
   │  │ │ 👤 Nguyen Van A — a@company.com   [Xoa] │ │  │
   │  │ │ 👤 Tran Thi B — b@company.com     [Xoa] │ │  │
   │  │ └─────────────────────────────────────────┘ │  │
   │  └─────────────────────────────────────────────┘  │
   │                                                   │
   │                              [Luu thay doi]       │
   └──────────────────────────────────────────────────┘

3. User chon che do visibility:
   - Rieng tu (Private): Chi owner truy cap duoc
   - Cong khai (Public): Tat ca user co the truy van
   - Tuy chinh (Custom): Chi nguoi duoc chi dinh
4. Neu chon "Tuy chinh":
   a. User tim kiem nguoi dung bang ten hoac email
   b. Chon nguoi dung → Click "Them"
   c. Nguoi dung xuat hien trong danh sach co quyen
   d. Co the xoa quyen bang nut "Xoa"
5. User click "Luu thay doi"
6. System cap nhat visibility + kb_access → Log audit
7. Toast: "Quyen truy cap da duoc cap nhat"
```

**Success state:** KB duoc chia se thanh cong, nguoi duoc share thay KB trong danh sach cua ho
**Error states:** User khong ton tai → "Khong tim thay nguoi dung"

**Edge cases:**
- Thu hoi quyen khi nguoi dung dang query → Query hien tai van tra ket qua, query tiep theo se bi tu choi (EC-003)
- Restore KB tu Trash → Sharing permissions KHONG duoc khoi phuc (can share lai)

---

## UF-009: Admin — Quan ly nguoi dung

> PRD: MVP-001 | SRS: SRS-ADMIN-001

**Trigger:** Admin can quan ly tai khoan nguoi dung

```
1. Admin click "Quan ly nguoi dung" tren sidebar
2. Danh sach user hien thi: ten, email, role, trang thai, last login, so KB so huu
3. Admin co the:

   Flow A: Tao user
   a. Click "Them nguoi dung"
   b. Dien: email (bat buoc), ten, role (mac dinh: User)
   c. Click "Tao" → User duoc tao, co the dang nhap qua SSO

   Flow B: Thay doi role
   a. Click vao user → Doi role (User ↔ Admin)
   b. Co hieu luc ngay lap tuc → Log audit

   Flow C: Vo hieu hoa user (Offboarding) — EC-010
   a. Click "Vo hieu hoa" tren user
   b. System kiem tra user co so huu KB nao khong:
      ├─ [Khong co KB] → Xac nhan → Deactivate → Revoke sessions
      └─ [Co KB] → Hien thi Offboarding Wizard:
         ┌─────────────────────────────────────────────────┐
         │ XU LY KB CUA NGUOI DUNG                         │
         │                                                  │
         │ Nguoi dung nay so huu 3 KB. Vui long xu ly      │
         │ tung KB truoc khi vo hieu hoa tai khoan:        │
         │                                                  │
         │ 1. KB "Tai chinh Q1"  [Chuyen ▼] [Luu tru] [Xoa]│
         │    → Chuyen cho: [Chon nguoi dung...]           │
         │ 2. KB "HR Policies"   [Chuyen ▼] [Luu tru] [Xoa]│
         │ 3. KB "Tech Docs"     [Chuyen ▼] [Luu tru] [Xoa]│
         │                                                  │
         │ ⚠ Tat ca KB phai duoc xu ly truoc khi tiep tuc  │
         │                                                  │
         │         [Huy]              [Xac nhan vo hieu hoa]│
         └─────────────────────────────────────────────────┘
   c. Admin xu ly tung KB: Transfer / Archive / Delete
   d. Khi tat ca KB da duoc xu ly → Click "Xac nhan vo hieu hoa"
   e. System: deactivate user, revoke sessions, revoke shared permissions, log audit
```

**Success state:** User duoc tao/sua/vo hieu hoa thanh cong
**Error states:**
- Offboarding khi chua xu ly het KB → HTTP 400 "Chua xu ly het KB cua nguoi dung"
- Chuyen ownership cho user khong ton tai → "Nguoi dung khong hop le"

---

## UF-010: Admin — Xem DLQ (Dead Letter Queue)

> PRD: MVP-010 | SRS: SRS-ADMIN-003

**Trigger:** Admin can review document bi loi lien tuc

```
1. Admin click "DLQ" tren sidebar (voi badge so luong items)
2. Danh sach DLQ hien thi:
   - Document name, KB name, error step, error message, retry count, thoi gian loi
3. Admin chon 1 item:
   a. [Xem chi tiet] → Full error trace, document metadata, pipeline config snapshot
   b. [Thu lai] → Push lai vao Ingestion Queue
   c. [Xoa] → Xoa vinh vien khoi DLQ
4. Admin co the filter theo: KB, error type, thoi gian
```

**Success state:** Admin review va xu ly tat ca DLQ items
**Error states:** Retry that bai lai → Item quay lai DLQ

---

## UF-011: Admin — Xem Audit Logs

> PRD: MVP-011 | SRS: SRS-AUDIT-001, SRS-AUDIT-002

**Trigger:** Admin can review hoat dong he thong

```
1. Admin click "Nhat ky" tren sidebar
2. Bang audit log hien thi: timestamp, actor, action, resource, details
3. Admin co the:
   - Filter theo: thoi gian, actor, action type, resource type
   - Tim kiem theo correlation_id
   - Xem chi tiet 1 entry → JSON details (before/after cho UPDATE)
   - Export audit log (CSV/JSON) theo time range
```

**Success state:** Admin tim duoc thong tin can thiet trong audit logs
**Edge cases:** Log qua 365 ngay → Da duoc archive, can truy cap kho luu tru

---

## UF-012: Admin — Dashboard & Monitoring

> PRD: V2-004 (nhung basic metrics trong MVP) | SRS: SRS-ADMIN dashboard metrics

**Trigger:** Admin truy cap Dashboard

```
1. Admin dang nhap → Hien thi Admin Dashboard
2. Dashboard hien thi:
   ┌──────────────────────────────────────────────────────┐
   │  TONG QUAN HE THONG                                  │
   │                                                       │
   │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────────────┐ │
   │  │ Users  │ │  KBs   │ │  Docs  │ │ Storage Used   │ │
   │  │   42   │ │  128   │ │ 3,456  │ │ 67GB / 100GB   │ │
   │  └────────┘ └────────┘ └────────┘ └────────────────┘ │
   │                                                       │
   │  ┌─ INGESTION HEALTH ──────────────────────────────┐  │
   │  │ Dang xu ly: 12  | Thanh cong: 98.5% | DLQ: 3   │  │
   │  └─────────────────────────────────────────────────┘  │
   │                                                       │
   │  ┌─ QUERY METRICS ────────────────────────────────┐   │
   │  │ Hom nay: 245 queries | P50: 3.2s | P95: 8.1s  │   │
   │  └─────────────────────────────────────────────────┘  │
   │                                                       │
   │  ┌─ CANH BAO ─────────────────────────────────────┐   │
   │  │ ⚠ Storage dat 67% | 🔴 DLQ co 3 items         │   │
   │  └─────────────────────────────────────────────────┘  │
   └──────────────────────────────────────────────────────┘
3. Admin click vao tung section → Xem chi tiet
4. Canh bao noi bat khi: storage >= 80%, DLQ > 0, circuit breaker open, error rate > 5%
```

**Success state:** Admin co full visibility vao system health

---

# 2. Screen Inventory

## 2.1 Danh sach Screens

| # | Screen | Route | Muc dich | Flow | Components chinh | Data from API |
|---|--------|-------|----------|------|-----------------|---------------|
| S-01 | Login | `/login` | Dang nhap | UF-001 | SSO redirect | SSO/OIDC endpoint |
| S-02 | User Dashboard | `/dashboard` | Tong quan cua User | UF-002 | KB list cards, Quick stats, Recent activity | `GET /knowledge-bases`, `GET /knowledge-bases/{id}/stats` |
| S-03 | Admin Dashboard | `/admin` | Tong quan cua Admin | UF-012 | Metric cards, Charts, Alert banner | `GET /admin/dashboard/metrics` |
| S-04 | KB List | `/knowledge-bases` | Danh sach tat ca KB | UF-002 | KB cards/table, Filter bar, Create button | `GET /knowledge-bases` |
| S-05 | KB Detail | `/knowledge-bases/:id` | Chi tiet 1 KB | UF-003-008 | Tabs (Tai lieu, Cau hinh, Truy van, Chia se, Thung rac), KB header | `GET /knowledge-bases/{id}`, `GET .../stats` |
| S-06 | KB Detail — Tab Tai lieu | `/knowledge-bases/:id/documents` | Quan ly document | UF-003, UF-004, UF-005 | Document table, Upload button, Status badges, Filter | `GET .../documents` |
| S-07 | KB Detail — Tab Cau hinh Pipeline | `/knowledge-bases/:id/pipeline` | Cau hinh pipeline | UF-006 | Preset cards, Ingestion config form, Retrieval config form, Sliders | `GET .../pipelines/ingestion`, `GET .../pipelines/retrieval` |
| S-08 | KB Detail — Tab Truy van | `/knowledge-bases/:id/query` | Hoi dap | UF-007 | Query input, Answer panel, Sources list, Metadata | `POST .../query` |
| S-09 | KB Detail — Tab Chia se | `/knowledge-bases/:id/sharing` | Quan ly quyen | UF-008 | Visibility radio, User search, Access list | `GET .../access`, `POST .../share` |
| S-10 | KB Detail — Tab Thung rac | `/knowledge-bases/:id/trash` | Trash management | UF-005 | Trash document list, Restore/Purge actions | `GET .../trash` |
| S-11 | Document Detail | `/documents/:id` | Chi tiet document | UF-004 | Status badge, Progress indicator, Error detail, Chunk list, Retry button | `GET /documents/{id}` |
| S-12 | Admin — Quan ly User | `/admin/users` | CRUD users | UF-009 | User table, Create form, Role dropdown, Offboarding wizard | `GET /admin/users` |
| S-13 | Admin — Audit Logs | `/admin/audit-logs` | Xem audit logs | UF-011 | Log table, Filter sidebar, Detail modal, Export button | `GET /admin/audit-logs` |
| S-14 | Admin — DLQ | `/admin/dlq` | Quan ly DLQ | UF-010 | DLQ table, Error detail panel, Retry/Delete actions | `GET /admin/dlq` |
| S-15 | Admin — Quota & Settings | `/admin/settings` | Cau hinh he thong | — | Quota settings form, System config | `GET /admin/quotas` |

## 2.2 Screen Flow Map

```
                                ┌──────────────┐
                                │   S-01       │
                                │   Login      │
                                └──────┬───────┘
                                       │
                          ┌────────────┴────────────┐
                          │                         │
                    [Role=User]               [Role=Admin]
                          │                         │
                          ▼                         ▼
                   ┌──────────────┐         ┌──────────────┐
                   │   S-02       │         │   S-03       │
                   │ User Dashboard│         │Admin Dashboard│
                   └──────┬───────┘         └──────┬───────┘
                          │                         │
                          ▼                    ┌────┴────┬──────────┬──────────┐
                   ┌──────────────┐            ▼         ▼          ▼          ▼
                   │   S-04       │     ┌─────────┐ ┌────────┐ ┌────────┐ ┌────────┐
                   │  KB List     │     │  S-12   │ │ S-13   │ │ S-14   │ │ S-15   │
                   └──────┬───────┘     │  Users  │ │ Audit  │ │  DLQ   │ │Settings│
                          │             └─────────┘ └────────┘ └────────┘ └────────┘
                          ▼
                   ┌──────────────┐
                   │   S-05       │
                   │  KB Detail   │
                   └──────┬───────┘
                          │
            ┌─────────┬───┴────┬──────────┬──────────┐
            ▼         ▼        ▼          ▼          ▼
      ┌─────────┐┌────────┐┌────────┐┌────────┐┌────────┐
      │  S-06   ││ S-07   ││ S-08   ││ S-09   ││ S-10   │
      │Tai lieu ││Pipeline││Truy van││Chia se ││Thung rac│
      └────┬────┘└────────┘└────────┘└────────┘└────────┘
           │
           ▼
      ┌─────────┐
      │  S-11   │
      │Doc Detail│
      └─────────┘
```

---

# 3. Component Specification

## C-01: KB Card

**Muc dich:** Hien thi thong tin tom tat cua 1 Knowledge Base tren Dashboard va KB List

**States:**

| State | Hien thi |
|-------|----------|
| Default | Card voi: ten KB, mo ta (truncate 2 dong), so document, trang thai pipeline, visibility badge, owner info |
| Loading | Skeleton loader (2-3 dong placeholder) |
| Empty | Card placeholder voi "+" va text "Tao KB moi" |
| Hover | Nang shadow nhe, cursor pointer |
| Selected | Border highlight (dung khi multi-select) |

**User interactions:**
- Click → Navigate toi KB Detail (S-05)
- Right-click / 3-dot menu → Context menu: Sua, Xoa, Chia se

**Data from API:** `GET /knowledge-bases` → `{ id, name, description, visibility, document_count, owner, created_at }`

**Responsive:**
- Desktop: Grid 3 columns
- Tablet: Grid 2 columns
- Mobile: Stack 1 column

**Accessibility:**
- `role="article"`, `aria-label="Knowledge Base: {name}"`
- Keyboard: Tab to focus, Enter to navigate, context menu via keyboard shortcut

---

## C-02: Document Table

**Muc dich:** Hien thi danh sach document trong KB, ho tro sort/filter

**States:**

| State | Hien thi |
|-------|----------|
| Default | Table voi columns: checkbox, filename, type icon, size, status badge, chunks, uploaded_at |
| Loading | Skeleton rows (5-8 rows placeholder) |
| Empty | Illustration + "Chua co tai lieu nao. Bat dau bang cach upload tai lieu dau tien." + Upload CTA |
| Error | Error banner + Retry button |
| Filtering | Active filter badges phia tren table |

**User interactions:**
- Click row → Navigate toi Document Detail (S-11)
- Click checkbox → Select for bulk actions (delete, retry)
- Click column header → Sort (asc/desc toggle)
- Click filter dropdown → Filter by status, file_type
- Click "Upload" → Trigger upload flow (UF-003)

**Data from API:** `GET /knowledge-bases/{kb_id}/documents?page={n}&sort={field}&filter={status}`

**Responsive:**
- Desktop: Full table voi tat ca columns
- Tablet: An cot size, chunks
- Mobile: Card layout thay vi table

**Accessibility:**
- `role="table"`, `aria-label="Danh sach tai lieu"`
- Column headers co `aria-sort`
- Status badges co `aria-label` mo ta trang thai

---

## C-03: Pipeline Config Panel

**Muc dich:** Core component cho "Config as Pipeline" — cho phep user cau hinh ingestion va retrieval pipeline

**States:**

| State | Hien thi |
|-------|----------|
| Default | Preset cards + Collapsible config sections voi current values |
| Loading | Skeleton loader cho preset cards va form fields |
| Editing | Field dang duoc chinh sua highlight, "Unsaved changes" banner xuat hien |
| Saving | Button "Luu" disabled + spinner, fields readonly |
| Saved | Toast "Cau hinh da luu", badge "Preset: {name}" hoac "Tuy chinh" |
| Error | Field loi highlight do, error message ben duoi field |
| Disabled | Tat ca fields disabled (user khong phai owner) |

**Sub-components:**

### C-03a: Preset Card
- Card hien thi: icon, ten preset, mo ta ngan (1 dong), tag "Khuyen nghi" cho General
- States: default, selected (border accent + check icon), hover (nang shadow)
- Click → Apply preset values, highlight card

### C-03b: Config Slider
- Slider voi: label, current value, min/max, step, tooltip giai thich
- Real-time value display khi keo
- Validation highlight neu gia tri ngoai khoang cho phep
- `aria-label="{Parameter name}"`, `aria-valuemin`, `aria-valuemax`, `aria-valuenow`

### C-03c: Config Dropdown
- Dropdown cho: chunking method, embedding model, search mode
- Options voi description text
- Read-only display cho auto-detect values (voi tooltip giai thich logic)

### C-03d: Config Toggle
- Toggle cho: reranker enabled/disabled, query expansion, query rewrite
- Label + description text

**User interactions:**
- Click preset card → Apply preset values to all fields
- Drag slider → Adjust value (debounced validation)
- Toggle switch → Enable/disable feature
- Click "Luu cau hinh" → Save via API
- Click "Khoi phuc mac dinh" → Confirmation dialog → Reset all fields

**Data from API:**
- Load: `GET /knowledge-bases/{kb_id}/pipelines/ingestion`, `GET .../retrieval`
- Save: `PUT /knowledge-bases/{kb_id}/pipelines/ingestion`, `PUT .../retrieval`

**Responsive:**
- Desktop: 2-column layout (Ingestion | Retrieval) hoac stacked sections
- Tablet/Mobile: Stacked single column, collapsible sections mac dinh dong

**Accessibility:**
- Sliders: Full keyboard support (Arrow keys adjust, Home/End for min/max)
- Tooltips: Focusable, `role="tooltip"`, dismissable voi Escape
- Section headers: `role="heading"`, collapsible voi `aria-expanded`
- Form: `aria-describedby` cho error messages

---

## C-04: Query Panel

**Muc dich:** Giao dien hoi dap tren KB

**States:**

| State | Hien thi |
|-------|----------|
| Default | Input area trong, placeholder text, "Gui" button disabled |
| Ready | User da nhap text, "Gui" button enabled |
| Loading | Input disabled, skeleton loader cho answer area, text "Dang tim kiem va phan tich..." |
| Success | Answer text + Sources list + Metadata bar |
| No results | Message "Khong tim thay tai lieu lien quan..." voi goi y |
| Error | Error message voi retry suggestion |
| Degraded | Answer hien thi voi warning banner: "Dang su dung che do {fallback_mode}" |

**Sub-components:**

### C-04a: Query Input
- Textarea co auto-resize, max 10,000 ky tu
- Character counter khi gan limit
- Submit button (icon + text)
- Keyboard: Enter = submit, Shift+Enter = new line

### C-04b: Answer Display
- Markdown-rendered answer text
- Copy button tren goc phai
- Expandable/collapsible

### C-04c: Source Card
- Card cho moi source: document name, page/location, relevance score, content snippet
- Click → Expand full chunk content
- Score hien thi bang progress bar mini + so

### C-04d: Query Metadata Bar
- Hien thi: total time, search mode used, reranker applied, result count
- Collapse/expand, mac dinh thu gon

**Data from API:** `POST /knowledge-bases/{kb_id}/query` → Response schema (answer, sources, metadata)

**Accessibility:**
- Input: `aria-label="Nhap cau hoi"`, `aria-describedby="query-help"`
- Answer: `role="region"`, `aria-live="polite"` (announce khi answer arrives)
- Sources: `role="list"`, moi source la `role="listitem"`

---

## C-05: Upload Zone

**Muc dich:** Khu vuc upload file voi drag & drop

**States:**

| State | Hien thi |
|-------|----------|
| Default | Dashed border area voi icon upload + text "Keo tha file vao day hoac click de chon" |
| Drag over | Border highlight accent, background thay doi, text "Tha file de upload" |
| Uploading | Progress bar per file, filename, size, % progress |
| Success | Check icon + "Upload thanh cong" per file |
| Error | X icon + error message per file |
| Conflict | Conflict resolution dialog per file (Skip/Rename/Replace) |
| Disabled | Grayed out, text "Khong co quyen upload" (non-owner) |

**User interactions:**
- Drag file vao zone → Highlight → Drop → Start upload
- Click zone → Open file picker
- During upload: Cancel button per file
- On conflict: Choose Skip/Rename/Replace

**Accepted files:** PDF, XLSX, XLS, CSV, DOCX, DOC (MVP)
**Max size:** 200MB per file
**Data from API:** `POST /knowledge-bases/{kb_id}/documents/upload`

**Accessibility:**
- `role="button"`, `aria-label="Upload tai lieu"`
- Drag/drop co keyboard alternative (Tab to focus, Enter to open file picker)
- Progress: `role="progressbar"`, `aria-valuenow`, `aria-valuemin=0`, `aria-valuemax=100`

---

## C-06: Status Badge

**Muc dich:** Hien thi trang thai document/job mot cach truc quan

**Variants:**

| Status | Color | Icon | Label |
|--------|-------|------|-------|
| UPLOADED | Blue | ⬆ | Cho xu ly |
| PROCESSING | Yellow/Amber | 🔄 (spinning) | Dang xu ly: {step} |
| COMPLETED | Green | ✅ | Hoan tat |
| FAILED | Red | ❌ | That bai |
| PARTIAL_FAILED | Orange | ⚠ | Hoan tat mot phan |
| CANCELLED | Gray | 🚫 | Da huy |
| SOFT_DELETED | Gray | 🗑 | Da xoa |

**Accessibility:** `aria-label="Trang thai: {full_label}"`

---

## C-07: Visibility Badge

**Muc dich:** Hien thi muc do hien thi cua KB

**Variants:**

| Visibility | Color | Icon | Label |
|------------|-------|------|-------|
| Private | Gray | 🔒 | Rieng tu |
| Public | Green | 🌐 | Cong khai |
| Custom | Blue | 👥 | Tuy chinh |

---

## C-08: Offboarding Wizard (Admin)

**Muc dich:** Huong dan Admin xu ly KB khi vo hieu hoa user

**States:**

| State | Hien thi |
|-------|----------|
| Default | Danh sach KB cua user voi 3 action buttons moi dong |
| In Progress | KB dang duoc xu ly hien thi spinner |
| All Resolved | Tat ca KB da xu ly → Button "Xac nhan vo hieu hoa" enabled |
| Partial | Mot so KB chua xu ly → Button disabled, warning text |

**Accessibility:**
- `role="dialog"`, `aria-modal="true"`
- Focus trap trong wizard
- Tat ca actions co confirmation truoc khi execute

---

## C-09: Conflict Resolution Dialog

**Muc dich:** Xu ly khi upload file trung ten

**Layout:**
```
┌───────────────────────────────────────────┐
│ File "{filename}" da ton tai              │
│                                           │
│ File hien tai: {size}, upload {date}     │
│ File moi:      {size}                    │
│                                           │
│ ┌─────────┐ ┌─────────┐ ┌─────────────┐ │
│ │ Bo qua  │ │ Doi ten  │ │  Ghi de     │ │
│ └─────────┘ └─────────┘ └─────────────┘ │
│                                           │
│ [Khi chon "Doi ten"]                     │
│ Ten moi: [________________________]      │
│                  [Xac nhan]              │
└───────────────────────────────────────────┘
```

**Accessibility:** `role="alertdialog"`, `aria-describedby` voi mo ta conflict

---

## C-10: Toast Notification

**Muc dich:** Thong bao ket qua action cho user

**Variants:**
- Success: Green background, check icon
- Error: Red background, X icon
- Warning: Yellow background, warning icon
- Info: Blue background, info icon

**Behavior:**
- Xuat hien goc tren phai
- Tu dong bien mat sau 5s (success/info) hoac 10s (error/warning)
- Co nut X de dong thu cong
- Stack khi co nhieu toast cung luc (max 3 visible)

**Accessibility:** `role="alert"`, `aria-live="assertive"` cho error, `aria-live="polite"` cho success

---

# 4. Information Architecture

## 4.1 Navigation Structure

### User Navigation (Sidebar)

```
┌──────────────────────────────┐
│  🏠 RAG Service QuickWin     │
│  ──────────────────────────  │
│                              │
│  📊 Dashboard                │
│                              │
│  📚 Knowledge Bases          │
│     ├─ Tat ca KB            │
│     ├─ KB cua toi           │
│     └─ Duoc chia se         │
│                              │
│  ──────────────────────────  │
│                              │
│  👤 {User Name}             │
│     └─ Dang xuat            │
│                              │
└──────────────────────────────┘
```

### Admin Navigation (Sidebar)

```
┌──────────────────────────────┐
│  🏠 RAG Service QuickWin     │
│  ──────────────────────────  │
│                              │
│  📊 Dashboard (Admin)        │
│                              │
│  📚 Knowledge Bases          │
│     └─ Tat ca KB (read-only)│
│                              │
│  ⚙ Quan tri                 │
│     ├─ Nguoi dung           │
│     ├─ Nhat ky (Audit)      │
│     ├─ DLQ                  │
│     └─ Cai dat & Quota      │
│                              │
│  ──────────────────────────  │
│                              │
│  👤 {Admin Name}            │
│     └─ Dang xuat            │
│                              │
└──────────────────────────────┘
```

### KB Detail — Tab Navigation

```
┌─────────────────────────────────────────────────────────┐
│  ← Knowledge Bases  /  {KB Name}                 [⋮]   │
│                                                          │
│  [Tai lieu] [Cau hinh Pipeline] [Truy van] [Chia se] [🗑]│
│  ─────────────────────────────────────────────────────── │
│                                                          │
│  {Tab Content}                                           │
└─────────────────────────────────────────────────────────┘
```

## 4.2 Breadcrumb Structure

| Screen | Breadcrumb |
|--------|-----------|
| Dashboard | Dashboard |
| KB List | Dashboard > Knowledge Bases |
| KB Detail | Dashboard > Knowledge Bases > {KB Name} |
| KB Pipeline Config | Dashboard > Knowledge Bases > {KB Name} > Cau hinh Pipeline |
| Document Detail | Dashboard > Knowledge Bases > {KB Name} > {Doc Name} |
| Admin Users | Admin > Nguoi dung |
| Admin Audit | Admin > Nhat ky |
| Admin DLQ | Admin > DLQ |

## 4.3 Content Hierarchy per Screen

### S-07: Pipeline Config (Core Screen)

```
1. KB Header (ten, visibility badge, stats)
2. Tab Navigation (Cau hinh Pipeline = active)
3. Pipeline Config Panel
   3.1 Preset Quick Select (4 cards ngang hang)
   3.2 Ingestion Pipeline (collapsible section)
       3.2.1 Chunking config (method dropdown, size slider, overlap slider)
       3.2.2 Embedding config (model display, content-type mapping table)
   3.3 Retrieval Pipeline (collapsible section)
       3.3.1 Search config (mode radio, weight sliders, top_k slider)
       3.3.2 Reranker config (toggle, model display, top_k slider, threshold slider)
       3.3.3 LLM config (model display, temperature slider, max_tokens slider, top_k_final slider)
   3.4 Action bar (Khoi phuc mac dinh | Luu cau hinh)
```

### S-08: Query Interface

```
1. KB Header (ten, stats, documents processing warning if any)
2. Tab Navigation (Truy van = active)
3. Query Input area (textarea + submit button)
4. Answer Panel
   4.1 Generated answer (markdown rendered)
   4.2 Sources list (expandable cards)
   4.3 Metadata bar (latency, search mode, result count)
```

## 4.4 Search & Filter Patterns

| Screen | Filter | Search |
|--------|--------|--------|
| KB List | Visibility (private/public/custom), Owned/Shared | Search by KB name |
| Document Table | Status, File type | Search by filename |
| Audit Logs | Time range, Action type, Actor, Resource type | Search by correlation_id |
| DLQ | KB, Error type, Time range | Search by document name |
| User List | Role, Status (active/inactive/dormant) | Search by name, email |

---

# 5. Design System Hints

## 5.1 Tone & Mood

- **Professional & Functional** — Day la tool cho knowledge workers, uu tien clarity va efficiency
- **Data-informed** — Hien thi du metrics (scores, latency, counts) nhung khong overwhelming
- **Approachable technical** — Dung thuiet ngu ky thuat (chunk, embedding, vector) nhung co tooltip giai thich
- **Confident & Clear** — Smart defaults tao cam giac "he thong da biet gi la tot nhat"

## 5.2 Color Scheme Direction

- **Mode:** Light mode (primary), Dark mode (optional V2)
- **Primary accent:** Blue (#2563EB hoac tuong tu) — professional, trustworthy
- **Secondary:** Slate/Gray (#64748B) — neutral cho text va borders
- **Status colors:**
  - Success/Completed: Green (#16A34A)
  - Error/Failed: Red (#DC2626)
  - Warning/Partial: Amber (#D97706)
  - Processing: Blue (#2563EB) + animation
  - Info: Sky blue (#0EA5E9)
  - Neutral/Cancelled: Gray (#6B7280)
- **Background:** White (#FFFFFF) main, Light gray (#F8FAFC) sections
- **Accent cho preset cards:** Subtle gradient hoac icon color differentiation

## 5.3 Typography Scale

| Level | Size | Weight | Usage |
|-------|------|--------|-------|
| H1 | 24px / 1.5rem | Bold (700) | Page title (Dashboard, KB Name) |
| H2 | 20px / 1.25rem | Semibold (600) | Section headers (Ingestion Pipeline, Retrieval Pipeline) |
| H3 | 16px / 1rem | Semibold (600) | Subsection headers (Chunking, Search) |
| Body | 14px / 0.875rem | Regular (400) | Default text, table content |
| Small | 12px / 0.75rem | Regular (400) | Captions, metadata, timestamps |
| Label | 14px / 0.875rem | Medium (500) | Form labels, badge text |
| Mono | 13px / 0.8125rem | Regular (400) | Code snippets, correlation IDs, config values |

**Font family:** Inter (hoac system font stack) cho body. JetBrains Mono cho code/config values.

## 5.4 Spacing Principles

- **Approach:** Moderate — khong qua chat, khong qua rong
- **Base unit:** 4px grid
- **Component spacing:** 16px (card padding), 24px (section gaps)
- **Page margins:** 32px desktop, 16px mobile
- **Card gap:** 16px trong grid
- **Form field gap:** 12px giua fields, 24px giua sections
- **Pipeline config:** Spacious ben trong sections (de scan va hieu tung parameter)

## 5.5 Key Interaction Patterns

| Pattern | Use case | Behavior |
|---------|----------|----------|
| **Modal/Dialog** | Tao KB, Conflict resolution, Confirmation delete | Center overlay, backdrop dim, focus trap, Escape to close |
| **Toast** | Success/error notification | Top-right stack, auto-dismiss 5-10s |
| **Collapsible Section** | Pipeline config sections | Click header toggle, smooth height animation, arrow icon rotate |
| **Slider** | Numeric config values | Drag handle, click track, keyboard arrows, real-time value display |
| **Tooltip** | Config parameter explanation | Hover/focus trigger, 200ms delay, positioned above/below, max-width 300px |
| **Drawer** | Document detail (mobile), Error detail | Slide from right, backdrop, full-height |
| **Tabs** | KB Detail navigation | Horizontal tabs, underline active, scroll on mobile |
| **Skeleton Loader** | Data loading states | Pulse animation, match layout shape |
| **Empty State** | No data screens | Illustration + description + CTA button |
| **Confirmation Dialog** | Destructive actions (delete, reset) | Modal voi clear warning text + 2 buttons |

## 5.6 Iconography

- **Style:** Outline icons (Lucide hoac Heroicons)
- **Size:** 16px (inline), 20px (button), 24px (navigation), 48px (empty state)
- **File type icons:** Distinct icon per type (PDF, Excel, Word, etc.)

---

# 6. Interaction Specifications

## 6.1 Page Transitions

| Transition | Animation | Duration |
|------------|-----------|----------|
| Navigate giua pages | Fade in content area | 200ms ease-out |
| Tab switch trong KB Detail | Slide + fade (horizontal) | 150ms ease-in-out |
| Modal open | Fade in backdrop + scale up modal (0.95 → 1.0) | 200ms ease-out |
| Modal close | Fade out backdrop + scale down modal | 150ms ease-in |
| Drawer open | Slide in from right | 250ms ease-out |
| Drawer close | Slide out to right | 200ms ease-in |

## 6.2 Feedback Patterns

### Loading Indicators

| Context | Pattern | Detail |
|---------|---------|--------|
| Page load | Skeleton loader | Full page skeleton matching layout |
| Data fetch (table) | Skeleton rows | 5-8 placeholder rows |
| Document upload | Progress bar per file | Linear progress + percentage + filename |
| Document ingestion | Step indicator | "Dang xu ly: PARSING → SEGMENTING → CHUNKING → EMBEDDING → INDEXING" |
| Query processing | Skeleton + text | "Dang tim kiem va phan tich..." voi pulsing dots |
| Button action (save, delete) | Button spinner | Replace button text voi spinner, disable button |
| Pipeline config save | Button spinner + toast | Spinner on save → Toast on complete |

### Success/Error Feedback

| Action | Success | Error |
|--------|---------|-------|
| Upload document | Toast "Upload thanh cong" + Document xuat hien trong list | Toast "Upload that bai: {reason}" + File show error state |
| Save pipeline config | Toast "Cau hinh da luu" + Badge update | Inline errors tren field loi |
| Query | Answer panel fill + sources | Error message trong answer area |
| Delete document | Toast "Da chuyen vao thung rac" + Row bien mat (fade out) | Toast "Khong the xoa: {reason}" |
| Share KB | Toast "Quyen truy cap da cap nhat" | Toast "Khong tim thay nguoi dung" |
| Retry failed doc | Status badge doi thanh PROCESSING | Toast "Khong the thu lai: {reason}" |

### Ingestion Progress (Real-time)

> **Architecture implication:** Polling approach (khong can WebSocket cho MVP)

```
Document status polling:
- Khi document status = PROCESSING:
  1. UI poll GET /documents/{id} moi 3 giay
  2. Cap nhat status badge va current_step
  3. Hien thi progress: PARSING → SEGMENTING → CHUNKING → EMBEDDING → INDEXING
  4. Khi status != PROCESSING → Dung polling
  5. Show final state (COMPLETED / FAILED / PARTIAL_FAILED)
```

| Step | Progress | Label |
|------|----------|-------|
| PARSING | 20% | Dang phan tich tai lieu... |
| SEGMENTING | 40% | Dang phan loai noi dung... |
| CHUNKING | 60% | Dang chia nho noi dung... |
| EMBEDDING | 80% | Dang tao vector... |
| INDEXING | 95% | Dang danh muc... |
| COMPLETED | 100% | Hoan tat! |

## 6.3 Real-time Elements

> **Decision cho Architecture:** Su dung **Polling** (khong dung WebSocket/SSE) cho MVP.
> Ly do: Don gian hoa implementation, phu hop voi scale POC (10-50 users).
> Future: Co the upgrade len SSE/WebSocket khi can real-time cho nhieu user hon.

| Element | Mechanism | Interval | Note |
|---------|-----------|----------|------|
| Document ingestion status | Polling | 3s khi PROCESSING, dung khi terminal state | `GET /documents/{id}` |
| Admin dashboard metrics | Polling | 30s | `GET /admin/dashboard/metrics` |
| DLQ badge count | Polling | 60s | `GET /admin/dlq?count_only=true` |
| Async query result | Polling | 2s khi PENDING/PROCESSING | `GET /jobs/{job_id}` |

## 6.4 Notifications (In-app)

| Trigger | Audience | Notification |
|---------|----------|-------------|
| Storage >= 80% quota | Admin | Banner warning tren Dashboard |
| DLQ co items moi | Admin | Badge counter tren sidebar menu "DLQ" |
| Circuit breaker OPEN | Admin | Alert banner tren Admin Dashboard |
| Error rate > 5% / 5 phut | Admin | Alert banner tren Admin Dashboard |
| Document ingestion completed | User | Toast (neu dang o cung KB page) |
| Document ingestion failed | User | Toast error + badge tren document list |
| KB duoc share cho user | User | (Future: notification center) — MVP: user thay KB xuat hien trong "Duoc chia se" |

## 6.5 Validation Feedback (Pipeline Config)

| Field | Validation | Feedback timing | Feedback type |
|-------|-----------|-----------------|--------------|
| chunk_size | 64-2048 | On blur + on submit | Inline error text duoi slider |
| chunk_overlap | 0 - 50% cua chunk_size | On change (real-time) | Inline error + slider limit |
| temperature | 0.0 - 2.0 | On blur | Inline error |
| top_k_retrieval | 1-100 | On blur | Inline error |
| top_k_final | 1-20 | On blur | Inline error |
| score_threshold | 0.0-1.0 | On blur | Inline error |
| vector_weight + text_weight | Sum = 1.0 | On change (real-time) | Auto-adjust: thay doi 1 gia tri → tu dong dieu chinh gia tri con lai |

---

## Gate Checklist: G2A — UX Design Reviewed

- [x] Moi use case trong PRD co user flow tuong ung (UF-001 → UF-012)
- [x] Moi user flow co error states (khong chi happy path)
- [x] Screen inventory day du — moi flow step map toi 1 screen (S-01 → S-15)
- [x] Components co tat ca states (default, loading, error, empty)
- [x] "Data needed from API" ghi ro cho moi screen va component
- [x] Accessibility requirements documented (aria labels, keyboard nav, screen reader)

---

*Document Version: 1.0*
*Generated from: 01_prd.md v1.2, 02_srs.md v1.2, 00-project-brief-v2.md*
