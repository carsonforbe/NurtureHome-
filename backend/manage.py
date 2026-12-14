#!/usr/bin/env python
"""Django management entry point for Nurture Home Care."""
import os
import sys


def main() -> None:
    # Vercel sets VERCEL=1. On Vercel the production settings must load, so a missing
    # DJANGO_SETTINGS_MODULE never falls back to the development settings there.
    default_settings = "config.settings.prod" if os.environ.get("VERCEL") else "config.settings.dev"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", default_settings)
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "Django is not installed. Create the virtualenv and install requirements."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
