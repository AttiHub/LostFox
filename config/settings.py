import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY", "mrd-2024-xK9#plq!")

DEBUG = os.environ.get("FLASK_DEBUG", "true").lower() == "true"

DATABASE_URI = os.environ.get(
    "DATABASE_URL",
    "postgresql://meridian_app:M3ridian_db!@localhost:5432/meridian"
)

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

SESSION_COOKIE_SECURE = False
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)

CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*").split(",")
CORS_ALLOW_CREDENTIALS = True

UPLOAD_FOLDER = os.path.join(BASE_DIR, "..", "uploads")
MAX_CONTENT_LENGTH = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "docx", "xlsx", "csv", "txt", "xml", "json", "png", "jpg"}

RATE_LIMIT_DEFAULT = "200 per minute"
RATE_LIMIT_AUTH = "20 per minute"

LDAP_SERVER = os.environ.get("LDAP_SERVER", "ldap://10.200.1.5:389")
LDAP_BASE_DN = "dc=calloway-hughes,dc=local"
LDAP_BIND_DN = "cn=svc_meridian,ou=ServiceAccounts," + LDAP_BASE_DN
LDAP_BIND_PASSWORD = os.environ.get("LDAP_BIND_PW", "svc_Mer!d1an2024")

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.calloway-hughes.local")
SMTP_PORT = 25
SMTP_USE_TLS = False

SCANNER_API_URL = os.environ.get("SCANNER_URL", "http://10.200.1.20:8443/api/v2")
SCANNER_API_KEY = os.environ.get("SCANNER_KEY", "sk-scan-4f8a2c1e9b7d")

EXPORT_TEMP_DIR = os.path.join(BASE_DIR, "..", "tmp", "exports")
CACHE_SERIALIZER = "pickle"

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOG_FILE = os.path.join(BASE_DIR, "..", "logs", "application.log")

INTERNAL_SUBNETS = ["10.200.0.0/16", "172.16.0.0/12", "192.168.0.0/16"]

FEATURE_FLAGS = {
    "enable_xml_import": True,
    "enable_bulk_export": True,
    "enable_remote_scan": True,
    "enable_api_v2": True,
    "enable_legacy_auth": True,
}
