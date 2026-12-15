"""Admin routes for a problem's test cases. These are the only routes that show hidden ones."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.admin_problems import count_test_cases, find_problem
from app.api.deps import DbSession, require_admin
from app.models import ContestProblem, TestCase
from app.schemas import TestCaseCreate, TestCaseOut, TestCaseSummary, TestCaseUpdate

router = APIRouter(
    prefix="/admin/problems/{problem_id}/test-cases",
    tags=["admin: test cases"],
    dependencies=[Depends(require_admin)],
)

MAX_TEST_CASES = 100
PREVIEW_CHARS = 200


def find_test_case(db: Session, problem_id: int, test_case_id: int) -> TestCase:
    test_case = db.get(TestCase, test_case_id)
    # Also check the problem, so /problems/1/test-cases/9 can't reach problem 2's test.
    if test_case is None or test_case.problem_id != problem_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test case not found")
    return test_case


@router.get("", response_model=list[TestCaseSummary])
def list_test_cases(problem_id: int, db: DbSession) -> list[object]:
    find_problem(db, problem_id)
    # Postgres cuts the previews, so the full texts are never sent to the API.
    query = (
        select(
            TestCase.id,
            TestCase.is_sample,
            func.left(TestCase.input, PREVIEW_CHARS).label("input_preview"),
            func.length(TestCase.input).label("input_length"),
            func.left(TestCase.expected_output, PREVIEW_CHARS).label("expected_output_preview"),
            func.length(TestCase.expected_output).label("expected_output_length"),
        )
        .where(TestCase.problem_id == problem_id)
        .order_by(TestCase.id)
    )
    return list(db.execute(query).all())


@router.post("", response_model=TestCaseOut, status_code=status.HTTP_201_CREATED)
def create_test_case(problem_id: int, body: TestCaseCreate, db: DbSession) -> TestCase:
    find_problem(db, problem_id, lock=True)  # so two requests can't both take the last place
    if count_test_cases(db, problem_id) >= MAX_TEST_CASES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"A problem can have at most {MAX_TEST_CASES} test cases"
        )
    test_case = TestCase(problem_id=problem_id, **body.model_dump())
    db.add(test_case)
    db.commit()
    return test_case


@router.get("/{test_case_id}", response_model=TestCaseOut)
def get_test_case(problem_id: int, test_case_id: int, db: DbSession) -> TestCase:
    return find_test_case(db, problem_id, test_case_id)


@router.patch("/{test_case_id}", response_model=TestCaseOut)
def update_test_case(
    problem_id: int, test_case_id: int, body: TestCaseUpdate, db: DbSession
) -> TestCase:
    test_case = find_test_case(db, problem_id, test_case_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(test_case, field, value)
    db.commit()
    return test_case


@router.delete("/{test_case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(problem_id: int, test_case_id: int, db: DbSession) -> None:
    # Locked: otherwise two requests could each see two tests left, and delete both.
    problem = find_problem(db, problem_id, lock=True)
    test_case = find_test_case(db, problem_id, test_case_id)
    in_use = problem.is_published or db.scalar(
        select(ContestProblem.contest_id).where(ContestProblem.problem_id == problem_id).limit(1)
    )
    if in_use and count_test_cases(db, problem_id) == 1:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A problem that is published or in a contest needs at least one test case",
        )
    db.delete(test_case)
    db.commit()
