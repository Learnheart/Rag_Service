# RAG Service QuickWin - User Workflow Document

**Version:** 1.0.0  
**Last Updated:** 2025-01-27  
**Author:** Solution Architect Team  
**Document Type:** User Workflow & Feature Specification

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Key Features](#2-key-features)
3. [Target Users](#3-target-users)
4. [System Overview](#4-system-overview)
5. [Ingestion Pipeline Workflow](#5-ingestion-pipeline-workflow)
6. [Retrieval Pipeline Workflow](#6-retrieval-pipeline-workflow)
7. [Permission & Access Control](#7-permission--access-control)
8. [Data Versioning](#8-data-versioning)
9. [Configuration Options Reference](#9-configuration-options-reference)

---

## 1. Executive Summary

RAG Service QuickWin là một **No-Code RAG Platform** cho phép người dùng doanh nghiệp - đặc biệt là những người **không có background kỹ thuật** - có thể tự xây dựng và vận hành một hệ thống RAG (Retrieval-Augmented Generation) hoàn chỉnh chỉ thông qua giao diện cấu hình trực quan.

### Problem Statement

Hiện tại, việc xây dựng một hệ thống RAG đòi hỏi:
- Kiến thức sâu về Machine Learning, NLP, Vector Databases
- Kỹ năng lập trình để integrate các components
- Thời gian phát triển dài (weeks to months)

### Solution

RAG Service QuickWin cung cấp:
- **Configuration-Based Pipeline**: Xây dựng RAG pipeline hoàn chỉnh chỉ bằng UI config
- **Zero Code Required**: Không cần viết code, phù hợp cho Business Users, Analysts, Domain Experts
- **Production Ready**: Hệ thống đã tích hợp sẵn các best practices về xay dung RAG pipeline

---

## 2. Key Features

### 2.1 🎯 No-Code RAG Pipeline Builder

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                     NO-CODE RAG PIPELINE BUILDER                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  "Xây dựng hệ thống RAG hoàn chỉnh chỉ với 6 clicks"                           │
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  TRƯỚC ĐÂY (Traditional Approach)                                       │    │
│  │  ─────────────────────────────────                                      │    │
│  │  • Cần Developer với kiến thức ML/NLP                                   │    │
│  │  • Viết code để integrate: parsers, chunkers, embeddings, vector DB     │    │
│  │  • Setup infrastructure phức tạp                                        │    │
│  │  • Timeline: 4-8 weeks                                                  │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                     │                                            │
│                                     ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  VỚI RAG service (No-Code Approach)                                     │    │
│  │  ───────────────────────────────                                        │    │
│  │  • Bất kỳ ai cũng có thể tạo RAG pipeline                               │    │
│  │  • Chọn options từ UI, không viết code                                  │    │
│  │  • Infrastructure đã được quản lý sẵn                                   │    │
│  │  • Timeline: 10-15 minutes                                              │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

**Highlights:**
- Người dùng chỉ cần chọn các options từ giao diện
- Mỗi lựa chọn được áp dụng **đồng nhất cho toàn bộ data** trong pipeline
- Không cần hiểu về technical implementation
- Hệ thống tự động xử lý các phần phức tạp (parsing, embedding, indexing)

### 2.2 🔐 Role-Based Access Control (RBAC)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         RBAC - PHÂN QUYỀN ĐA CẤP                                │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  System Level                                                                    │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  ADMIN          • Quản lý toàn bộ hệ thống                              │    │
│  │                 • Quản lý users, groups, tenants                        │    │
│  │                 • Xem audit logs                                        │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                 │
│  Tenant Level                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    |
│  │  CONTRIBUTOR    • Upload documents                                      │    │
│  │                 • Không thể thay đổi pipeline config                    │    │
│  ├─────────────────────────────────────────────────────────────────────────┤    │
│  │  VIEWER         • Chỉ query/search                                      │    │
│  │                 • Không thể upload hoặc modify                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                 │
│  Resource Level (KB, Document)                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  • Public: Tất cả users trong tenant có thể access                      │    │
│  │  • Private: Chỉ owner có thể access                                     │    │
│  │  • Custom: Chỉ định users/groups cụ thể                                 │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 2.3 📦 Data Versioning

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           DATA VERSIONING                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Document Versioning                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                          │    │
│  │  Q3_Report.pdf                                                          │    │
│  │  ├── v1.0 (2024-10-01) ─ Initial upload                                 │    │
│  │  ├── v1.1 (2024-10-15) ─ Minor corrections                              │    │
│  │  └── v2.0 (2024-11-01) ─ Major update ← CURRENT                         │    │
│  │                                                                          │    │
│  │  Features:                                                               │    │
│  │  • Mỗi upload mới tạo version mới                                       │    │
│  │  • Có thể query theo version cụ thể hoặc "latest"                       │    │
│  │  • Rollback về version cũ khi cần                                       │    │
│  │  • Giữ lại history để audit                                             │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Pipeline Versioning                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                          │    │
│  │  ingestion-pipeline                                                      │    │
│  │  ├── v1.0 ─ semantic chunking, openai-large                             │    │
│  │  └── v2.0 ─ recursive chunking, cohere ← ACTIVE                         │    │
│  │                                                                          │    │
│  │  Features:                                                               │    │
│  │  • Thay đổi config tạo version mới                                      │    │
│  │  • Documents processed với version nào sẽ được tag                      │    │
│  │  • Có thể re-process documents với config mới                           │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 2.4 🔄 Unified Configuration

**Nguyên tắc quan trọng**: Mọi cấu hình được chọn sẽ được **áp dụng đồng nhất** cho toàn bộ data trong pipeline đó.

| Aspect | Behavior |
|--------|----------|
| **Chunking Strategy** | 1 strategy → áp dụng cho TẤT CẢ documents |
| **Embedding Model** | 1 model → TẤT CẢ chunks dùng chung |
| **Indexing Method** | 1 method → TẤT CẢ vectors indexed cùng cách |
| **Search Strategy** | 1 strategy → TẤT CẢ queries xử lý giống nhau |
| **LLM Model** | 1 model → TẤT CẢ answers generate cùng model |

Điều này đảm bảo:
- **Consistency**: Kết quả nhất quán, dễ dự đoán
- **Simplicity**: Dễ hiểu, dễ debug
- **Maintainability**: Dễ bảo trì và thay đổi

---

## 3. Target Users

### 3.1 Primary Users (Non-Technical)

| Role | Use Case | Benefit |
|------|----------|---------|
| **Business Analyst** | Tạo KB từ báo cáo, tài liệu phân tích | Tự phục vụ, không phụ thuộc IT |
| **Domain Expert** | Xây dựng knowledge base chuyên ngành | Kiểm soát nội dung và chất lượng |

### 3.2 Secondary Users (Technical)

| Role | Use Case | Benefit |
|------|----------|---------|
| **Developer** | Prototype RAG nhanh | Giảm thời gian development |
| **Data Scientist** | Test các strategies khác nhau | So sánh nhanh các approaches |
| **MLOps** | Quản lý và monitor pipelines | Centralized management |

---

## 4. System Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           SYSTEM OVERVIEW                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Journey                                                                    │
│                                                                                  │
│  ┌─────────┐    ┌─────────────────┐    ┌─────────────────┐    ┌─────────────┐  │
│  │  Login  │───▶│ Create/Select   │───▶│ Configure       │───▶│   Query     │  │
│  │         │    │ Knowledge Base  │    │ Pipelines       │    │             │  │
│  └─────────┘    └─────────────────┘    └─────────────────┘    └─────────────┘  │
│                                               │                                  │
│                         ┌─────────────────────┴─────────────────────┐           │
│                         ▼                                           ▼           │
│               ┌─────────────────┐                         ┌─────────────────┐   │
│               │   Ingestion     │                         │   Retrieval     │   │
│               │   Pipeline      │                         │   Pipeline      │   │
│               │   (6 Steps)     │                         │   (6 Steps)     │   │
│               └─────────────────┘                         └─────────────────┘   │
│                                                                                  │
│  ═══════════════════════════════════════════════════════════════════════════    │
│                                                                                  │
│  Two Main Workflows:                                                             │
│                                                                                  │
│  1. INGESTION: Upload Documents → Process → Index                               │
│     User configures: Permissions, Chunking, Embedding, Indexing, Database       │
│                                                                                  │
│  2. RETRIEVAL: Query → Search → Generate Answer                                 │
│     User configures: Search Strategy, Processing, Top K, Reranking, LLM         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Ingestion Pipeline Workflow

### 5.1 Overview

Người dùng cấu hình **6 bước** để định nghĩa cách documents được xử lý và lưu trữ:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                       INGESTION PIPELINE - 6 STEPS                               │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐                     │
│  │  1  │──▶│  2  │──▶│  3  │──▶│  4  │──▶│  5  │──▶│  6  │                     │
│  │Upload│  │Chunk│   │Embed│   │Index│   │ DB  │   │Perm │                     │
│  └─────┘   └─────┘   └─────┘   └─────┘   └─────┘   └─────┘                     │
│                                                                                  │
│  Step 1: Upload Documents & Set Document Permissions                            │
│  Step 2: Select Chunking Strategy                                               │
│  Step 3: Select Embedding Model                                                 │
│  Step 4: Select Indexing Method (Optional)                                      │
│  Step 5: Select Target Database(s)                                              │
│  Step 6: Set Knowledge Base Permissions                                         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Step-by-Step Details

#### Step 1: Upload Documents & Set Document Permissions

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 1: Upload & Document Permissions                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  1. Drag & drop hoặc browse để upload files                             │    │
│  │  2. Hệ thống tự động validate và detect file type                       │    │
│  │  3. Chọn permission cho các documents này:                              │    │
│  │     ○ Public    - Tất cả users trong KB có thể access                   │    │
│  │     ○ Private   - Chỉ owner có thể access                               │    │
│  │     ○ Custom    - Chọn users/groups cụ thể                              │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Supported File Types (Auto-detected):                                          │
│  ┌──────────┬────────────────────────────────────────────────────────────┐      │
│  │ Type     │ Extensions                                                 │      │
│  ├──────────┼────────────────────────────────────────────────────────────┤      │
│  │ PDF      │ .pdf                                                       │      │
│  │ Word     │ .docx, .doc                                                │      │
│  │ Excel    │ .xlsx, .xls, .csv                                          │      │
│  │ Image    │ .png, .jpg, .jpeg, .webp                                   │      │
│  │ Audio    │ .mp3, .wav, .m4a                                           │      │
│  │ HTML     │ .html, .htm                                                │      │
│  └──────────┴────────────────────────────────────────────────────────────┘      │
│                                                                                  │
│  ⚠️ Permission được áp dụng cho TẤT CẢ documents trong lần upload này          │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 2: Select Chunking Strategy

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 2: Chunking Strategy                                                      │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  1. Chọn 1 trong 6 chunking strategies:                                 │    │
│  │                                                                          │    │
│  │     ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                     │    │
│  │     │   Fixed     │ │  Semantic   │ │  Sentence   │                     │    │
│  │     │   Size      │ │             │ │             │                     │    │
│  │     └─────────────┘ └─────────────┘ └─────────────┘                     │    │
│  │     ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                     │    │
│  │     │  Recursive  │ │  Paragraph  │ │  Sliding    │                     │    │
│  │     │             │ │             │ │  Window     │                     │    │
│  │     └─────────────┘ └─────────────┘ └─────────────┘                     │    │
│  │                                                                          │    │
│  │  2. Cấu hình parameters:                                                │    │
│  │     • Chunk Size: [128 ──────●────── 2048] 512 tokens                   │    │
│  │     • Overlap:    [0 ────●──────────── 200] 50 tokens                   │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Strategy được áp dụng cho TẤT CẢ documents trong pipeline này              │
│                                                                                  │
│  Strategy Descriptions:                                                          │
│  ┌──────────────┬────────────────────────────────────────────────────────┐      │
│  │ Fixed Size   │ Chia theo số lượng tokens cố định                      │      │
│  │ Semantic     │ Chia theo ngữ nghĩa sử dụng embeddings                 │      │
│  │ Sentence     │ Chia theo ranh giới câu                                │      │
│  │ Recursive    │ Chia theo cấu trúc (headers → paragraphs → sentences)  │      │
│  │ Paragraph    │ Chia theo ranh giới đoạn văn                           │      │
│  │ Sliding      │ Cửa sổ trượt với overlap                               │      │
│  └──────────────┴────────────────────────────────────────────────────────┘      │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 3: Select Embedding Model

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 3: Embedding Model                                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn 1 embedding model:                                                │    │
│  │                                                                          │    │
│  │  ┌─────────────────┐  ┌─────────────────┐                               │    │
│  │  │ OpenAI Large    │  │ OpenAI Small    │                               │    │
│  │  │ 1536 dims       │  │ 1536 dims       │                               │    │
│  │  │ Best quality    │  │ Fast            │                               │    │
│  │  └─────────────────┘  └─────────────────┘                               │    │
│  │                                                                          │    │
│  │  ┌─────────────────┐  ┌─────────────────┐                               │    │
│  │  │ Cohere v3       │  │ BGE Large       │                               │    │
│  │  │ 1024 dims       │  │ 1024 dims       │                               │    │
│  │  │ Great quality   │  │ Local/Private   │                               │    │
│  │  └─────────────────┘  └─────────────────┘                               │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Model được áp dụng cho TẤT CẢ chunks trong pipeline này                    │
│  ⚠️ Retrieval pipeline sẽ tự động sync model này                               │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 4: Select Indexing Method (Optional)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 4: Indexing Method (Optional)                                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn 1 indexing method (default = Auto):                               │    │
│  │                                                                          │    │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐                    │    │
│  │  │   Auto   │ │   HNSW   │ │ IVF Flat │ │   Flat   │                    │    │
│  │  │ (Default)│ │          │ │          │ │          │                    │    │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘                    │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Method Descriptions:                                                            │
│  ┌──────────┬──────────────────────────────────────────────────────────────┐    │
│  │ Auto     │ Hệ thống tự chọn dựa trên data size (Recommended)            │    │
│  │ HNSW     │ Nhanh, approximate search, phù hợp production                │    │
│  │ IVF Flat │ Cân bằng giữa speed và accuracy                              │    │
│  │ Flat     │ Exact search, chậm nhưng chính xác 100%                      │    │
│  └──────────┴──────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Method được áp dụng cho TẤT CẢ vectors trong pipeline này                  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 5: Select Target Database(s)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 5: Database Selection                                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn database(s) để lưu trữ:                                           │    │
│  │                                                                          │    │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐               │    │
│  │  │    Milvus      │ │ Elasticsearch  │ │     Both       │               │    │
│  │  │    (Vector)    │ │   (Fulltext)   │ │  (Recommended) │               │    │
│  │  │                │ │                │ │                │               │    │
│  │  │ Semantic search│ │ Keyword search │ │ Hybrid search  │               │    │
│  │  └────────────────┘ └────────────────┘ └────────────────┘               │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Impact on Retrieval:                                                            │
│  ┌────────────────────┬──────────────────────────────────────────────────┐      │
│  │ Selection          │ Available Search Strategies                      │      │
│  ├────────────────────┼──────────────────────────────────────────────────┤      │
│  │ Milvus only        │ Semantic search only                             │      │
│  │ Elasticsearch only │ Text search only                                 │      │
│  │ Both               │ Semantic, Text, or Hybrid search                 │      │
│  └────────────────────┴──────────────────────────────────────────────────┘      │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 6: Set Knowledge Base Permissions

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 6: Knowledge Base Permissions                                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn permission level cho Knowledge Base:                              │    │
│  │                                                                          │    │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐               │    │
│  │  │    Public      │ │    Private     │ │    Custom      │               │    │
│  │  │                │ │                │ │                │               │    │
│  │  │ Everyone in    │ │ Owner only     │ │ Select users   │               │    │
│  │  │ tenant can     │ │ can access     │ │ and groups     │               │    │
│  │  │ access         │ │                │ │                │               │    │
│  │  └────────────────┘ └────────────────┘ └────────────────┘               │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Permission Hierarchy:                                                           │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  KB Permission (Step 6)                                                  │    │
│  │       │                                                                  │    │
│  │       └──▶ Default for documents that use "Inherit"                     │    │
│  │                                                                          │    │
│  │  Document Permission (Step 1)                                            │    │
│  │       │                                                                  │    │
│  │       ├──▶ Inherit: Use KB permission                                   │    │
│  │       └──▶ Override: Public / Private / Custom                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 5.3 Background Processing

Sau khi user hoàn thành 6 steps, hệ thống tự động xử lý:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                       BACKGROUND PROCESSING (Automatic)                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Auto Parse  │───▶│   Chunking   │───▶│  Embedding   │───▶│   Indexing   │  │
│  │              │    │              │    │              │    │              │  │
│  │ Detect type  │    │ Apply user's │    │ Apply user's │    │ Store to     │  │
│  │ & extract    │    │ strategy to  │    │ model to     │    │ selected     │  │
│  │ content      │    │ ALL docs     │    │ ALL chunks   │    │ database(s)  │  │
│  └──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘  │
│                                                                                  │
│  User can monitor progress via UI:                                               │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Processing: Q3_Report.pdf                                              │    │
│  │  [████████████░░░░░░░░] 60% - Embedding chunks...                       │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Retrieval Pipeline Workflow

### 6.1 Overview

Người dùng cấu hình **6 bước** để định nghĩa cách queries được xử lý:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                       RETRIEVAL PIPELINE - 6 STEPS                               │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐                     │
│  │  1  │──▶│  2  │──▶│  3  │──▶│  4  │──▶│  5  │──▶│  6  │                     │
│  │Strat│   │Proc │   │Embed│   │Top K│   │Rank │   │ LLM │                     │
│  └─────┘   └─────┘   └─────┘   └─────┘   └─────┘   └─────┘                     │
│                                                                                  │
│  Step 1: Select Retrieval Strategy                                              │
│  Step 2: Configure Prompt Processing (Optional)                                 │
│  Step 3: Embedding Model (Auto-synced)                                          │
│  Step 4: Select Top K Results                                                   │
│  Step 5: Configure Reranking (Optional)                                         │
│  Step 6: Select LLM Model                                                       │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 Step-by-Step Details

#### Step 1: Select Retrieval Strategy

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 1: Retrieval Strategy                                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn 1 retrieval strategy:                                             │    │
│  │                                                                          │    │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐               │    │
│  │  │   Semantic     │ │  Text Search   │ │    Hybrid      │               │    │
│  │  │                │ │                │ │  (Recommended) │               │    │
│  │  │ Vector search  │ │ Keyword/BM25   │ │ Both combined  │               │    │
│  │  │ via Milvus     │ │ via Elastic    │ │                │               │    │
│  │  └────────────────┘ └────────────────┘ └────────────────┘               │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  If Hybrid selected:                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Configure weight distribution:                                         │    │
│  │                                                                          │    │
│  │  Semantic [════════════●══════════] Text                                │    │
│  │           60%                  40%                                       │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Strategy được áp dụng cho TẤT CẢ queries trong pipeline này                │
│                                                                                  │
│  Availability based on Ingestion config:                                         │
│  ┌────────────────────┬──────────────────────────────────────────────────┐      │
│  │ Database Selected  │ Available Strategies                             │      │
│  ├────────────────────┼──────────────────────────────────────────────────┤      │
│  │ Milvus only        │ Semantic ✓, Text ✗, Hybrid ✗                     │      │
│  │ Elasticsearch only │ Semantic ✗, Text ✓, Hybrid ✗                     │      │
│  │ Both               │ Semantic ✓, Text ✓, Hybrid ✓                     │      │
│  └────────────────────┴──────────────────────────────────────────────────┘      │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 2: Configure Prompt Processing (Optional)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 2: Prompt Processing (Optional)                                           │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn các methods để pre-process query (multi-select):                  │    │
│  │  Default = None (query sử dụng nguyên gốc)                              │    │
│  │                                                                          │    │
│  │  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐           │    │
│  │  │ Query Expansion │ │  Spell Check    │ │ Language Detect │           │    │
│  │  │  ☐              │ │  ☐              │ │  ☐              │           │    │
│  │  └─────────────────┘ └─────────────────┘ └─────────────────┘           │    │
│  │                                                                          │    │
│  │  ┌─────────────────┐ ┌─────────────────┐                                │    │
│  │  │ Query Rewrite   │ │ Intent Classify │                                │    │
│  │  │  ☐              │ │  ☐              │                                │    │
│  │  └─────────────────┘ └─────────────────┘                                │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Method Descriptions:                                                            │
│  ┌──────────────────┬────────────────────────────────────────────────────┐      │
│  │ Query Expansion  │ Tạo các biến thể của query để tìm kiếm rộng hơn    │      │
│  │ Spell Check      │ Sửa lỗi chính tả trong query                       │      │
│  │ Language Detect  │ Phát hiện ngôn ngữ và xử lý phù hợp                │      │
│  │ Query Rewrite    │ Viết lại query để optimize cho retrieval           │      │
│  │ Intent Classify  │ Phân loại intent của user                          │      │
│  └──────────────────┴────────────────────────────────────────────────────┘      │
│                                                                                  │
│  ⚠️ Methods được áp dụng cho TẤT CẢ queries trong pipeline này                 │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 3: Embedding Model (Auto-synced)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 3: Embedding Model (Auto-synced)                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  ╔═══════════════════════════════════════════════════════════════════╗  │    │
│  │  ║  ✓ Auto-synced from Ingestion Pipeline                            ║  │    │
│  │  ╠═══════════════════════════════════════════════════════════════════╣  │    │
│  │  ║                                                                    ║  │    │
│  │  ║  Model: OpenAI Large (text-embedding-3-large)                     ║  │    │
│  │  ║  Dimensions: 1536                                                 ║  │    │
│  │  ║                                                                    ║  │    │
│  │  ║  ⚠️ Không thể thay đổi - phải match với ingestion để đảm bảo     ║  │    │
│  │  ║     kết quả chính xác                                             ║  │    │
│  │  ╚═══════════════════════════════════════════════════════════════════╝  │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  No user action required - Display only                                          │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 4: Select Top K Results

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 4: Top K Results                                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn số lượng chunks để retrieve:                                      │    │
│  │                                                                          │    │
│  │  Top K: [1 ──────────────────●──────────────────── 50]                  │    │
│  │                              10                                          │    │
│  │                                                                          │    │
│  │  ┌─────────────────────┬─────────────────────────────────┐              │    │
│  │  │ Lower (1-5)         │ More relevant, less coverage    │              │    │
│  │  │ Medium (10-20)      │ Balanced (Recommended)          │              │    │
│  │  │ Higher (30-50)      │ More coverage, may include noise│              │    │
│  │  └─────────────────────┴─────────────────────────────────┘              │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Áp dụng cho TẤT CẢ queries trong pipeline này                              │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 5: Configure Reranking (Optional)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 5: Reranking (Optional)                                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  1. Enable/Disable:                                                     │    │
│  │     Reranking: [ OFF ──●── ON ]                                         │    │
│  │                                                                          │    │
│  │  2. If enabled, select model:                                           │    │
│  │                                                                          │    │
│  │     ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐         │    │
│  │     │ BGE Reranker v2 │ │ BGE Reranker    │ │ Cohere Rerank   │         │    │
│  │     │                 │ │ Large           │ │                 │         │    │
│  │     │ Best quality    │ │ Balanced        │ │ Fast            │         │    │
│  │     └─────────────────┘ └─────────────────┘ └─────────────────┘         │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  What is Reranking?                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Reranking sử dụng cross-encoder model để đánh giá lại relevance       │    │
│  │  của mỗi chunk với query, cải thiện chất lượng kết quả.                │    │
│  │                                                                          │    │
│  │  Trade-off: Chất lượng cao hơn nhưng tăng latency                       │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Áp dụng cho TẤT CẢ queries trong pipeline này                              │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

#### Step 6: Select LLM Model

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  STEP 6: LLM Model                                                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Chọn LLM để generate answer:                                           │    │
│  │                                                                          │    │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                        │    │
│  │  │   GPT-4     │ │ GPT-3.5     │ │ Claude 3    │                        │    │
│  │  │             │ │ Turbo       │ │ Opus        │                        │    │
│  │  │ Most capable│ │ Fast/Cheap  │ │ Reasoning   │                        │    │
│  │  └─────────────┘ └─────────────┘ └─────────────┘                        │    │
│  │                                                                          │    │
│  │  ┌─────────────┐ ┌─────────────┐                                        │    │
│  │  │ Claude 3    │ │ Gemini Pro  │                                        │    │
│  │  │ Sonnet      │ │             │                                        │    │
│  │  │ Balanced    │ │ Multimodal  │                                        │    │
│  │  └─────────────┘ └─────────────┘                                        │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  ⚠️ Model được áp dụng để generate TẤT CẢ answers trong pipeline này          │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Permission & Access Control

### 7.1 RBAC Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      ROLE-BASED ACCESS CONTROL                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  System Roles                                                                    │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Role           │ Permissions                                           │    │
│  ├─────────────────┼───────────────────────────────────────────────────────│    │
│  │  ADMIN          │ • Manage all tenants, users, system settings          │    │
│  │                 │ • View all audit logs                                 │    │
│  │                 │ • System configuration                                │    │
│  ├─────────────────┼───────────────────────────────────────────────────────│    │
│  │  TENANT_ADMIN   │ • Manage users within tenant                          │    │
│  │                 │ • Create/delete Knowledge Bases                       │    │
│  │                 │ • Manage tenant-level settings                        │    │
│  ├─────────────────┼───────────────────────────────────────────────────────│    │
│  │  KB_MANAGER     │ • Create and configure pipelines                      │    │
│  │                 │ • Upload/delete documents                             │    │
│  │                 │ • Manage KB permissions                               │    │
│  ├─────────────────┼───────────────────────────────────────────────────────│    │
│  │  CONTRIBUTOR    │ • Upload documents to assigned KBs                    │    │
│  │                 │ • Cannot modify pipeline config                       │    │
│  ├─────────────────┼───────────────────────────────────────────────────────│    │
│  │  VIEWER         │ • Query assigned KBs only                             │    │
│  │                 │ • Read-only access                                    │    │
│  └─────────────────┴───────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 7.2 Resource-Level Permissions

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      RESOURCE PERMISSIONS                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Knowledge Base Level                                                           │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Option    │ Who Can Access                                             │    │
│  ├────────────┼────────────────────────────────────────────────────────────│    │
│  │  Public    │ All users within the tenant                                │    │
│  │  Private   │ Owner only                                                 │    │
│  │  Custom    │ Specified users and/or groups                              │    │
│  └────────────┴────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Document Level                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  Option    │ Behavior                                                   │    │
│  ├────────────┼────────────────────────────────────────────────────────────│    │
│  │  Inherit   │ Use KB-level permission (default)                          │    │
│  │  Public    │ Override: all users can access this doc                    │    │
│  │  Private   │ Override: owner only                                       │    │
│  │  Custom    │ Override: specified users/groups                           │    │
│  └────────────┴────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Permission Check Flow:                                                          │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                          │    │
│  │  User Query ──▶ Check KB Permission ──▶ Check Doc Permission            │    │
│  │                      │                        │                          │    │
│  │                      │                        │                          │    │
│  │                      ▼                        ▼                          │    │
│  │              Can access KB?           Can access Doc?                    │    │
│  │                   │                        │                             │    │
│  │              YES  │  NO                YES │  NO                         │    │
│  │               │   │                    │   │                             │    │
│  │               ▼   ▼                    ▼   ▼                             │    │
│  │           Continue  Deny          Include  Exclude                       │    │
│  │                                   in results                             │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. Data Versioning

### 8.1 Document Versioning

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         DOCUMENT VERSIONING                                      │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Version Lifecycle:                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                          │    │
│  │  Upload v1.0 ───▶ Upload v1.1 ───▶ Upload v2.0                          │    │
│  │       │               │               │                                  │    │
│  │       │               │               └── CURRENT (is_latest = true)    │    │
│  │       │               └── Archived (is_latest = false)                  │    │
│  │       └── Archived (is_latest = false)                                  │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Versioning Rules:                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  • Mỗi upload mới của cùng filename → tạo version mới                   │    │
│  │  • Version cũ được giữ lại, đánh dấu is_latest = false                  │    │
│  │  • Query mặc định chỉ search trên latest version                        │    │
│  │  • Có thể query specific version nếu cần                                │    │
│  │  • Admin có thể rollback về version cũ                                  │    │
│  │  • Có thể xóa versions cũ để tiết kiệm storage                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  User Actions:                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  • View version history của document                                    │    │
│  │  • Compare versions                                                     │    │
│  │  • Rollback to previous version                                         │    │
│  │  • Delete old versions                                                  │    │
│  │  • Query specific version                                               │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 8.2 Pipeline Versioning

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         PIPELINE VERSIONING                                      │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  When Config Changes:                                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                          │    │
│  │  Pipeline v1.0                    Pipeline v2.0                         │    │
│  │  ┌─────────────────────┐         ┌─────────────────────┐                │    │
│  │  │ chunking: semantic  │   ──▶   │ chunking: recursive │                │    │
│  │  │ embedding: openai   │  EDIT   │ embedding: cohere   │                │    │
│  │  └─────────────────────┘         └─────────────────────┘                │    │
│  │                                          │                               │    │
│  │                                          ▼                               │    │
│  │                                  New version created                     │    │
│  │                                  Old version archived                    │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│  Impact on Documents:                                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  • Documents processed với v1.0 sẽ được tag pipeline_version = "1.0"   │    │
│  │  • New uploads sẽ dùng v2.0                                             │    │
│  │  • User có thể chọn re-process existing docs với v2.0                   │    │
│  │  • Chunks từ different versions có thể coexist                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. Configuration Options Reference

### 9.1 Ingestion Pipeline Options

| Step | Option | Values | Default |
|------|--------|--------|---------|
| **1. Upload** | File Types | pdf, docx, xlsx, csv, png, jpg, mp3, wav, html | All |
| | Max File Size | 1MB - 100MB | 50MB |
| | Document Permission | public, private, custom | private |
| **2. Chunking** | Strategy | fixed, semantic, sentence, recursive, paragraph, sliding_window | semantic |
| | Chunk Size | 128 - 2048 tokens | 512 |
| | Chunk Overlap | 0 - 200 tokens | 50 |
| **3. Embedding** | Model | openai-large, openai-small, cohere, bge-large | openai-large |
| **4. Indexing** | Method | auto, hnsw, ivf_flat, flat | auto |
| **5. Database** | Targets | milvus, elasticsearch, both | both |
| **6. KB Permission** | Type | public, private, custom | private |

### 9.2 Retrieval Pipeline Options

| Step | Option | Values | Default |
|------|--------|--------|---------|
| **1. Strategy** | Search Type | semantic, text, hybrid | hybrid |
| | Vector Weight (hybrid) | 0.0 - 1.0 | 0.6 |
| **2. Processing** | Methods | query_expansion, spell_check, language_detection, query_rewrite, intent_classification | none |
| **3. Embedding** | Model | (auto-synced) | - |
| **4. Top K** | Results | 1 - 50 | 10 |
| **5. Reranking** | Enabled | true, false | false |
| | Model | bge-reranker-v2, bge-reranker-large, cohere-rerank | bge-reranker-v2 |
| **6. LLM** | Model | gpt-4, gpt-3.5-turbo, claude-3-opus, claude-3-sonnet, gemini-pro | gpt-4 |

---

*Document Version: 1.0.0*  
*Last Updated: 2025-01-27*