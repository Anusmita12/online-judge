"""Import every model here so Base.metadata is complete when Alembic inspects it."""

from app.models.problem import Difficulty, Problem
from app.models.submission import Language, Submission, SubmissionStatus, Verdict
from app.models.test_case import TestCase
from app.models.user import User, UserRole

__all__ = [
    "Difficulty",
    "Language",
    "Problem",
    "Submission",
    "SubmissionStatus",
    "TestCase",
    "User",
    "UserRole",
    "Verdict",
]
