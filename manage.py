#!/usr/bin/env python
"""Pintu masuk perintah Django (runserver, migrate, test, dll.)."""
import os
import sys


def main():
    # Memberi tahu Django file pengaturan mana yang dipakai.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django belum terpasang. Aktifkan virtual environment lalu jalankan: "
            "pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
