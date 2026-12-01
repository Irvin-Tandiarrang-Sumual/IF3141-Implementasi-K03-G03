"""
Odoo HTTP & Web Controller Stubs
"""

from typing import Any, Callable, Optional, TypeVar

from .models import _Environment

F = TypeVar('F', bound=Callable[..., Any])

class _HttpRequest:
    """Mock request object for Odoo web controllers."""
    def __init__(self) -> None:
        self.httprequest = _WerkzeugRequest()
        self.env: _Environment = _Environment()
        self.session = {}
        self.params = {}

    def make_response(self, data: str, headers: Optional[list[tuple[str, str]]] = None, status: int = 200) -> Any:
        return _Response(data, status=status, headers=headers)

    def render(self, template: str, qcontext: Optional[dict[str, Any]] = None, **kwargs: Any) -> Any:
        return f"Rendered {template}"

class _WerkzeugRequest:
    def __init__(self) -> None:
        self.data = b"{}"
        self.headers = {}
        self.remote_addr = "127.0.0.1"

class _Response:
    def __init__(self, data: Any = None, status: int = 200, headers: Any = None) -> None:
        self.data = data
        self.status_code = status
        self.headers = headers or []

request = _HttpRequest()

class Controller:
    """Base class for all Odoo web controllers."""
    pass

class Response(_Response):
    """Odoo HTTP response object."""
    pass

def route(
    route: Any = None,
    type: str = 'http',
    auth: str = 'user',
    methods: Optional[list[str]] = None,
    cors: Optional[str] = None,
    csrf: bool = True,
    **kwargs: Any,
) -> Callable[[F], F]:
    """Decorator marking controller endpoints."""
    def decorator(func: F) -> F:
        return func
    return decorator

__all__ = [
    "Controller",
    "Response",
    "request",
    "route",
]
