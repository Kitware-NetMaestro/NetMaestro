from __future__ import annotations

from django_extensions.utils import InternalIPS

from .base import *

# Import these afterwards, to override
from resonant_settings.development.celery import *  # isort: skip
from resonant_settings.development.debug_toolbar import *  # isort: skip
from resonant_settings.development.minio_storage import *  # isort: skip

INSTALLED_APPS += [
    "debug_toolbar",
    "django_browser_reload",
]
# Force WhiteNoise to serve static files, even when using 'manage.py runserver_plus'
staticfiles_index = INSTALLED_APPS.index("django.contrib.staticfiles")
INSTALLED_APPS.insert(staticfiles_index, "whitenoise.runserver_nostatic")

# Include Debug Toolbar middleware as early as possible in the list.
# However, it must come after any other middleware that encodes the response's content,
# such as GZipMiddleware.
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.gzip.GZipMiddleware") + 1,
    "debug_toolbar.middleware.DebugToolbarMiddleware",
)
# Should be listed after middleware that encode the response.
MIDDLEWARE += [
    "django_browser_reload.middleware.BrowserReloadMiddleware",
]

# DEBUG is not enabled for testing, to maintain parity with production.
# Also, do not directly reference DEBUG when toggling application features; it's more sustainable
# to add new settings as individual feature flags.
DEBUG = True

SECRET_KEY = "insecure-secret"

# This is typically only overridden when running from Docker.
INTERNAL_IPS = InternalIPS(env.list("DJANGO_INTERNAL_IPS", cast=str, default=["127.0.0.1"]))
CORS_ALLOWED_ORIGIN_REGEXES = env.list(
    "DJANGO_CORS_ALLOWED_ORIGIN_REGEXES",
    cast=str,
    default=[r"^http://localhost:\d+$", r"^http://127\.0\.0\.1:\d+$"],
)

STORAGES["default"] = {
    "BACKEND": "minio_storage.storage.MinioMediaStorage",
}
# SeaweedFS rejects the empty "NONE" policy; new buckets are already private.
MINIO_STORAGE_AUTO_CREATE_MEDIA_POLICY = False  # type: ignore[assignment]

MAILERS: dict[str, dict[str, Any]] = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

OAUTH2_PROVIDER["ALLOWED_REDIRECT_URI_SCHEMES"] = ["http", "https"]
# In development, always present the approval dialog
OAUTH2_PROVIDER["REQUEST_APPROVAL_PROMPT"] = "force"

SHELL_PLUS_IMPORTS = [
    "from net_maestro.core import tasks",
]

REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = ["rest_framework.permissions.AllowAny"]

# runserver_plus handles each request on a new thread, so persistent connections are never
# reused and pile up until Postgres runs out of slots. Close each one after its request.
DATABASES["default"]["CONN_MAX_AGE"] = 0

# PHOLD simulation configuration
# The PHOLD binary path must be set via environment variable.
PHOLD_BINARY_PATH = env.str("DJANGO_PHOLD_BINARY_PATH", default="")
PHOLD_OUTPUT_DIR = env.str("DJANGO_PHOLD_OUTPUT_DIR", default="/tmp/phold_output")  # noqa: S108
PHOLD_MPI_PROCESSES = env.int("DJANGO_PHOLD_MPI_PROCESSES", default=2)

# FFW simulation configuration
FFW_BINARY_PATH = env.str("DJANGO_FFW_BINARY_PATH", default="")
FFW_CONFIG_PATH = env.str("DJANGO_FFW_CONFIG_PATH", default="")
FFW_TRACE_BINARY_PATH = env.str("DJANGO_FFW_TRACE_BINARY_PATH", default="")
FFW_TRACE_CONFIG_PATH = env.str("DJANGO_FFW_TRACE_CONFIG_PATH", default="")
FFW_OUTPUT_DIR = env.str("DJANGO_FFW_OUTPUT_DIR", default="/tmp/ffw_output")  # noqa: S108
