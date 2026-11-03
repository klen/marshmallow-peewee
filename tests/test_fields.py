from __future__ import annotations

import marshmallow as ma
import peewee as pw
import pytest

from marshmallow_peewee import FKNested, ModelSchema, Related

from .models import Role, User


def test_related_dump():
    class UserSchema(ModelSchema[User]):
        role = Related()

        class Meta:
            model = User
            string_keys = False

    role = Role.create(name="admin")
    user = User.create(name="Mike", role=role)

    assert UserSchema().dump(user)["role"]


def test_related_init_model():
    class UserSchema(ModelSchema[User]):
        role = Related(unknown=ma.EXCLUDE)

        class Meta:
            model = User
            dump_only_pk = False
            exclude = ("rating",)

    role = Role.create()
    user = User.create(name="Mike", role=role)

    assert UserSchema._declared_fields["role"].attribute == "role"

    data = UserSchema().dump(user)
    assert data["role"]["name"] == "user"
    assert "rating" not in data

    loaded = UserSchema().load(data, unknown=ma.EXCLUDE)
    assert isinstance(loaded, User)
    assert loaded.id == "1"
    assert isinstance(loaded.role, Role)

    loaded = UserSchema().load({"name": "Kevin", "role": "1"}, unknown=ma.EXCLUDE)
    assert not loaded.id
    assert loaded.role


def test_related_nested_schema():
    class RoleSchema(ModelSchema[Role]):
        class Meta:
            model = Role
            fields = ("id",)

    class UserSchema(ModelSchema[User]):
        role = Related(RoleSchema)

        class Meta:
            model = User
            dump_only_pk = False

    role = Role.create()
    user = User.create(name="Mike", role=role)

    assert "name" not in UserSchema().dump(user)["role"]


def test_related_nested_schema_load():
    class RoleSchema(ModelSchema[Role]):
        class Meta:
            model = Role
            fields = ("id",)
            dump_only_pk = False

    class UserSchema(ModelSchema[User]):
        role = Related(RoleSchema)

        class Meta:
            model = User

    Role.create()
    loaded = UserSchema().load({"name": "Mike", "role": {"id": "1"}}, unknown=ma.EXCLUDE)

    assert isinstance(loaded.role, Role)
    assert loaded.role.id == "1"


def test_related_reverse():
    class RoleSchema(ModelSchema[Role]):
        user_set = Related()

        class Meta:
            model = Role

    role = Role.create()
    User.create(name="Mike", role=role)

    assert RoleSchema().dump(role)["user_set"]


def test_related_requires_model():
    with pytest.raises(RuntimeError, match="Init model first"):
        Related().deserialize(1)


def test_related_inheritance():
    class Country(pw.Model):
        code = pw.CharField(2)

    class Team(pw.Model):
        label = pw.CharField(2)

    class Player(pw.Model):
        name = pw.CharField(10)
        team = pw.ForeignKeyField(Team)

    class Employee(pw.Model):
        name = pw.CharField(10)
        team = pw.ForeignKeyField(Country)

    class BaseSchema(ModelSchema):
        team = Related(unknown=ma.EXCLUDE)

    class PlayerSchema(BaseSchema):
        class Meta:
            model = Player

    class EmployeeSchema(BaseSchema):
        class Meta:
            model = Employee

    employee = Employee(name="e", team=Country(code="cc"))
    assert EmployeeSchema().dump(employee)["team"] == {"id": None, "code": "cc"}


def test_related_inherits_key_options():
    class UserSchema(ModelSchema[User]):
        role = Related()

        class Meta:
            model = User
            string_keys = False

    role = Role.create()
    user = User(name="Mike", role=role, id=1)

    assert UserSchema().dump(user)["role"]["id"] == role.id


def test_related_key_values():
    class UserSchema(ModelSchema[User]):
        role = Related()

        class Meta:
            model = User

    role = Role.create()

    assert UserSchema().load({"name": "Mike", "role": role}, unknown=ma.EXCLUDE).role_id == role.id
    assert UserSchema().load({"name": "Mike", "role": str(role.id)}, unknown=ma.EXCLUDE).role_id

    with pytest.raises(ma.ValidationError):
        UserSchema().load({"name": "Mike", "role": "abc"}, unknown=ma.EXCLUDE)


def test_related_invalid_reverse_value():
    class RoleSchema(ModelSchema[Role]):
        user_set = Related()

        class Meta:
            model = Role

    with pytest.raises(ma.ValidationError):
        RoleSchema().load({"user_set": [1, 2]}, unknown=ma.EXCLUDE)


def test_fknested():
    class UserSchema(ModelSchema[User]):
        user_role = FKNested(Role, only=("name",), attribute="role")

        class Meta:
            model = User
            exclude = ("role",)
            string_keys = False

    role = Role.create(name="admin")
    user = User.create(name="Mike", role=role)

    data = UserSchema().dump(user)
    assert data["user_role"]
    assert "id" not in data["user_role"]


def test_fknested_missing_relation():
    class RoleSchema(ModelSchema[Role]):
        class Meta:
            model = Role

    class UserSchema(ModelSchema[User]):
        user_role = FKNested(RoleSchema, attribute="role")

        class Meta:
            model = User
            exclude = ("role",)

    assert UserSchema().dump(User(name="Mike"))["user_role"] is None
