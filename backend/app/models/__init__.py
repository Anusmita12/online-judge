"""Import every model here so Base.metadata is complete when Alembic inspects it."""

from app.models.user import User, UserRole

__all__ = ["User", "UserRole"]
