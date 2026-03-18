#!/bin/bash
# architecture-code-reviewer/scripts/scan-codebase.sh
# Script quét nhanh codebase RAG Service QuickWin để thu thập metadata cho review
# Tùy chỉnh cho: FastAPI + PostgreSQL + Milvus + Elasticsearch + MinIO + Redis + Celery
# Usage: bash scan-codebase.sh [project_root]

set -euo pipefail

PROJECT_ROOT="${1:-.}"

echo "=== SCANNING RAG SERVICE QUICKWIN CODEBASE ==="
echo "Project root: $PROJECT_ROOT"
echo ""

# ─── 1. Basic Stats ───
echo "=== CODEBASE STATS ==="
total_files=$(find "$PROJECT_ROOT" -type f \
  ! -path '*/__pycache__/*' ! -path '*/.git/*' ! -path '*/.venv/*' \
  ! -path '*/venv/*' ! -path '*/.mypy_cache/*' ! -path '*/.pytest_cache/*' \
  ! -path '*/node_modules/*' | wc -l)
echo "Tong so files (tru dependencies/cache): $total_files"

py_files=$(find "$PROJECT_ROOT" -name "*.py" -type f \
  ! -path '*/__pycache__/*' ! -path '*/.git/*' ! -path '*/.venv/*' \
  ! -path '*/venv/*' | wc -l)
echo "Python files: $py_files"

echo ""
echo "Files theo extension (top 15):"
find "$PROJECT_ROOT" -type f \
  ! -path '*/__pycache__/*' ! -path '*/.git/*' ! -path '*/.venv/*' \
  ! -path '*/venv/*' ! -path '*/.mypy_cache/*' | \
  sed 's/.*\.//' | sort | uniq -c | sort -rn | head -15

# ─── 2. Detect Tech Stack (Python/FastAPI specific) ───
echo ""
echo "=== TECH STACK DETECTION ==="

if [ -f "$PROJECT_ROOT/pyproject.toml" ]; then
  echo "[OK] pyproject.toml found"
  echo "  Dependencies:"
  grep -iE "(fastapi|sqlalchemy|pydantic|uvicorn|celery|redis|minio|pymilvus|elasticsearch|alembic|passlib|python-jose|bcrypt|httpx|aiofiles)" \
    "$PROJECT_ROOT/pyproject.toml" 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay dependencies)"
elif [ -f "$PROJECT_ROOT/requirements.txt" ]; then
  echo "[OK] requirements.txt found"
  echo "  Dependencies:"
  grep -iE "(fastapi|sqlalchemy|pydantic|uvicorn|celery|redis|minio|pymilvus|elasticsearch|alembic|passlib|python-jose|bcrypt|httpx|aiofiles)" \
    "$PROJECT_ROOT/requirements.txt" 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay dependencies)"
else
  echo "[WARN] Khong tim thay pyproject.toml hoac requirements.txt"
fi

# Kiểm tra FastAPI
if grep -rq "from fastapi\|import fastapi" "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null; then
  echo "[OK] FastAPI detected"
else
  echo "[WARN] FastAPI KHONG detected trong app/"
fi

# Kiểm tra SQLAlchemy async
if grep -rq "AsyncSession\|create_async_engine\|async_sessionmaker" "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null; then
  echo "[OK] SQLAlchemy Async detected"
else
  echo "[WARN] SQLAlchemy Async KHONG detected"
fi

# Kiểm tra Pydantic
if grep -rq "BaseModel\|BaseSettings\|ConfigDict" "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null; then
  echo "[OK] Pydantic detected"
else
  echo "[WARN] Pydantic KHONG detected"
fi

# Kiểm tra Alembic
if [ -d "$PROJECT_ROOT/alembic" ]; then
  migration_count=$(find "$PROJECT_ROOT/alembic/versions" -name "*.py" -type f 2>/dev/null | wc -l)
  echo "[OK] Alembic detected ($migration_count migration files)"
else
  echo "[WARN] Alembic directory KHONG found"
fi

# Kiểm tra Celery
if grep -rq "celery\|Celery\|@shared_task\|@app.task" "$PROJECT_ROOT/" --include="*.py" 2>/dev/null; then
  echo "[OK] Celery detected"
else
  echo "[INFO] Celery KHONG detected (chua implement?)"
fi

# ─── 3. Architecture Docs ───
echo ""
echo "=== TAI LIEU KIEN TRUC ==="

echo "  Business Logic (docs/01_Business_Logic/):"
find "$PROJECT_ROOT/docs/01_Business_Logic/" -name "*.md" -type f 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  System Architecture (docs/02_System_Architecture/):"
find "$PROJECT_ROOT/docs/02_System_Architecture/" -name "*.md" -type f 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  Data Integration (docs/03_Data_Integration/):"
find "$PROJECT_ROOT/docs/03_Data_Integration/" -name "*.md" -type f 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  Security Tiers (docs/04_Security_Tiers/):"
find "$PROJECT_ROOT/docs/04_Security_Tiers/" -name "*.md" -type f 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  POC & Roadmap (docs/05_POC_&_Roadmap/):"
find "$PROJECT_ROOT/docs/05_POC_&_Roadmap/" -name "*.md" -type f 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  Project Brief:"
ls -la "$PROJECT_ROOT/00-project-brief-v2.md" 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

echo "  Progress Tracking:"
ls -la "$PROJECT_ROOT/docs/PROGRESS.md" 2>/dev/null | sed 's/^/    /' || echo "    (khong tim thay)"

# ─── 4. Config Files ───
echo ""
echo "=== CONFIG FILES ==="
for cfg in pyproject.toml alembic.ini docker-compose.yml docker-compose.yaml \
  Dockerfile .env .env.example .gitignore \
  CLAUDE.md pytest.ini setup.cfg mypy.ini; do
  if [ -f "$PROJECT_ROOT/$cfg" ]; then
    echo "  [OK] $cfg"
  fi
done

# ─── 5. App Structure (layered architecture) ───
echo ""
echo "=== APP STRUCTURE (kien truc layered) ==="

echo "  API Layer (app/api/):"
find "$PROJECT_ROOT/app/api/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'

echo "  Service Layer (app/services/):"
find "$PROJECT_ROOT/app/services/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'

echo "  Model Layer (app/models/):"
find "$PROJECT_ROOT/app/models/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'

echo "  Schema Layer (app/schemas/):"
find "$PROJECT_ROOT/app/schemas/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'

echo "  Core Layer (app/core/):"
find "$PROJECT_ROOT/app/core/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'

echo "  Root files:"
for rf in config.py database.py main.py __init__.py; do
  if [ -f "$PROJECT_ROOT/app/$rf" ]; then
    echo "    [OK] app/$rf"
  fi
done

# ─── 6. Large Files (potential God objects) ───
echo ""
echo "=== LARGE PYTHON FILES (>200 lines) ==="
find "$PROJECT_ROOT/app/" -name "*.py" -type f ! -path '*/__pycache__/*' | \
  while read f; do
    lines=$(wc -l < "$f" 2>/dev/null || echo 0)
    if [ "$lines" -gt 200 ]; then echo "  $f: $lines lines"; fi
  done | sort -t: -k2 -rn | head -20

# ─── 7. Test Files ───
echo ""
echo "=== TEST FILES ==="

if [ -d "$PROJECT_ROOT/tests" ]; then
  echo "  Test directory: tests/"
  find "$PROJECT_ROOT/tests/" -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | sort | sed 's/^/    /'
  test_count=$(find "$PROJECT_ROOT/tests/" -name "*.py" -type f ! -path '*/__pycache__/*' ! -name "__init__.py" ! -name "conftest.py" 2>/dev/null | wc -l)
  echo "  Test files (tru __init__ va conftest): $test_count"
else
  echo "  [WARN] Thu muc tests/ KHONG found"
fi

# Kiểm tra conftest.py
if [ -f "$PROJECT_ROOT/tests/conftest.py" ] || [ -f "$PROJECT_ROOT/conftest.py" ]; then
  echo "  [OK] conftest.py found"
else
  echo "  [WARN] conftest.py KHONG found"
fi

# Kiểm tra pytest config
if grep -q "pytest\|tool.pytest" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
  echo "  [OK] pytest config in pyproject.toml"
elif [ -f "$PROJECT_ROOT/pytest.ini" ]; then
  echo "  [OK] pytest.ini found"
elif [ -f "$PROJECT_ROOT/setup.cfg" ] && grep -q "pytest" "$PROJECT_ROOT/setup.cfg" 2>/dev/null; then
  echo "  [OK] pytest config in setup.cfg"
else
  echo "  [WARN] pytest config KHONG found"
fi

# Test-to-source ratio
source_count=$(find "$PROJECT_ROOT/app/" -name "*.py" -type f ! -path '*/__pycache__/*' ! -name "__init__.py" 2>/dev/null | wc -l)
test_count=$(find "$PROJECT_ROOT/tests/" -name "*.py" -type f ! -path '*/__pycache__/*' ! -name "__init__.py" ! -name "conftest.py" 2>/dev/null | wc -l)
echo "  Source files: $source_count"
echo "  Test files: $test_count"
if [ "$source_count" -gt 0 ]; then
  ratio=$(echo "scale=1; $test_count * 100 / $source_count" | bc 2>/dev/null || echo "N/A")
  echo "  Test-to-source ratio: ${ratio}%"
fi

# ─── 8. Docker & Infrastructure ───
echo ""
echo "=== DOCKER & INFRASTRUCTURE ==="

if [ -f "$PROJECT_ROOT/docker-compose.yml" ] || [ -f "$PROJECT_ROOT/docker-compose.yaml" ]; then
  compose_file=$(ls "$PROJECT_ROOT/docker-compose.yml" "$PROJECT_ROOT/docker-compose.yaml" 2>/dev/null | head -1)
  echo "  [OK] Docker Compose found: $compose_file"
  echo "  Services defined:"
  grep -E "^\s+\w+:" "$compose_file" 2>/dev/null | grep -v "#" | sed 's/^/    /' | head -20
fi

if [ -f "$PROJECT_ROOT/Dockerfile" ]; then
  echo "  [OK] Dockerfile found"
fi

# ─── 9. Dependency Direction Check ───
echo ""
echo "=== DEPENDENCY DIRECTION CHECK ==="

echo "  API -> Models (vi pham: api KHONG nen import truc tiep tu models):"
violations=$(grep -rn "from app.models" "$PROJECT_ROOT/app/api/" --include="*.py" 2>/dev/null | grep -v "__pycache__" | head -10)
if [ -n "$violations" ]; then
  echo "$violations" | sed 's/^/    [WARN] /'
else
  echo "    [OK] Khong co vi pham"
fi

echo "  Models -> Services/API (vi pham: models KHONG nen import tu services hoac api):"
violations=$(grep -rn "from app.services\|from app.api" "$PROJECT_ROOT/app/models/" --include="*.py" 2>/dev/null | grep -v "__pycache__" | head -10)
if [ -n "$violations" ]; then
  echo "$violations" | sed 's/^/    [WARN] /'
else
  echo "    [OK] Khong co vi pham"
fi

# ─── 10. Security Quick Scan ───
echo ""
echo "=== QUICK SECURITY SCAN ==="

echo "  Hardcoded secrets:"
secrets_found=$(grep -rln -iE \
  "(password|secret|api.?key|access.?token|private.?key|jwt.?secret)\s*[:=]\s*['\"][^'\"]{8,}" \
  --include="*.py" --include="*.env" --include="*.yml" --include="*.yaml" --include="*.toml" \
  "$PROJECT_ROOT" 2>/dev/null | grep -v ".git\|__pycache__\|.venv\|venv" | head -10)
if [ -n "$secrets_found" ]; then
  echo "  [WARN] Co the co hardcoded secrets trong:"
  echo "$secrets_found" | sed 's/^/    /'
else
  echo "  [OK] Khong tim thay hardcoded secrets"
fi

echo "  Raw SQL queries:"
raw_sql=$(grep -rn "text(\|\.exec(\|f\".*SELECT\|f\".*INSERT\|f\".*UPDATE\|f\".*DELETE" \
  "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null | grep -v "__pycache__" | head -10)
if [ -n "$raw_sql" ]; then
  echo "  [WARN] Co the co raw SQL queries:"
  echo "$raw_sql" | sed 's/^/    /'
else
  echo "  [OK] Khong tim thay raw SQL queries"
fi

echo "  Bare except blocks:"
bare_except=$(grep -rn "except:" "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null | grep -v "__pycache__\|#" | head -10)
if [ -n "$bare_except" ]; then
  echo "  [WARN] Tim thay bare except:"
  echo "$bare_except" | sed 's/^/    /'
else
  echo "  [OK] Khong co bare except blocks"
fi

echo "  Endpoints thieu auth:"
echo "  (Danh sach endpoints - kiem tra manual xem co Depends(get_current_user) khong):"
grep -rn "@router\." "$PROJECT_ROOT/app/api/" --include="*.py" 2>/dev/null | \
  grep -v "__pycache__" | sed 's/^/    /' | head -20

echo "  .env in .gitignore:"
if grep -q "\.env" "$PROJECT_ROOT/.gitignore" 2>/dev/null; then
  echo "  [OK] .env trong .gitignore"
else
  echo "  [WARN] .env KHONG trong .gitignore"
fi

# ─── 11. Async/Await Quick Check ───
echo ""
echo "=== ASYNC/AWAIT QUICK CHECK ==="

echo "  Sync blocking trong async context:"
sync_issues=$(grep -rn "time\.sleep\|import requests\|from requests" \
  "$PROJECT_ROOT/app/" --include="*.py" 2>/dev/null | grep -v "__pycache__\|#" | head -10)
if [ -n "$sync_issues" ]; then
  echo "  [WARN] Sync blocking detected:"
  echo "$sync_issues" | sed 's/^/    /'
else
  echo "  [OK] Khong tim thay sync blocking"
fi

echo "  Lazy loading risks (relationships thieu eager loading config):"
lazy_risks=$(grep -rn "relationship(" "$PROJECT_ROOT/app/models/" --include="*.py" 2>/dev/null | \
  grep -v "lazy=\|__pycache__" | head -10)
if [ -n "$lazy_risks" ]; then
  echo "  [WARN] Relationships co the thieu lazy loading config:"
  echo "$lazy_risks" | sed 's/^/    /'
else
  echo "  [OK] Tat ca relationships co loading config"
fi

echo ""
echo "=== SCAN COMPLETE ==="
echo "Su dung du lieu nay lam input cho full architecture review."
echo "Chay: architecture-code-reviewer skill de tao report chi tiet."
