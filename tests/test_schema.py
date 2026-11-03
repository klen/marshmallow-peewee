from __future__ import annotations

import datetime as dt
import json

import marshmallow as ma
import peewee as pw
import pytest

from marshmallow_peewee import ModelSchema

from .models import Role, User


class Album(pw.Model):
    created = pw.DateTimeField(default=dt.datetime.now)
    title = pw.CharField(127, null=True)
    active = pw.BooleanField(default=True, help_text="Is user active")
    rating = pw.BigIntegerField(default=0)


def test_dump_load():
    class AlbumSchema(ModelSchema):
        class Meta:
            model = Album
            unknown = ma.EXCLUDE

    album = Album(title="foo", active=True, rating=42)
    schema = AlbumSchema()
    data = schema.dump(album)
    assert data == {
        "id": None,
        "created": album.created.isoformat(),
        "title": "foo",
        "active": True,
        "rating": 42,
    }

    album = schema.load(data)
    assert album.title == "foo"
    assert album.active is True
    assert album.rating == 42


def test_dump_load_with_relations():
    class UserSchema(ModelSchema[User]):
        created = ma.fields.DateTime("timestamp_ms")

        class Meta:
            model = User

    role = Role.create()
    user = User.create(name="Mike", role=role)

    result = UserSchema().load({"name": "Bob", "role": 1, "active": False})
    assert result.role
    assert not result.active

    data = UserSchema().dump(user)
    assert data["id"] == "1"
    assert data["name"] == "Mike"
    assert data["role"] == str(role.id)
    assert data["created"] > 100000

    loaded = UserSchema().load(data, unknown=ma.EXCLUDE)
    assert isinstance(loaded, User)
    assert loaded.name == "Mike"


def test_load_with_instance():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User

    role = Role.create()
    user = User.create(name="Mike", role=role)

    result = UserSchema().load({"name": "David"}, instance=user, partial=True)
    assert result.id == user.id
    assert user.name == "David"


def test_load_instance_is_not_sticky():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User

    role = Role.create()
    user = User.create(name="Mike", role=role)

    schema = UserSchema()
    schema.load({"name": "David"}, instance=user, partial=True)
    created = schema.load({"name": "Kevin"}, partial=True)

    assert created is not user
    assert user.name == "David"


def test_max_length_validation():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User

    role = Role.create()
    with pytest.raises(ma.ValidationError, match="name"):
        UserSchema().load({"name": "x" * 300, "role": role.id})


def test_foreign_key_value_validation():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User

    role = Role.create()

    assert UserSchema().load({"name": "Mike", "role": role}).role is role
    assert str(UserSchema().load({"name": "Mike", "role": str(role.id)}).role_id) == str(role.id)

    with pytest.raises(ma.ValidationError, match="role"):
        UserSchema().load({"name": "Mike", "role": "abc"})


def test_load_many():
    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User

    role = Role.create()
    User.create(name="Mike", role=role)
    User.create(name="Bob", role=role)

    schema = UserSchema(many=True)
    data = schema.dump(User.select().order_by(User.id))
    assert [item["name"] for item in data] == ["Mike", "Bob"]

    users = schema.load(data, unknown=ma.EXCLUDE)
    assert [user.name for user in users] == ["Mike", "Bob"]


@pytest.mark.parametrize("created_val", ["", "i_am_not_a_number"])
def test_invalid_field(created_val):
    class UserSchema(ModelSchema[User]):
        created = ma.fields.DateTime("timestamp")

        class Meta:
            model = User

    Role.create()
    payload = {"name": "Denis", "role": "1", "created": created_val}

    with pytest.raises(ma.ValidationError):
        UserSchema().loads(json.dumps(payload))


def test_schema_without_model():
    class PlainSchema(ModelSchema):
        name = ma.fields.String()

    assert PlainSchema().load({"name": "Mike"}) == {"name": "Mike"}
