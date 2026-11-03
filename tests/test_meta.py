from __future__ import annotations

import pytest

from marshmallow_peewee import ModelSchema
from marshmallow_peewee.convert import DefaultConverter
from marshmallow_peewee.fields import FKNested
from marshmallow_peewee.types import TVModel

from .models import Role, User


def test_string_keys():
    class BaseSchema(ModelSchema):
        class Meta:
            datetimeformat = "timestamp"

    class UserSchema(BaseSchema):
        class Meta(BaseSchema.Meta):
            model = User
            string_keys = False

    user = User(id=1)
    data = UserSchema().dump(user)
    assert data
    assert data["id"] == 1
    assert isinstance(data["created"], float)


def test_fields():
    class UserSchema(ModelSchema):
        class Meta:
            model = User
            fields = "id", "name", "active"

    schema = UserSchema()
    assert schema.fields.keys() == {"id", "name", "active"}


def test_id_keys():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User
            id_keys = True
            string_keys = False
            dump_only_pk = False

    role = Role(id=1)
    user = User(name="Mike", role=role, id=1)

    data = UserSchema().dump(user)
    assert "role_id" in data
    assert data["role_id"] == role.id  # type: ignore[]

    user2 = UserSchema().load(data)
    assert user2 == user
    assert user2.role_id == role.id  # type: ignore[]

    class BaseSchema2(ModelSchema[User]):
        class Meta:
            id_keys = True

    class UserSchema2(BaseSchema2):
        class Meta(BaseSchema2.Meta):
            model = User

    data = UserSchema2().dump(user)
    assert "role_id" in data
    assert data["role_id"] == str(role.id)  # type: ignore[]

    class UserSchema3(UserSchema2):
        pass

    data = UserSchema3().dump(user)
    assert "role_id" in data
    assert data["role_id"] == str(role.id)  # type: ignore[]


def test_id_keys_nested():
    class BaseSchema(ModelSchema[TVModel]):
        class Meta:
            id_keys = True

    class RoleSchema(BaseSchema[Role]):
        class Meta(BaseSchema.Meta):
            model = Role

    class UserSchema(BaseSchema[User]):
        role = FKNested(RoleSchema)

        class Meta(BaseSchema.Meta):
            model = User

    role = Role(id=1)
    user = User(name="Mike", role=role, id=1)

    data = UserSchema().dump(user)
    assert data["role_id"] == str(role.id)  # type: ignore[]
    assert data["role"]["id"] == str(role.id)  # type: ignore[]


def test_options_inheritance():
    class CustomConverter(DefaultConverter):
        pass

    class BaseSchema(ModelSchema[User]):
        class Meta:
            model = User
            model_converter = CustomConverter
            dump_only_pk = False
            id_keys = True
            string_keys = False
            datetimeformat = "timestamp"

    class UserSchema(BaseSchema):
        class Meta:
            dump_only_pk = True

    assert UserSchema.opts.model is User
    assert UserSchema.opts.model_converter is CustomConverter
    assert UserSchema.opts.dump_only_pk is True
    assert UserSchema.opts.id_keys is True
    assert UserSchema.opts.string_keys is False
    assert UserSchema.opts.datetimeformat == "timestamp"


def test_invalid_model():
    with pytest.raises(ValueError, match=r"subclass of peewee\.Model"):

        class UserSchema(ModelSchema):
            class Meta:
                model = object
