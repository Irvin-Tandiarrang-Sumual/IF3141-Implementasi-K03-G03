from typing import Any, Callable, Iterator, Optional, Sequence, Union

_MODEL_REGISTRY: dict[str, type] = {}
_DATA_STORE: dict[str, dict[int, Any]] = {}
_NEXT_IDS: dict[str, int] = {}


class MockCursor:
    """Mock database cursor supporting basic ORM operations and transaction savepoints."""
    def execute(self, query: str, params: Any = None) -> None:
        pass

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass

    def savepoint(self) -> Any:
        class _SavepointCtx:
            def __enter__(self) -> '_SavepointCtx':
                return self
            def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
                pass
        return _SavepointCtx()


class _MockUser:
    """Mock Administrator User for self.env.user."""
    id: int = 1
    name: str = "Administrator"
    login: str = "admin"
    email: str = "admin@brocode.test"
    role: str = "general_manager"


class _Environment:
    """Mock Odoo Environment (self.env)."""
    def __init__(self, cr: Any = None, uid: Any = None, context: Any = None) -> None:
        self.cr = cr or MockCursor()
        self.uid = uid or 1
        self.context = context or {}
        self.user = _MockUser()
        self.company = None

    def __getitem__(self, model_name: str) -> Any:
        if model_name == 'ir.sequence':
            class MockSequence:
                def next_by_code(self, code: str) -> str:
                    return f"BC-SEQ-0001"
            return MockSequence()

        cls = _MODEL_REGISTRY.get(model_name)
        if cls is None:
            class DynamicModel(Model):
                _name = model_name
            cls = DynamicModel
            _MODEL_REGISTRY[model_name] = cls
        return cls(env=self, records=[])

    def __contains__(self, model_name: str) -> bool:
        return True

    def ref(self, xml_id: str, raise_if_not_found: bool = True) -> Any:
        return self['res.users']

    def sudo(self) -> '_Environment':
        return self


class ModelMeta(type):
    """Metaclass that auto-registers model definitions into _MODEL_REGISTRY."""
    def __new__(mcls, name: str, bases: tuple, attrs: dict) -> Any:
        new_cls = super().__new__(mcls, name, bases, attrs)
        model_name = attrs.get('_name')
        if model_name:
            _MODEL_REGISTRY[model_name] = new_cls
        inherit = attrs.get('_inherit')
        if inherit:
            if isinstance(inherit, str) and inherit not in _MODEL_REGISTRY:
                _MODEL_REGISTRY[inherit] = new_cls
            elif isinstance(inherit, (list, tuple)):
                for inh in inherit:
                    if inh not in _MODEL_REGISTRY:
                        _MODEL_REGISTRY[inh] = new_cls
        return new_cls


class BaseModel(metaclass=ModelMeta):
    """Root class for all Odoo Models with in-memory recordset simulation."""
    _name: str = ""
    _description: str = ""
    _inherit: Union[str, list[str]] = []
    _order: str = "id"
    _rec_name: str = "name"

    def __init__(self, env: Optional[_Environment] = None, records: Optional[list] = None, data: Optional[dict] = None) -> None:
        self.env = env or _Environment()
        self._records = records if records is not None else ([self] if data is not None else [])
        self._values = data or {}

    @property
    def id(self) -> int:
        if self._records:
            return getattr(self._records[0], '_values', {}).get('id', 0)
        return self._values.get('id', 0)

    @id.setter
    def id(self, value: int) -> None:
        self._values['id'] = value
        if self._records:
            self._records[0]._values['id'] = value

    @property
    def ids(self) -> list[int]:
        return [r.id for r in self._records if getattr(r, 'id', 0)]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._records)

    def __next__(self) -> Any:
        raise StopIteration

    def __sub__(self, other: Any) -> 'BaseModel':
        if not isinstance(other, BaseModel):
            return self
        other_ids = set(other.ids)
        diff = [r for r in self._records if getattr(r, 'id', 0) not in other_ids]
        return self.__class__(env=self.env, records=diff)

    def __or__(self, other: Any) -> 'BaseModel':
        if not isinstance(other, BaseModel):
            return self
        combined = list(dict.fromkeys(self._records + other._records))
        return self.__class__(env=self.env, records=combined)

    def __and__(self, other: Any) -> 'BaseModel':
        if not isinstance(other, BaseModel):
            return self
        other_ids = set(other.ids)
        intersected = [r for r in self._records if getattr(r, 'id', 0) in other_ids]
        return self.__class__(env=self.env, records=intersected)

    def init(self) -> None:
        pass

    @classmethod
    def _register_hook(cls) -> None:
        pass

    def __len__(self) -> int:
        return len(self._records)

    def __bool__(self) -> bool:
        return len(self._records) > 0

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, BaseModel):
            return False
        return self._name == other._name and self.ids == other.ids

    def __ne__(self, other: Any) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return hash((self._name, tuple(self.ids)))

    def __getitem__(self, index: int) -> Any:
        return self._records[index]

    def __getattr__(self, name: str) -> Any:
        if self._records and self is not self._records[0]:
            return getattr(self._records[0], name)
        if hasattr(self, '_values') and name in self._values:
            val = self._values[name]
            if isinstance(val, int) and (name.endswith('_id') or name in ('user_id', 'branch_id', 'barber_id', 'service_id', 'customer_id', 'pic_id')):
                comodel_map = {
                    'branch_id': 'brocode.branch',
                    'barber_id': 'brocode.barber',
                    'service_id': 'brocode.service',
                    'customer_id': 'brocode.customer',
                    'user_id': 'res.users',
                    'pic_id': 'res.users',
                    'inventory_item_id': 'brocode.inventory.item',
                    'meeting_id': 'brocode.meeting.agenda',
                }
                comodel_name = comodel_map.get(name)
                if comodel_name:
                    return self.env[comodel_name].browse(val)
            return val
        return None

    def ensure_one(self) -> 'BaseModel':
        if len(self._records) != 1:
            raise ValueError(f"Expected singleton recordset for {self._name}, got {len(self._records)}")
        return self._records[0]

    def exists(self) -> 'BaseModel':
        valid_recs = [r for r in self._records if getattr(r, 'id', 0) > 0]
        return self.__class__(env=self.env, records=valid_recs)

    def browse(self, ids: Any = None) -> 'BaseModel':
        if ids is None:
            return self.__class__(env=self.env, records=[])
        if isinstance(ids, int):
            ids = [ids]
        store = _DATA_STORE.get(self._name, {})
        found = [store[i] for i in ids if i in store]
        return self.__class__(env=self.env, records=found)

    def search(self, domain: list[Any], offset: int = 0, limit: Optional[int] = None, order: Optional[str] = None) -> 'BaseModel':
        store = _DATA_STORE.get(self._name, {})
        matched = []

        for rec in store.values():
            match = True
            for criterion in domain:
                if not isinstance(criterion, (tuple, list)) or len(criterion) != 3:
                    continue
                field, op, expected = criterion
                actual = getattr(rec, field, None)
                if hasattr(actual, 'id'):
                    actual = actual.id

                if op == '=' and actual != expected:
                    match = False
                    break
                elif op == '!=' and actual == expected:
                    match = False
                    break
                elif op == 'in' and actual not in expected:
                    match = False
                    break
                elif op == 'not in' and actual in expected:
                    match = False
                    break
                elif op == '<' and not (actual is not None and actual < expected):
                    match = False
                    break
                elif op == '<=' and not (actual is not None and actual <= expected):
                    match = False
                    break
                elif op == '>' and not (actual is not None and actual > expected):
                    match = False
                    break
                elif op == '>=' and not (actual is not None and actual >= expected):
                    match = False
                    break
            if match:
                matched.append(rec)

        if offset:
            matched = matched[offset:]
        if limit is not None:
            matched = matched[:limit]
        return self.__class__(env=self.env, records=matched)

    def search_count(self, domain: list[Any]) -> int:
        return len(self.search(domain))

    def _read_group(self, domain: list[Any], groupby: list[str], aggregates: list[str]) -> list[Any]:
        recs = self.search(domain)
        group_field = groupby[0] if groupby else None
        counts: dict[Any, int] = {}
        for r in recs:
            key = getattr(r, group_field, None) if group_field else None
            counts[key] = counts.get(key, 0) + 1
        return [(k, v) for k, v in counts.items()]

    def _run_constrains(self, rec: Any) -> None:
        """Runs any @api.constrains decorated methods."""
        for attr_name in dir(rec):
            method = getattr(rec, attr_name, None)
            if callable(method) and getattr(method, '_is_constrain', False):
                method()

    def create(self, vals_list: Union[dict[str, Any], list[dict[str, Any]]]) -> 'BaseModel':
        is_single = isinstance(vals_list, dict)
        if isinstance(vals_list, dict):
            vals_list = [vals_list]

        if self._name not in _DATA_STORE:
            _DATA_STORE[self._name] = {}
        if self._name not in _NEXT_IDS:
            _NEXT_IDS[self._name] = 1

        created_records = []
        for vals in vals_list:
            data: dict[str, Any] = dict(vals)
            new_id = _NEXT_IDS[self._name]
            _NEXT_IDS[self._name] += 1
            data['id'] = new_id

            if 'name' not in data or data['name'] in (None, 'New'):
                data['name'] = f"REC-{self._name}-{new_id:04d}"

            cls = _MODEL_REGISTRY.get(self._name, self.__class__)
            rec = cls(env=self.env, data=data)

            if 'line_ids' in data and self._name == 'brocode.procurement.po':
                lines = []
                for item in data['line_ids']:
                    if isinstance(item, (tuple, list)) and len(item) == 3 and item[0] == 0:
                        sub_vals = dict(item[2])
                        sub_vals['po_id'] = rec.id
                        line_rec = self.env['brocode.procurement.line'].create(sub_vals)
                        lines.append(line_rec)
                line_set = self.env['brocode.procurement.line'].browse([l.id for l in lines])
                rec.line_ids = line_set
                rec._values['line_ids'] = [l.id for l in lines]
                rec.total_budget = sum(l.quantity * l.unit_price for l in lines)

            _DATA_STORE[self._name][new_id] = rec
            created_records.append(rec)
            self._run_constrains(rec)

        res = self.__class__(env=self.env, records=created_records)
        return res

    def write(self, vals: dict[str, Any]) -> bool:
        for rec in self._records:
            rec._values.update(vals)
            for k, v in vals.items():
                setattr(rec, k, v)
            self._run_constrains(rec)
        return True

    def unlink(self) -> bool:
        store = _DATA_STORE.get(self._name, {})
        for rec in self._records:
            if rec.id in store:
                del store[rec.id]
        self._records = []
        return True

    def sudo(self, flag: bool = True) -> 'BaseModel':
        return self

    def with_context(self, *args: Any, **kwargs: Any) -> 'BaseModel':
        return self

    def mapped(self, path: str) -> Any:
        results = []
        for rec in self._records:
            val = rec
            for part in path.split('.'):
                val = getattr(val, part, None)
                if val is None:
                    break
            if val is not None:
                if isinstance(val, BaseModel):
                    for sub in val:
                        results.append(sub)
                else:
                    results.append(val)
        if results and isinstance(results[0], BaseModel):
            comodel = results[0]._name
            return self.env[comodel].browse([r.id for r in results])
        return results

    def filtered(self, func: Callable[[Any], bool]) -> 'BaseModel':
        matched = [r for r in self._records if func(r)]
        return self.__class__(env=self.env, records=matched)

    def sorted(self, key: Any = None, reverse: bool = False) -> 'BaseModel':
        sorted_recs = sorted(self._records, key=key or (lambda r: r.id), reverse=reverse)
        return self.__class__(env=self.env, records=sorted_recs)

    def message_post(self, **kwargs: Any) -> Any:
        return True

    def invalidate_recordset(self, fnames: Optional[list[str]] = None) -> None:
        pass


class Model(BaseModel):
    """Standard regular persistent database table model."""
    pass


class TransientModel(BaseModel):
    """Temporary wizard / dialog model stored with automatic vacuum."""
    _transient: bool = True


class AbstractModel(BaseModel):
    """Abstract model without dedicated database table."""
    _abstract: bool = True


__all__ = [
    "BaseModel",
    "Model",
    "TransientModel",
    "AbstractModel",
    "_MODEL_REGISTRY",
    "_DATA_STORE",
    "_Environment",
]
