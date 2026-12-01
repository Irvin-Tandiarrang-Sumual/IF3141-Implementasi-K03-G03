from typing import Any, Callable

from . import api, exceptions, fields, http, models

def _(source: str) -> str:
    return source

class _CommandMeta:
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

Command = _CommandMeta()

__all__ = [
    "api",
    "fields",
    "models",
    "http",
    "exceptions",
    "Command",
    "_",
]
