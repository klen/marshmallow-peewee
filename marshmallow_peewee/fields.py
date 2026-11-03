from __future__ import annotations

from typing import TYPE_CHECKING, Any

import peewee as pw
from marshmallow import Schema, ValidationError, fields

if TYPE_CHECKING:
    from .schema import SchemaOpts


class Related(fields.Nested):
    def __init__(
        self,
        nested: type[Schema] | None = None,
        **kwargs,
    ):
        self.field = None
        self.explicit = nested is not None
        self.meta: dict[str, Any] = {}
        super(Related, self).__init__(nested, **kwargs)  # type: ignore[arg-type]

    def init_model(self, model: pw.Model, name: str, opts: SchemaOpts):
        from .schema import ModelSchema

        field = model._meta.fields.get(name)  # type: ignore[]
        if not field:
            field = getattr(model, name).field
            self.many = True
            rel_model = field.model
        else:
            rel_model = field.rel_model

        self.field = field
        self.attribute = self.attribute or name
        if self.explicit:
            return

        # Nested schemas follow the parent's key options instead of the global defaults.
        self.meta.setdefault("string_keys", opts.string_keys)
        self.meta.setdefault("id_keys", opts.id_keys)
        self.meta["model"] = rel_model
        meta = type("Meta", (), self.meta)
        self.nested = type("Schema", (ModelSchema,), {"Meta": meta})

    def _deserialize(self, value, attr, data, partial=None, **_):
        if self.field is None:
            raise RuntimeError("Init model first.")  # noqa: TRY003, EM101

        if not isinstance(value, dict):
            validate_key(value, self.field)
            if isinstance(value, self.field.rel_model):
                return value
            return self.field.rel_field.python_value(value)

        return super(Related, self)._deserialize(value, attr, data, partial=partial)


class ForeignKey(fields.Raw):
    string_keys = False

    def _bind_to_schema(self, field_name, parent):
        self.string_keys = parent.opts.string_keys
        super()._bind_to_schema(field_name, parent)

    def get_value(self, obj: pw.Model, attr, **_) -> Any:  # type: ignore[override]
        """Return the value for a given key from an object."""
        value = obj.__data__.get(self.metadata["name"])
        if value is not None and self.string_keys:
            return str(value)
        return value


def validate_key(value, field: pw.ForeignKeyField) -> None:
    """Reject values the related primary key cannot hold."""
    if isinstance(value, field.rel_model):
        return

    rel_field = field.rel_field
    try:
        if isinstance(rel_field, pw.IntegerField):
            int(value)
        else:
            rel_field.db_value(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(str(exc)) from exc


class FKNested(fields.Nested):
    """Get an related instance from cache."""

    def __init__(self, nested: type[Schema | pw.Model], **kwargs):
        if issubclass(nested, pw.Model):
            nested = self.get_schema(nested, **kwargs)

        super(FKNested, self).__init__(nested, **kwargs)

    @staticmethod
    def get_schema(model_cls: type[pw.Model], **kwargs) -> type[Schema]:
        from .schema import ModelSchema

        class Schema(ModelSchema):
            class Meta:
                model = model_cls
                fields = kwargs.get("only", ())
                exclude = kwargs.get("exclude", ())

        return Schema

    def get_value(self, obj: pw.Model, attr: str, accessor=None, default=None):
        data_key = self.attribute or attr
        fk = obj.__data__.get(data_key)
        if fk is None:
            return None

        return obj.__rel__[data_key]


# ruff: noqa: PLC0415
