import logging

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)

# File types được phép upload
ALLOWED_FILE_TYPES: set[str] = {
    "pdf", "docx", "doc", "xlsx", "xls", "csv",
    "html", "htm", "md", "txt",
    "py", "js", "ts", "java", "go", "cpp", "c", "rb", "rs",
    "php", "sql", "sh", "yaml", "yml", "json", "xml",
}


class Settings(BaseSettings):
    # App
    APP_NAME: str = "RAG Service QuickWin"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # MinIO
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "rag-service-bucket"
    MINIO_SECURE: bool = False

    # JWT
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OAuth2
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""

    # Milvus
    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19530
    MILVUS_COLLECTION_PREFIX: str = "rag_service_"

    # Elasticsearch
    ELASTICSEARCH_URL: str = "http://localhost:9200"
    ELASTICSEARCH_INDEX_PREFIX: str = "rag_service_"

    # AIEP (Embedding)
    AIEP_BASE_URL: str = "http://localhost:8080"
    AIEP_API_KEY: str = ""

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    # Quota
    MAX_KB_PER_USER: int = 50
    MAX_STORAGE_GB: int = 100
    MAX_DOCS_PER_KB: int = 10000
    MAX_DOC_SIZE_MB: int = 200
    QUERY_RATE_PER_MINUTE: int = 60
    UPLOAD_RATE_PER_MINUTE: int = 30
    LOGIN_RATE_PER_MINUTE: int = 10

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # "json" hoặc "text"
    LOG_DIR: str = "logs"  # Thư mục chứa log files
    LOG_MAX_SIZE_MB: int = 50  # Kích thước tối đa mỗi file log (MB)
    LOG_BACKUP_COUNT: int = 10  # Số file backup giữ lại khi rotate

    # CORS
    CORS_ORIGINS: str = ""  # Comma-separated origins, empty = allow all (dev only)

    model_config = {"env_file": ".env", "extra": "ignore"}

    def validate_jwt_secret(self) -> None:
        """Kiểm tra JWT secret không phải giá trị mặc định khi không ở chế độ DEBUG."""
        _insecure_defaults = {"change-me-in-production", "dev-secret-key-change-in-production-min32"}
        if not self.DEBUG and self.JWT_SECRET_KEY in _insecure_defaults:
            logger.warning(
                "JWT_SECRET_KEY đang dùng giá trị mặc định! "
                "Hãy set JWT_SECRET_KEY trong environment variables trước khi deploy production."
            )

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.CORS_ORIGINS:
            return ["*"]
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
