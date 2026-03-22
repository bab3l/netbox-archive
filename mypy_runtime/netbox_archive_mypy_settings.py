SECRET_KEY = "mypy-runtime"  # pragma: allowlist secret
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
ROOT_URLCONF = "netbox_archive.urls"
ALLOWED_HOSTS = ["*"]
MIDDLEWARE: list[str] = []
EVENTS_PIPELINE: list[str] = []
PLUGINS_CONFIG: dict[str, dict[str, object]] = {}

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "core",
    "extras",
    "netbox_archive",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
