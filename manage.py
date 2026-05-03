#!/usr/bin/env python
import os
import sys

def main():
    # Si un outil (pytest, IDE) a laissé settings_test, runserver utilise SQLite :memory:
    # sans tables → OperationalError. Supprimer ce résidu sauf intention explicite.
    if (
        os.environ.get('DJANGO_SETTINGS_MODULE') == 'config.settings_test'
        and not os.environ.get('ALLOW_DJANGO_SETTINGS_TEST')
    ):
        os.environ.pop('DJANGO_SETTINGS_MODULE', None)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("Active ton venv : venv\\Scripts\\activate") from exc
    execute_from_command_line(sys.argv)

if __name__ == '__main__':
    main()
