from __future__ import annotations

from collections import OrderedDict
from functools import partial
from typing import TYPE_CHECKING, cast, overload

import peewee as pw
from marshmallow import ValidationError, fields
from marshmallow import validate as ma_validate

from .fields import ForeignKey, validate_key

if TYPE_CHECKING:
    from collections.abc import Callable

    from .schema import SchemaOpts
    from .types import TFieldMappingList


class DefaultConverter:
    """Convert Peewee model to Marshmallow schema."""

    TYPE_MAPPING: TFieldMappingList = []  # noqa: RUF012

    def __init__(self, opts: SchemaOpts):
        self.opts = opts

    def get_fields(self, model: pw.Model) -> OrderedDict[str, fields.Field]:
        result = OrderedDict()
        meta = cast("pw.Metadata", model._meta)  # type: ignore[]
        id_keys = self.opts.id_keys
        for field in meta.sorted_fields:
            data_key = field.name
            if id_keys and isinstance(field, (pw.ForeignKeyField, pw.DeferredForeignKey)):
                data_key = field.column_name

            ma_field = self.convert(field, data_key)
            if not ma_field:
                continue

            result[data_key] = ma_field

        return result

    @overload
    @classmethod
    def register(cls, field: type[pw.Field]) -> Callable[[Callable], Callable]: ...

    @overload
    @classmethod
    def register(cls, field: type[pw.Field], ma_field: type[fields.Field]) -> None: ...

    @classmethod
    def register(
        cls,
        field: type[pw.Field],
        ma_field: type[fields.Field] | None = None,
    ) -> Callable[[Callable], Callable] | None:
        if "TYPE_MAPPING" not in cls.__dict__:
            cls.TYPE_MAPPING = list(cls.TYPE_MAPPING)

        if ma_field is None:

            def wrapper(fn):
                cls.TYPE_MAPPING.insert(0, (field, fn))
                return fn

            return wrapper

        builder = generate_builder(ma_field)
        cls.register(field)(builder)

        return None

    def convert(self, field: pw.Field, data_key: str | None = None) -> fields.Field:
        validate: list[Callable] = (
            [partial(validate_key, field=field)]
            if isinstance(field, pw.ForeignKeyField)
            else [convert_value_validate(field.db_value)]
        )
        params = {
            "data_key": data_key or field.name,
            "allow_none": field.null,
            "required": not field.null and field.default is None,
            "validate": validate,
        }

        if field.null:
            params["load_default"] = None

        if field.default is not None:
            params["load_default"] = field.default

        if field.choices is not None:
            params["validate"].append(ma_validate.OneOf(dict(field.choices)))

        params["metadata"] = {"name": field.name}
        if field.help_text:
            params["metadata"]["description"] = field.help_text

        # Integer keys keep the pk options whatever the field class is.
        if field.primary_key and isinstance(field, pw.IntegerField):
            params["required"] = False
            ftype = fields.String if self.opts.string_keys else fields.Integer
            return ftype(dump_only=self.opts.dump_only_pk, **params)

        # use first "known" field class from field class mro
        # so that extended field classes get converted correctly
        for cls in field.__class__.__mro__:
            for pw_field, builder in self.TYPE_MAPPING:
                if cls is pw_field:
                    return builder(field, self.opts, **params)

        return DEFAULT_BUILDER(field, self.opts, **params)


def generate_builder(ma_field_cls: type[fields.Field]) -> Callable:
    """Generate builder function for given marshmallow field."""

    def builder(_: pw.Field, __: SchemaOpts, **params) -> fields.Field:
        return ma_field_cls(**params)

    return builder


DEFAULT_BUILDER = generate_builder(fields.Raw)


DefaultConverter.register(pw.IntegerField, ma_field=fields.Integer)
DefaultConverter.register(pw.DateTimeField, ma_field=fields.DateTime)
DefaultConverter.register(pw.DateField, ma_field=fields.Date)
DefaultConverter.register(pw.TextField, ma_field=fields.String)
DefaultConverter.register(pw.ForeignKeyField, ma_field=ForeignKey)
DefaultConverter.register(pw.DeferredForeignKey, ma_field=ForeignKey)
DefaultConverter.register(pw.FloatField, ma_field=fields.Float)
DefaultConverter.register(pw.TimeField, ma_field=fields.Time)
DefaultConverter.register(pw.BigIntegerField, ma_field=fields.Integer)
DefaultConverter.register(pw.SmallIntegerField, ma_field=fields.Integer)
DefaultConverter.register(pw.DoubleField, ma_field=fields.Float)
DefaultConverter.register(pw.FixedCharField, ma_field=fields.String)
DefaultConverter.register(pw.UUIDField, ma_field=fields.UUID)
DefaultConverter.register(pw.BinaryUUIDField, ma_field=fields.UUID)
DefaultConverter.register(pw.IPField, ma_field=fields.String)


@DefaultConverter.register(pw.TimestampField)  # type: ignore[]
def convert_timestampfield(field: pw.TimestampField, _: SchemaOpts, **params) -> fields.Field:
    class Timestamp(fields.DateTime):
        def get_value(self, obj, attr, accessor=None, default=None):
            value = super().get_value(obj, attr, accessor, default)
            # Unsaved models keep the value peewee was given, e.g. a raw int.
            return field.python_value(value) if isinstance(value, int | float) else value

    return Timestamp(**params)


@DefaultConverter.register(pw.CharField)  # type: ignore[]
def convert_charfield(
    field: pw.CharField, _: SchemaOpts, *, validate: list | None = None, **params
) -> fields.Field:
    if validate is None:
        validate = []

    validate += [ma_validate.Length(max=field.max_length)]
    return fields.String(validate=validate, **params)


@DefaultConverter.register(pw.DecimalField)  # type: ignore[]
def convert_decimalfield(_: pw.Field, __: SchemaOpts, **params) -> fields.Field:
    # Dumps as a string so `Schema.dumps()` works; load still takes str, int or float.
    return fields.Decimal(as_string=True, **params)


@DefaultConverter.register(pw.BooleanField)  # type: ignore[]
def convert_booleanfield(
    _: pw.BooleanField,
    __: SchemaOpts,
    **params,
) -> fields.Field:
    return fields.Boolean(**params)


def convert_value_validate(converter: Callable) -> Callable:
    def validator(value):
        try:
            converter(value)
        except Exception as exc:
            raise ValidationError(str(exc)) from exc

    return validator
