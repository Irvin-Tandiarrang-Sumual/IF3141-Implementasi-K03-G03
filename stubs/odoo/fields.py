import datetime as _dt
from typing import Any, Callable, Optional, Sequence, Union


class Field:
    """Base class for all Odoo ORM fields with descriptor protocol."""
    def __init__(
        self,
        string: Optional[str] = None,
        required: bool = False,
        readonly: bool = False,
        default: Any = None,
        compute: Optional[Union[str, Callable]] = None,
        store: bool = True,
        tracking: Union[bool, int] = False,
        help: Optional[str] = None,
        index: bool = False,
        copy: bool = True,
        **kwargs: Any,
    ) -> None:
        self.string = string
        self.required = required
        self.readonly = readonly
        self.default = default
        self.compute = compute
        self.store = store
        self.tracking = tracking
        self.help = help
        self.index = index
        self.copy = copy
        self.extra = kwargs
        self.name = ""

    def __set_name__(self, owner: Any, name: str) -> None:
        self.name = name

    def __get__(self, instance: Any, owner: Any) -> Any:
        if instance is None:
            return self
        if hasattr(instance, '_records') and instance._records and instance is not instance._records[0]:
            instance = instance._records[0]
        if hasattr(instance, '_values') and self.name in instance._values:
            val = instance._values[self.name]
            if isinstance(self, Many2one):
                if isinstance(val, int) and val > 0:
                    return instance.env[self.comodel_name].browse(val)
                if hasattr(val, 'id'):
                    return val
                return instance.env[self.comodel_name].browse([])
            if isinstance(self, One2many) and isinstance(val, list):
                return instance.env[self.comodel_name].browse([v.id if hasattr(v, 'id') else v for v in val])
            return val
        if callable(self.default):
            try:
                return self.default(instance)
            except TypeError:
                try:
                    return self.default()
                except TypeError:
                    return self._type_default(instance)
        if self.default is not None:
            return self.default
        return self._type_default(instance)

    def __set__(self, instance: Any, value: Any) -> None:
        if instance is None:
            return
        if hasattr(instance, '_records') and instance._records and instance is not instance._records[0]:
            instance = instance._records[0]
        if hasattr(instance, '_values'):
            if hasattr(value, 'id'):
                instance._values[self.name] = value.id
            else:
                instance._values[self.name] = value

    def _type_default(self, instance: Any = None) -> Any:
        if isinstance(self, Integer):
            return 0
        if isinstance(self, Float):
            return 0.0
        if isinstance(self, Boolean):
            return False
        if isinstance(self, (Char, Text, Html)):
            return False
        if isinstance(self, Many2one):
            if instance and hasattr(instance, 'env'):
                return instance.env[self.comodel_name].browse([])
            return None
        if isinstance(self, (One2many, Many2many)):
            if instance and hasattr(instance, 'env'):
                return instance.env[self.comodel_name].browse([])
            return []
        return False


class Char(Field):
    """Single-line string field."""
    def __init__(self, string: Optional[str] = None, size: Optional[int] = None, **kwargs: Any) -> None:
        super().__init__(string=string, **kwargs)
        self.size = size


class Text(Field):
    """Multi-line text field."""
    pass


class Html(Field):
    """HTML formatted text field."""
    pass


class Integer(Field):
    """Integer numeric field."""
    pass


class Float(Field):
    """Floating-point numeric field."""
    def __init__(self, string: Optional[str] = None, digits: Optional[tuple[int, int]] = None, **kwargs: Any) -> None:
        super().__init__(string=string, **kwargs)
        self.digits = digits


class Monetary(Field):
    """Monetary numeric field linked to currency."""
    def __init__(self, string: Optional[str] = None, currency_field: str = 'currency_id', **kwargs: Any) -> None:
        super().__init__(string=string, **kwargs)
        self.currency_field = currency_field


class Boolean(Field):
    pass


class Date(Field):
    """Date field (YYYY-MM-DD)."""
    @staticmethod
    def today() -> _dt.date:
        return _dt.date.today()

    @staticmethod
    def context_today(record: Any = None) -> _dt.date:
        return _dt.date.today()

    @staticmethod
    def to_date(val: Any) -> Optional[_dt.date]:
        if not val:
            return None
        if isinstance(val, _dt.date):
            return val
        return _dt.date.fromisoformat(str(val)[:10])

    @staticmethod
    def to_string(val: Any) -> Optional[str]:
        return str(val) if val else None


class Datetime(Field):
    """Datetime timestamp field (YYYY-MM-DD HH:MM:SS)."""
    @staticmethod
    def now() -> _dt.datetime:
        return _dt.datetime.now()

    @staticmethod
    def to_datetime(val: Any) -> Optional[_dt.datetime]:
        if not val:
            return None
        if isinstance(val, _dt.datetime):
            return val
        return _dt.datetime.fromisoformat(str(val))

    @staticmethod
    def to_string(val: Any) -> Optional[str]:
        return str(val) if val else None


class Selection(Field):
    """Enum selection field."""
    def __init__(
        self,
        selection: Optional[Union[Sequence[tuple[str, str]], Callable[..., Sequence[tuple[str, str]]]]] = None,
        string: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(string=string, **kwargs)
        self.selection = selection


class Many2one(Field):
    """Many-to-one relational field."""
    def __init__(
        self,
        comodel_name: str,
        string: Optional[str] = None,
        ondelete: str = 'set null',
        domain: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(string=string, **kwargs)
        self.comodel_name = comodel_name
        self.ondelete = ondelete
        self.domain = domain


class One2many(Field):
    """One-to-many relational field."""
    def __init__(
        self,
        comodel_name: str,
        inverse_name: str,
        string: Optional[str] = None,
        domain: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(string=string, **kwargs)
        self.comodel_name = comodel_name
        self.inverse_name = inverse_name
        self.domain = domain


class Many2many(Field):
    """Many-to-many relational field."""
    def __init__(
        self,
        comodel_name: str,
        relation: Optional[str] = None,
        column1: Optional[str] = None,
        column2: Optional[str] = None,
        string: Optional[str] = None,
        domain: Any = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(string=string, **kwargs)
        self.comodel_name = comodel_name
        self.relation = relation
        self.column1 = column1
        self.column2 = column2
        self.domain = domain


class Binary(Field):
    """Binary data (attachments / files)."""
    def __init__(self, string: Optional[str] = None, attachment: bool = True, **kwargs: Any) -> None:
        super().__init__(string=string, **kwargs)
        self.attachment = attachment


class Command:
    """Odoo ORM relational manipulation commands (Odoo 15+)."""
    @staticmethod
    def create(values: dict[str, Any]) -> tuple:
        return (0, 0, values)

    @staticmethod
    def update(id: int, values: dict[str, Any]) -> tuple:
        return (1, id, values)

    @staticmethod
    def delete(id: int) -> tuple:
        return (2, id, 0)

    @staticmethod
    def unlink(id: int) -> tuple:
        return (3, id, 0)

    @staticmethod
    def link(id: int) -> tuple:
        return (4, id, 0)

    @staticmethod
    def clear() -> tuple:
        return (5, 0, 0)

    @staticmethod
    def set(ids: list[int]) -> tuple:
        return (6, 0, ids)


__all__ = [
    "Field",
    "Char",
    "Text",
    "Html",
    "Integer",
    "Float",
    "Monetary",
    "Boolean",
    "Date",
    "Datetime",
    "Selection",
    "Many2one",
    "One2many",
    "Many2many",
    "Binary",
    "Command",
]
