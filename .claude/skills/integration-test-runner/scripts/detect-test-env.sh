#!/bin/bash
# integration-test-runner/scripts/detect-test-env.sh
# Detect test environment cho RAG Service QuickWin
# Chuyên biệt cho: Python/FastAPI/pytest + PostgreSQL/Redis/MinIO
# Usage: bash detect-test-env.sh [project_root]

set -euo pipefail

PROJECT_ROOT="${1:-.}"

echo "=== DETECT TEST ENVIRONMENT — RAG Service QuickWin ==="
echo "Project root: $PROJECT_ROOT"
echo "======================================================"

# ─── 1. Python Runtime ───
echo ""
echo "=== PYTHON RUNTIME ==="

if command -v python3 &>/dev/null; then
  echo "  Python: $(python3 --version 2>&1)"
elif command -v python &>/dev/null; then
  echo "  Python: $(python --version 2>&1)"
else
  echo "  Python: KHONG TIM THAY"
fi

if command -v pip &>/dev/null; then
  echo "  pip: $(pip --version 2>&1 | head -1)"
fi

# ─── 2. Test Framework (pytest + dependencies) ───
echo ""
echo "=== TEST FRAMEWORK ==="

if [ -f "$PROJECT_ROOT/pyproject.toml" ]; then
  echo "  pyproject.toml: TIM THAY"

  # pytest
  if grep -qi "pytest" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  pytest: CO (trong pyproject.toml)"
  else
    echo "  pytest: KHONG CO trong pyproject.toml"
  fi

  # pytest-asyncio
  if grep -qi "pytest-asyncio" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  pytest-asyncio: CO"
  else
    echo "  pytest-asyncio: KHONG CO"
  fi

  # httpx (test client)
  if grep -qi "httpx" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  httpx: CO"
  else
    echo "  httpx: KHONG CO"
  fi

  # faker (test data)
  if grep -qi "faker" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  faker: CO"
  else
    echo "  faker: KHONG CO — de xuat cai them"
  fi

  # respx (HTTP mocking for httpx)
  if grep -qi "respx" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  respx: CO"
  else
    echo "  respx: KHONG CO — de xuat cai them (mock httpx calls)"
  fi

  # testcontainers
  if grep -qi "testcontainers" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  testcontainers: CO"
  else
    echo "  testcontainers: KHONG CO — co the dung Docker Compose thay the"
  fi

  # pytest-cov
  if grep -qi "pytest-cov" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  pytest-cov: CO"
  else
    echo "  pytest-cov: KHONG CO — de xuat cai them"
  fi

  # factory-boy
  if grep -qi "factory" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  factory-boy: CO"
  else
    echo "  factory-boy: KHONG CO"
  fi
else
  echo "  pyproject.toml: KHONG TIM THAY"
fi

# ─── 3. pytest Config ───
echo ""
echo "=== PYTEST CONFIG ==="

if [ -f "$PROJECT_ROOT/pyproject.toml" ]; then
  if grep -q "\[tool.pytest" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null; then
    echo "  [tool.pytest.ini_options]: CO"
    grep -A 10 "\[tool.pytest" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null | head -15
  else
    echo "  [tool.pytest.ini_options]: KHONG CO — can them"
  fi
fi

if [ -f "$PROJECT_ROOT/pytest.ini" ]; then
  echo "  pytest.ini: TIM THAY"
fi

if [ -f "$PROJECT_ROOT/setup.cfg" ]; then
  if grep -q "\[tool:pytest\]" "$PROJECT_ROOT/setup.cfg" 2>/dev/null; then
    echo "  setup.cfg [tool:pytest]: CO"
  fi
fi

# ─── 4. conftest.py ───
echo ""
echo "=== CONFTEST FILES ==="

find "$PROJECT_ROOT" -name "conftest.py" ! -path "*/.git/*" ! -path "*/__pycache__/*" 2>/dev/null | while read f; do
  echo "  $f"
  # Kiểm tra nội dung quan trọng
  if grep -q "AsyncClient" "$f" 2>/dev/null; then
    echo "    -> Co httpx AsyncClient fixture"
  fi
  if grep -q "ASGITransport" "$f" 2>/dev/null; then
    echo "    -> Co ASGITransport setup"
  fi
  if grep -q "create_async_engine\|AsyncSession" "$f" 2>/dev/null; then
    echo "    -> Co async DB session fixture"
  fi
  if grep -q "dependency_overrides" "$f" 2>/dev/null; then
    echo "    -> Co dependency override"
  fi
done

if [ -z "$(find "$PROJECT_ROOT" -name "conftest.py" ! -path "*/.git/*" 2>/dev/null)" ]; then
  echo "  KHONG TIM THAY conftest.py"
fi

# ─── 5. Existing Test Files ───
echo ""
echo "=== TEST FILES HIEN CO ==="

test_files=$(find "$PROJECT_ROOT/tests" -name "test_*.py" -o -name "*_test.py" 2>/dev/null | grep -v __pycache__ | wc -l)
echo "  Tong test files: $test_files"

if [ "$test_files" -gt 0 ]; then
  echo "  Danh sach:"
  find "$PROJECT_ROOT/tests" -name "test_*.py" -o -name "*_test.py" 2>/dev/null | grep -v __pycache__ | while read f; do
    echo "    $f"
  done
fi

# Phân loại
integration_tests=$(find "$PROJECT_ROOT/tests" -path "*/integration/*" -name "test_*.py" 2>/dev/null | grep -v __pycache__ | wc -l)
echo "  Integration tests: $integration_tests files"

# ─── 6. Test Environment Files ───
echo ""
echo "=== TEST ENVIRONMENT ==="

for envfile in ".env.test" ".env.testing" ".env.test.local"; do
  if [ -f "$PROJECT_ROOT/$envfile" ]; then
    echo "  $envfile: TIM THAY"
  fi
done

if [ -f "$PROJECT_ROOT/.env.example" ]; then
  echo "  .env.example: TIM THAY (co the dung lam template cho .env.test)"
fi

# ─── 7. Docker & Infrastructure ───
echo ""
echo "=== DOCKER & INFRASTRUCTURE ==="

# Docker
if command -v docker &>/dev/null; then
  echo "  Docker: $(docker --version 2>&1 | head -1)"
  if docker compose version &>/dev/null 2>&1; then
    echo "  Docker Compose: $(docker compose version 2>&1 | head -1)"
  fi
else
  echo "  Docker: KHONG TIM THAY"
fi

# Docker Compose files
if [ -f "$PROJECT_ROOT/docker-compose.yml" ]; then
  echo "  docker-compose.yml: TIM THAY"
  echo "    Services:"
  grep -E "^\s+\w+:" "$PROJECT_ROOT/docker-compose.yml" 2>/dev/null | head -10 | while read line; do
    echo "      $line"
  done
fi

if [ -f "$PROJECT_ROOT/docker-compose.test.yml" ]; then
  echo "  docker-compose.test.yml: TIM THAY"
else
  echo "  docker-compose.test.yml: KHONG CO — de xuat tao"
fi

# Running containers
if command -v docker &>/dev/null; then
  echo ""
  echo "  Containers dang chay:"
  running=$(docker ps --format '{{.Names}} ({{.Image}}) -> {{.Ports}}' 2>/dev/null | grep -iE "postgres|redis|minio|rag" | head -10)
  if [ -n "$running" ]; then
    echo "$running" | while read c; do echo "    $c"; done
  else
    echo "    Khong co container lien quan dang chay"
  fi
fi

# ─── 8. Infrastructure Detection ───
echo ""
echo "=== CAU HINH INFRASTRUCTURE ==="

echo "  PostgreSQL:"
grep -rn "DATABASE_URL\|postgres\|asyncpg" \
  --include="*.env*" --include="*.toml" --include="*.py" \
  "$PROJECT_ROOT" 2>/dev/null | grep -v __pycache__ | grep -v '.git' | head -5 | while read line; do
  echo "    $line"
done

echo ""
echo "  Redis:"
grep -rn "REDIS_URL\|redis://" \
  --include="*.env*" --include="*.toml" --include="*.py" \
  "$PROJECT_ROOT" 2>/dev/null | grep -v __pycache__ | grep -v '.git' | head -5 | while read line; do
  echo "    $line"
done

echo ""
echo "  MinIO:"
grep -rn "MINIO_\|minio" \
  --include="*.env*" --include="*.toml" --include="*.py" \
  "$PROJECT_ROOT" 2>/dev/null | grep -v __pycache__ | grep -v '.git' | head -5 | while read line; do
  echo "    $line"
done

echo ""
echo "  Celery:"
grep -rn "celery\|CELERY\|\.delay()\|\.apply_async" \
  --include="*.py" --include="*.toml" \
  "$PROJECT_ROOT" 2>/dev/null | grep -v __pycache__ | grep -v '.git' | head -5 | while read line; do
  echo "    $line"
done

# ─── 9. Alembic Migrations ───
echo ""
echo "=== ALEMBIC MIGRATIONS ==="

if [ -f "$PROJECT_ROOT/alembic.ini" ]; then
  echo "  alembic.ini: TIM THAY"
fi

if [ -d "$PROJECT_ROOT/alembic/versions" ]; then
  migration_count=$(find "$PROJECT_ROOT/alembic/versions" -name "*.py" ! -name "__*" 2>/dev/null | wc -l)
  echo "  Migration files: $migration_count"
fi

# ─── 10. App Structure ───
echo ""
echo "=== CAU TRUC APP ==="

echo "  Models:"
find "$PROJECT_ROOT/app/models" -name "*.py" ! -name "__*" ! -path "*__pycache__*" 2>/dev/null | while read f; do
  echo "    $(basename $f)"
done

echo "  Services:"
find "$PROJECT_ROOT/app/services" -name "*.py" ! -name "__*" ! -path "*__pycache__*" 2>/dev/null | while read f; do
  echo "    $(basename $f)"
done

echo "  API Endpoints:"
find "$PROJECT_ROOT/app/api" -name "*.py" ! -name "__*" ! -path "*__pycache__*" 2>/dev/null | while read f; do
  echo "    $(basename $f)"
done

# ─── Summary ───
echo ""
echo "=== TOM TAT ==="
echo "  Language:       Python 3.12+"
echo "  Framework:      FastAPI"
echo "  Test Framework: pytest + pytest-asyncio"
echo "  Test Client:    httpx AsyncClient + ASGITransport"
echo "  Database:       PostgreSQL 15+ (asyncpg + SQLAlchemy async)"
echo "  File Storage:   MinIO"
echo "  Cache/Queue:    Redis 7+"
echo "  Migrations:     Alembic"
echo ""
echo "=== DETECTION HOAN TAT ==="
