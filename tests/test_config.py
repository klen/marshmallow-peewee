from __future__ import annotations

import marshmallow as ma
import pytest

from marshmallow_peewee import ModelSchema, setup
from marshmallow_peewee.config import DEFAULTS

from .models import User


@pytest.fixture(autouse=True)
def _defaults():
    original = dict(DEFAULTS)
    yield
    DEFAULTS.clear()
    DEFAULTS.update(original)


def test_defaults():
    class UserSchema(ModelSchema):
        class Meta:
            model = User

    fields = UserSchema._declared_fields
    assert isinstance(fields["id"], ma.fields.String)
    assert fields["id"].dump_only is True
    assert "role" in fields
    assert "role_id" not in fields


def test_setup_unknown_option():
    with pytest.raises(TypeError, match="string_key"):
        setup(string_key=False)


def test_setup():
    setup(dump_only_pk=False, string_keys=False, id_keys=True)

    class UserSchema(ModelSchema):
        class Meta:
            model = User

    fields = UserSchema._declared_fields
    assert fields["id"].dump_only is False
    assert fields["role_id"].data_key == "role_id"
