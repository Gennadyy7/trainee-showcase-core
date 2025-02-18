import os


def setup_environment():
    """Set up the DJANGO_SETTINGS_MODULE environment variable."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
