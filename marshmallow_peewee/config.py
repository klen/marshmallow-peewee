from __future__ import annotations

from typing import Final

DEFAULTS: Final = {
    "dump_only_pk": True,
    "string_keys": True,
    "id_keys": False,
}


def setup(**options):
    """Setup marshmallow-peewee defaults."""
    if unknown := options.keys() - DEFAULTS.keys():
        raise TypeError(f"Unknown options: {sorted(unknown)}")  # noqa: TRY003, EM102
    DEFAULTS.update(options)
