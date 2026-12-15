"""Import every model here so Base.metadata is complete when Alembic inspects it."""

from app.models.problem import Difficulty, Problem
from app.models.user import User, UserRole

__all__ = ["Difficulty", "Problem", "User", "UserRole"]
