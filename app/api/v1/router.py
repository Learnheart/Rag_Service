from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.knowledge_bases import router as kb_router
from app.api.v1.documents import router as doc_router
from app.api.v1.query import router as query_router
from app.api.v1.kb_sharing import router as sharing_router
from app.api.v1.pipelines import router as pipeline_router
from app.api.v1.admin.users import router as admin_users_router
from app.api.v1.admin.config import router as admin_config_router

api_router = APIRouter()

# Health (không prefix)
api_router.include_router(health_router)

# API v1
api_router.include_router(auth_router, prefix="/api/v1")
api_router.include_router(kb_router, prefix="/api/v1")
api_router.include_router(doc_router, prefix="/api/v1")
api_router.include_router(query_router, prefix="/api/v1")
api_router.include_router(sharing_router, prefix="/api/v1")
api_router.include_router(pipeline_router, prefix="/api/v1")
api_router.include_router(admin_users_router, prefix="/api/v1")
api_router.include_router(admin_config_router, prefix="/api/v1")
