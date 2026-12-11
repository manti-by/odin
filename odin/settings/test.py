import os

from .base import *  # noqa


DEBUG = True

ALLOWED_HOSTS = ("*",)

SECRET_KEY = "test-secret-key-for-testing-only"

MEDIA_ROOT = "/tmp/"

# Fast password hashing to speed up test runs (user creation dominates setup time)
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# The suite can also run inside the platform's compose network, where Postgres and Redis answer to
# their service names rather than localhost. `DB_*` and the `redis` service are that network's
# contract; the project's own `POSTGRES_*` / `REDIS_URL` variables win whenever they are set, so
# local runs and CI, which point at localhost, keep using them.
if (platform_db_host := os.getenv("DB_HOST")) and not os.getenv("POSTGRES_HOST"):
    DATABASES["default"].update(
        HOST=platform_db_host,
        PORT=os.getenv("POSTGRES_PORT") or os.getenv("DB_PORT", DATABASES["default"]["PORT"]),
        USER=os.getenv("POSTGRES_USER") or os.getenv("DB_USER", DATABASES["default"]["USER"]),
        PASSWORD=(
            os.getenv("POSTGRES_PASS")
            or os.getenv("DB_PASSWORD")
            or os.getenv("DB_USER", DATABASES["default"]["PASSWORD"])
        ),
    )
    # Redis database 1 belongs to the platform itself, so the suite keeps to its own index
    REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/5")
    CACHES["default"]["LOCATION"] = REDIS_URL

# Keep base throttle rates (30/min) but start each throttle test with a fresh cache

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "%(levelname)s %(asctime)s %(message)s"},
    },
    "handlers": {
        "console": {
            "level": "ERROR",
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "loggers": {
        "": {"handlers": ["console"], "level": "ERROR"},
    },
}
