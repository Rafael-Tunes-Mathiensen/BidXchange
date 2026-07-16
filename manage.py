#!/usr/bin/env python
"""Utilitário de linha de comando do projeto Django."""

import os
import sys


def main() -> None:
    """Execute tarefas administrativas do Django."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django não está instalado. Ative o ambiente virtual e instale "
            "requirements/development.txt."
        ) from exc

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
