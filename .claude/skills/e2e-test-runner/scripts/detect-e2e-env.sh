#!/bin/bash
# e2e-test-runner/scripts/detect-e2e-env.sh
# Phát hiện môi trường E2E test cho API-only RAG Service
# Kiểm tra Docker Compose services, ports, FastAPI, test framework
# Usage: bash detect-e2e-env.sh [project_root]

set -euo pipefail

PROJECT_ROOT="${1:-.}"

echo "Phat hien moi truong E2E test: $PROJECT_ROOT"
echo "=================================================="

# --- 1. FastAPI Application ---
echo ""
echo "=== FASTAPI APPLICATION ==="

# Tìm FastAPI app
if [ -f "$PROJECT_ROOT/app/main.py" ]; then
  echo "  app/main.py: TIM THAY"
  grep -n "FastAPI\|app = " "$PROJECT_ROOT/app/main.py" 2>/dev/null | head -5 | sed 's/^/    /'
else
  echo "  app/main.py: KHONG TIM THAY"
fi

# API routers
echo "  API Routers:"
if [ -d "$PROJECT_ROOT/app/api" ]; then
  find "$PROJECT_ROOT/app/api" -name "*.py" ! -name "__init__.py" 2>/dev/null | \
    sed 's/^/    /'
fi

# API endpoints
echo "  API Endpoints:"
grep -rn "@router\.\(get\|post\|put\|patch\|delete\)" \
  --include="*.py" "$PROJECT_ROOT/app/" 2>/dev/null | \
  grep -v __pycache__ | head -20 | sed 's/^/    /'

# --- 2. Docker Compose Services ---
echo ""
echo "=== DOCKER COMPOSE SERVICES ==="

if [ -f "$PROJECT_ROOT/docker-compose.yml" ] || [ -f "$PROJECT_ROOT/docker-compose.yaml" ]; then
  echo "  docker-compose.yml: TIM THAY"

  # Parse services
  echo "  Services:"
  grep -E "^\s+\w+:" "$PROJECT_ROOT"/docker-compose*.yml 2>/dev/null | \
    grep -v "#" | grep -v "image:" | grep -v "container_name:" | \
    grep -v "environment:" | grep -v "ports:" | grep -v "volumes:" | \
    grep -v "healthcheck:" | grep -v "test:" | grep -v "command:" | \
    head -10 | sed 's/^/    /'

  # Parse ports
  echo "  Ports:"
  grep -A1 "ports:" "$PROJECT_ROOT"/docker-compose*.yml 2>/dev/null | \
    grep -E "\"[0-9]" | sed 's/^/    /'
else
  echo "  docker-compose.yml: KHONG TIM THAY"
fi

# --- 3. Service Ports Check ---
echo ""
echo "=== KIEM TRA SERVICE PORTS ==="

# PostgreSQL (5432)
echo -n "  PostgreSQL (5432): "
if command -v pg_isready &>/dev/null; then
  pg_isready -h localhost -p 5432 -U postgres 2>/dev/null && echo "OK" || echo "KHONG KET NOI DUOC"
elif command -v docker &>/dev/null && docker ps 2>/dev/null | grep -q postgres; then
  echo "DANG CHAY (Docker)"
else
  # Thử kết nối TCP
  timeout 2 bash -c 'echo > /dev/tcp/localhost/5432' 2>/dev/null && echo "PORT MO" || echo "KHONG KET NOI DUOC"
fi

# Redis (6379)
echo -n "  Redis (6379): "
if command -v redis-cli &>/dev/null; then
  redis-cli -h localhost -p 6379 ping 2>/dev/null | grep -q PONG && echo "OK" || echo "KHONG KET NOI DUOC"
elif command -v docker &>/dev/null && docker ps 2>/dev/null | grep -q redis; then
  echo "DANG CHAY (Docker)"
else
  timeout 2 bash -c 'echo > /dev/tcp/localhost/6379' 2>/dev/null && echo "PORT MO" || echo "KHONG KET NOI DUOC"
fi

# MinIO API (9000)
echo -n "  MinIO API (9000): "
curl -sf http://localhost:9000/minio/health/live 2>/dev/null && echo "OK" || echo "KHONG KET NOI DUOC"

# MinIO Console (9001)
echo -n "  MinIO Console (9001): "
timeout 2 bash -c 'echo > /dev/tcp/localhost/9001' 2>/dev/null && echo "PORT MO" || echo "KHONG KET NOI DUOC"

# FastAPI (8000)
echo -n "  FastAPI (8000): "
curl -sf http://localhost:8000/health 2>/dev/null && echo "OK" || echo "KHONG KET NOI DUOC"

# Milvus (19530) - tuong lai
echo -n "  Milvus (19530): "
timeout 2 bash -c 'echo > /dev/tcp/localhost/19530' 2>/dev/null && echo "PORT MO" || echo "KHONG CO (chua trien khai)"

# Elasticsearch (9200) - tuong lai
echo -n "  Elasticsearch (9200): "
curl -sf http://localhost:9200/_cluster/health 2>/dev/null && echo "OK" || echo "KHONG CO (chua trien khai)"

# --- 4. Docker Container Health ---
echo ""
echo "=== DOCKER CONTAINER STATUS ==="

if command -v docker &>/dev/null; then
  # Liệt kê containers liên quan
  docker ps --format "  {{.Names}}: {{.Status}}" 2>/dev/null | \
    grep -iE "(rag|postgres|redis|minio|milvus|elastic|celery)" || \
    echo "  Khong tim thay containers lien quan"
else
  echo "  Docker khong co san"
fi

# --- 5. FastAPI Configuration ---
echo ""
echo "=== FASTAPI CONFIGURATION ==="

# Config file
if [ -f "$PROJECT_ROOT/app/config.py" ]; then
  echo "  app/config.py: TIM THAY"
  grep -n "class\|PORT\|HOST\|DATABASE\|REDIS\|MINIO\|MILVUS\|ELASTIC" \
    "$PROJECT_ROOT/app/config.py" 2>/dev/null | head -15 | sed 's/^/    /'
fi

# .env files
for env in "$PROJECT_ROOT/.env" "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/.env.e2e"; do
  if [ -f "$env" ]; then
    echo "  $(basename $env): TIM THAY"
    grep -iE "(PORT|URL|HOST|DATABASE|REDIS|MINIO|MILVUS|ELASTIC)" "$env" 2>/dev/null | \
      grep -v "^#" | head -10 | sed 's/^/    /'
  fi
done

# --- 6. Test Framework ---
echo ""
echo "=== TEST FRAMEWORK ==="

# pyproject.toml
if [ -f "$PROJECT_ROOT/pyproject.toml" ]; then
  echo "  pyproject.toml: TIM THAY"
  grep -iE "(pytest|httpx|asyncio)" "$PROJECT_ROOT/pyproject.toml" 2>/dev/null | \
    head -10 | sed 's/^/    /'
fi

# Installed packages
echo "  Packages da cai:"
pip list 2>/dev/null | grep -iE "(pytest|httpx|asyncio|fastapi)" | sed 's/^/    /' || \
  echo "    Khong kiem tra duoc pip list"

# Existing test files
echo "  Test files:"
find "$PROJECT_ROOT/tests" -name "*.py" ! -name "__init__.py" 2>/dev/null | \
  head -20 | sed 's/^/    /'

# conftest files
echo "  conftest.py files:"
find "$PROJECT_ROOT/tests" -name "conftest.py" 2>/dev/null | sed 's/^/    /'

# E2E test files
echo "  E2E test files:"
find "$PROJECT_ROOT/tests" -path "*/e2e/*" -name "*.py" ! -name "__init__.py" 2>/dev/null | \
  head -15 | sed 's/^/    /'

# --- 7. Celery Worker ---
echo ""
echo "=== CELERY WORKER ==="

# Celery config
celery_found=false
if grep -rq "celery\|Celery" --include="*.py" "$PROJECT_ROOT/app/" 2>/dev/null; then
  echo "  Celery config: TIM THAY trong code"
  grep -rln "celery\|Celery" --include="*.py" "$PROJECT_ROOT/app/" 2>/dev/null | \
    head -5 | sed 's/^/    /'
  celery_found=true
else
  echo "  Celery config: CHUA CO"
fi

# Celery worker running
if command -v celery &>/dev/null; then
  echo -n "  Celery worker: "
  celery -A app.worker inspect ping 2>/dev/null && echo "DANG CHAY" || echo "KHONG CHAY"
fi

# --- 8. Database Migrations ---
echo ""
echo "=== DATABASE MIGRATIONS ==="

if [ -f "$PROJECT_ROOT/alembic.ini" ]; then
  echo "  alembic.ini: TIM THAY"
  if command -v alembic &>/dev/null; then
    echo -n "  Current revision: "
    cd "$PROJECT_ROOT" && alembic current 2>/dev/null | head -1 || echo "Khong kiem tra duoc"
  fi
else
  echo "  alembic.ini: KHONG TIM THAY"
fi

# --- 9. Summary ---
echo ""
echo "=== TOM TAT ==="
echo ""
echo "  Project type:      API-only (FastAPI)"
echo "  Test framework:    pytest + pytest-asyncio + httpx"
echo "  Docker services:   PostgreSQL, Redis, MinIO"
echo "  Future services:   Milvus, Elasticsearch, Celery"
echo ""

# Check readiness
ready=true
if ! curl -sf http://localhost:8000/health >/dev/null 2>&1; then
  echo "  [!] FastAPI server CHUA CHAY"
  echo "      -> uvicorn app.main:app --host 0.0.0.0 --port 8000"
  ready=false
fi

if ! timeout 2 bash -c 'echo > /dev/tcp/localhost/5432' 2>/dev/null; then
  echo "  [!] PostgreSQL CHUA CHAY"
  echo "      -> docker compose up -d postgres"
  ready=false
fi

if ! timeout 2 bash -c 'echo > /dev/tcp/localhost/6379' 2>/dev/null; then
  echo "  [!] Redis CHUA CHAY"
  echo "      -> docker compose up -d redis"
  ready=false
fi

if $ready; then
  echo "  [OK] San sang chay E2E tests!"
  echo ""
  echo "  Chay tests:"
  echo "    pytest tests/e2e/ -v --tb=short"
fi

echo ""
echo "=== PHAT HIEN HOAN TAT ==="
