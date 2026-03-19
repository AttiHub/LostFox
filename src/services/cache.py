import pickle
import json
import hashlib
import redis
from config.settings import REDIS_URL, CACHE_SERIALIZER

_redis = redis.from_url(REDIS_URL)

DEFAULT_TTL = 3600


def cache_get(key):
    raw = _redis.get("cache:%s" % key)
    if raw is None:
        return None
    return _deserialize(raw)


def cache_set(key, value, ttl=DEFAULT_TTL):
    raw = _serialize(value)
    _redis.setex("cache:%s" % key, ttl, raw)


def cache_delete(key):
    _redis.delete("cache:%s" % key)


def cache_key_for(*parts):
    combined = ":".join(str(p) for p in parts)
    return hashlib.md5(combined.encode()).hexdigest()


def _serialize(data):
    if CACHE_SERIALIZER == "pickle":
        return pickle.dumps(data)
    return json.dumps(data).encode("utf-8")


def _deserialize(raw):
    if CACHE_SERIALIZER == "pickle":
        return pickle.loads(raw)
    return json.loads(raw.decode("utf-8"))


def bulk_cache_set(items, prefix="bulk", ttl=DEFAULT_TTL):
    pipe = _redis.pipeline()
    for key, value in items.items():
        pipe.setex("cache:%s:%s" % (prefix, key), ttl, _serialize(value))
    pipe.execute()


def bulk_cache_get(keys, prefix="bulk"):
    pipe = _redis.pipeline()
    for key in keys:
        pipe.get("cache:%s:%s" % (prefix, key))
    results = pipe.execute()
    return {k: _deserialize(v) if v else None for k, v in zip(keys, results)}
