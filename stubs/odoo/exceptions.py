"""
Odoo Exceptions Stubs
Provides type hints and runtime mock classes for Odoo exceptions
to satisfy linters, IDEs (Pylance, Pyright), and local test runners.
"""

class UserError(Exception):
    """Exception raised for user-facing business logic errors."""
    def __init__(self, message: str = "") -> None:
        super().__init__(message)
        self.message = message

class ValidationError(UserError):
    """Exception raised when field constraints or model validations fail."""
    pass

class AccessError(UserError):
    """Exception raised when access rights/rules are violated."""
    pass

class MissingError(UserError):
    """Exception raised when records do not exist."""
    pass

class AccessDenied(Exception):
    """Exception raised when authentication fails."""
    pass

class RedirectWarning(Exception):
    """Exception raised to redirect the user to a specific action."""
    pass

class CacheMiss(KeyError):
    """Exception raised when an orm cache lookup fails."""
    pass

__all__ = [
    "UserError",
    "ValidationError",
    "AccessError",
    "MissingError",
    "AccessDenied",
    "RedirectWarning",
    "CacheMiss",
]
