"""
Odoo API Decorators Stubs
"""

from typing import Any, Callable, TypeVar, cast

F = TypeVar('F', bound=Callable[..., Any])

def depends(*args: str) -> Callable[[F], F]:
    """Decorator to indicate computed field dependencies."""
    def decorator(func: F) -> F:
        return func
    return decorator

def constrains(*args: str) -> Callable[[F], F]:
    """Decorator to declare python field constraints."""
    def decorator(func: F) -> F:
        func._is_constrain = True
        return func
    return decorator

def onchange(*args: str) -> Callable[[F], F]:
    """Decorator for onchange methods in form views."""
    def decorator(func: F) -> F:
        return func
    return decorator

def model(func: F) -> F:
    """Decorator for model-level methods (self represents an empty recordset)."""
    return func

def model_create_multi(func: F) -> F:
    """Decorator ensuring create() receives a list of dictionaries (Odoo 12+ standard)."""
    def wrapper(self: Any, vals_list: Any, *args: Any, **kwargs: Any) -> Any:
        is_single = isinstance(vals_list, dict)
        if is_single:
            vals_list = [vals_list]
        res = func(self, vals_list, *args, **kwargs)
        if is_single and hasattr(res, '_records') and len(res._records) == 1:
            return res._records[0]
        return res
    return cast(F, wrapper)

def autovacuum(func: F) -> F:
    """Decorator for periodic cleanup methods."""
    return func

def returns(model_name: str, downgrade: Any = None) -> Callable[[F], F]:
    """Decorator defining return recordset model."""
    def decorator(func: F) -> F:
        return func
    return decorator

__all__ = [
    "depends",
    "constrains",
    "onchange",
    "model",
    "model_create_multi",
    "autovacuum",
    "returns",
]
