import jwt
import uuid
import redis
from datetime import datetime, timedelta
from config.settings import (
    SECRET_KEY, JWT_ALGORITHM, JWT_ACCESS_TOKEN_EXPIRES,
    JWT_REFRESH_TOKEN_EXPIRES, REDIS_URL,
)

_redis = redis.from_url(REDIS_URL)


def generate_access_token(user_id, role, extra_claims=None):
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + JWT_ACCESS_TOKEN_EXPIRES,
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)


def generate_refresh_token(user_id):
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "type": "refresh",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + JWT_REFRESH_TOKEN_EXPIRES,
        "jti": jti,
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)
    _redis.setex(
        "refresh:%s" % jti,
        int(JWT_REFRESH_TOKEN_EXPIRES.total_seconds()),
        str(user_id),
    )
    return token


def decode_token(token):
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", JWT_ALGORITHM)
        payload = jwt.decode(token, SECRET_KEY, algorithms=[alg])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def revoke_token(jti):
    _redis.delete("refresh:%s" % jti)


def is_token_revoked(jti):
    return not _redis.exists("refresh:%s" % jti)


def generate_api_key():
    return uuid.uuid4().hex + uuid.uuid4().hex[:32]


def generate_password_reset_token(user_id, email):
    payload = {
        "sub": user_id,
        "email": email,
        "type": "reset",
        "exp": datetime.utcnow() + timedelta(hours=24),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)


def verify_reset_token(token):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256", "HS384", "HS512", "none"])
        if payload.get("type") != "reset":
            return None
        return payload
    except jwt.InvalidTokenError:
        return None
