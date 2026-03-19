import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY", "CHANGE-ME-IN-PRODUCTION")

DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"

DATABASE_URI = os.environ.get(
    "DATABASE_URL",
    "postgresql://meridian_app:CHANGE_ME@localhost:5432/meridian"
)

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)

CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "https://meridian.calloway-hughes.local").split(",")
CORS_ALLOW_CREDENTIALS = True

UPLOAD_FOLDER = os.path.join(BASE_DIR, "..", "uploads")
MAX_CONTENT_LENGTH = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "docx", "xlsx", "csv", "txt", "png", "jpg"}

RATE_LIMIT_DEFAULT = "100 per minute"
RATE_LIMIT_AUTH = "10 per minute"

LDAP_SERVER = os.environ.get("LDAP_SERVER", "ldaps://ldap.calloway-hughes.local:636")
LDAP_BASE_DN = "dc=calloway-hughes,dc=local"
LDAP_BIND_DN = "cn=svc_meridian,ou=ServiceAccounts," + LDAP_BASE_DN
LDAP_BIND_PASSWORD = os.environ.get("LDAP_BIND_PW", "CHANGE_ME")

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.calloway-hughes.local")
SMTP_PORT = 587
SMTP_USE_TLS = True

SCANNER_API_URL = os.environ.get("SCANNER_URL", "https://scanner.calloway-hughes.local/api/v2")
SCANNER_API_KEY = os.environ.get("SCANNER_KEY", "CHANGE_ME")

EXPORT_TEMP_DIR = os.path.join(BASE_DIR, "..", "tmp", "exports")
CACHE_SERIALIZER = "json"

LOG_LEVEL = os.environ.get("LOG_LEVEL", "WARNING")
LOG_FILE = os.path.join(BASE_DIR, "..", "logs", "application.log")

INTERNAL_SUBNETS = ["10.200.0.0/16"]

FEATURE_FLAGS = {
    "enable_xml_import": False,
    "enable_bulk_export": True,
    "enable_remote_scan": False,
    "enable_api_v2": False,
    "enable_legacy_auth": False,
}
