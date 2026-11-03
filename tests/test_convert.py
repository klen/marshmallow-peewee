from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal

import marshmallow as ma
import peewee as pw
import pytest

from marshmallow_peewee import ModelSchema
from marshmallow_peewee.convert import DefaultConverter
from marshmallow_peewee.fields import ForeignKey
from marshmallow_peewee.schema import SchemaOpts

from .models import Role, User


class Extra(pw.Model):
    char = pw.CharField(10, null=True)
    text = pw.TextField(null=True)
    integer = pw.IntegerField(null=True)
    big_integer = pw.BigIntegerField(null=True)
    small_integer = pw.SmallIntegerField(null=True)
    float_number = pw.FloatField(null=True)
    double_number = pw.DoubleField(null=True)
    price = pw.DecimalField(max_digits=5, decimal_places=2, null=True)
    day = pw.DateField(null=True)
    at = pw.TimeField(null=True)
    created = pw.DateTimeField(null=True)
    stamp = pw.TimestampField(null=True)
    ip = pw.IPField(null=True)
    flag = pw.BooleanField(null=True)
    uid = pw.UUIDField(null=True)
    binary_uid = pw.BinaryUUIDField(null=True)
    fixed = pw.FixedCharField(5, null=True)


class WithChoices(pw.Model):
    status = pw.CharField(
        10, choices=(("a", "Active"), ("b", "Blocked")), null=True, help_text="Status"
    )


class WithChoicesAsDict(pw.Model):
    status = pw.CharField(10, choices={"a": "Active", "b": "Blocked"}, null=True)


class UnknownField(pw.Field):
    pass


class WithUnknownField(pw.Model):
    custom = UnknownField(null=True)


class IntLikeField(pw.Field):
    def db_value(self, value):
        return int(value)


class WithIntLikeField(pw.Model):
    number = IntLikeField(null=True)


@pytest.fixture
def converter():
    class CustomConverter(DefaultConverter):
        pass

    class Meta:
        model = User

    return CustomConverter(SchemaOpts(Meta))


def test_boolean(converter: DefaultConverter):
    ma_field = converter.convert(User.active)
    assert ma_field
    assert isinstance(ma_field, ma.fields.Boolean)
    assert ma_field.load_default is True
    assert ma_field.metadata
    assert ma_field.metadata["description"] == "Is user active"


def test_deferred(converter: DefaultConverter):
    class Test(pw.Model):
        user = pw.DeferredForeignKey("Child")

    ma_field = converter.convert(Test.user)
    assert isinstance(ma_field, ForeignKey)


@pytest.mark.parametrize(
    ("field_name", "field_class"),
    [
        ("id", ma.fields.String),
        ("char", ma.fields.String),
        ("text", ma.fields.String),
        ("integer", ma.fields.Integer),
        ("big_integer", ma.fields.Integer),
        ("small_integer", ma.fields.Integer),
        ("float_number", ma.fields.Float),
        ("double_number", ma.fields.Float),
        ("price", ma.fields.Decimal),
        ("day", ma.fields.Date),
        ("at", ma.fields.Time),
        ("created", ma.fields.DateTime),
        ("stamp", ma.fields.DateTime),
        ("ip", ma.fields.String),
        ("flag", ma.fields.Boolean),
        ("uid", ma.fields.UUID),
        ("binary_uid", ma.fields.UUID),
        ("fixed", ma.fields.String),
    ],
)
def test_mapping(converter: DefaultConverter, field_name, field_class):
    assert isinstance(converter.convert(getattr(Extra, field_name)), field_class)


def test_choices_and_metadata(converter: DefaultConverter):
    ma_field = converter.convert(WithChoices.status)
    assert ma_field.metadata == {"name": "status", "description": "Status"}
    assert ma_field.deserialize("a") == "a"
    with pytest.raises(ma.ValidationError):
        ma_field.deserialize("z")


def test_choices_as_dict(converter: DefaultConverter):
    ma_field = converter.convert(WithChoicesAsDict.status)
    assert ma_field.deserialize("a") == "a"
    with pytest.raises(ma.ValidationError):
        ma_field.deserialize("z")


def test_decimal_dumps():
    class AmountSchema(ModelSchema[Extra]):
        class Meta:
            model = Extra
            string_keys = False

    amount = Extra(price=Decimal("1.50"))
    assert json.loads(AmountSchema().dumps(amount))["price"] == "1.50"
    assert AmountSchema().load({"price": "2.25"}).price == Decimal("2.25")


def test_integer_primary_key():
    class Manual(pw.Model):
        id = pw.IntegerField(primary_key=True)
        name = pw.CharField(10)

    class ManualSchema(ModelSchema[Manual]):
        class Meta:
            model = Manual

    id_field = ManualSchema._declared_fields["id"]
    assert isinstance(id_field, ma.fields.String)
    assert id_field.dump_only is True


def test_register_reaches_existing_subclass():
    class ParentConverter(DefaultConverter):
        pass

    class ChildConverter(ParentConverter):
        pass

    ParentConverter.register(pw.BooleanField, ma.fields.String)

    class Meta:
        model = User

    assert isinstance(ChildConverter(SchemaOpts(Meta)).convert(User.active), ma.fields.String)


def test_timestamp_value_coercion():
    class Stamped(pw.Model):
        when = pw.TimestampField(null=True, utc=True)

    class StampedSchema(ModelSchema[Stamped]):
        class Meta:
            model = Stamped

    schema = StampedSchema()
    # An unsaved model keeps the raw value peewee was given.
    assert schema.dump(Stamped(when=1700000000))["when"] == "2023-11-14T22:13:20"
    assert (
        schema.dump(Stamped(when=dt.datetime(2023, 1, 1, tzinfo=dt.UTC)))["when"]
        == "2023-01-01T00:00:00+00:00"
    )


def test_unknown_field_fallback(converter: DefaultConverter):
    assert isinstance(converter.convert(WithUnknownField.custom), ma.fields.Raw)


def test_db_value_validation(converter: DefaultConverter):
    ma_field = converter.convert(WithIntLikeField.number)
    assert ma_field.deserialize(1) == 1
    with pytest.raises(ma.ValidationError):
        ma_field.deserialize("nope")


def test_skips_falsy_field(converter: DefaultConverter):
    @converter.register(pw.BooleanField)
    def skip(*_args, **_kwargs):
        return None

    fields = converter.get_fields(User)
    assert "active" not in fields
    assert "name" in fields


def test_register(converter: DefaultConverter):
    converter.register(pw.BooleanField, ma.fields.String)
    ma_field = converter.convert(User.active)
    assert ma_field
    assert isinstance(ma_field, ma.fields.String)

    @converter.register(pw.BooleanField)
    def convert_boolean(field, opts, **params):
        return ma.fields.String(load_default="yes")

    ma_field = converter.convert(User.active)
    assert ma_field
    assert isinstance(ma_field, ma.fields.String)
    assert ma_field.load_default == "yes"


def test_register_isolation(converter: DefaultConverter):
    converter.register(pw.BooleanField, ma.fields.String)

    class Meta:
        model = User

    assert isinstance(DefaultConverter(SchemaOpts(Meta)).convert(User.active), ma.fields.Boolean)


def test_custom_converter():
    class CustomConverter(DefaultConverter):
        pass

    CustomConverter.register(pw.BooleanField, ma.fields.String)

    class UserSchema(ModelSchema[User]):
        class Meta:
            model = User
            model_converter = CustomConverter

    role = Role.create()
    user = User.create(name="Mike", role=role)
    assert UserSchema().dump(user)["active"] == "True"
