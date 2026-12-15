from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class VerificationAttemptRead(BaseModel):

    attempt_id: int
    ticket_id: int
    contract_version_id: int
    action_id: int
    initiated_by: int
    attempt_number: int

    parameters_snapshot: dict

    outcome: Literal[
        "RUNNING",
        "PASSED",
        "FAILED",
        "INCONCLUSIVE"
    ]

    decision_reason: str | None

    started_at: datetime
    completed_at: datetime | None


class VerificationResultRead(BaseModel):

    result_id: int
    attempt_id: int

    test_key: str
    test_name: str
    test_function: str

    test_type: Literal[
        "FUNCTIONAL",
        "SECURITY"
    ]

    expected_result: dict
    actual_result: dict | None

    is_mandatory: bool

    status: Literal[
        "PASSED",
        "FAILED",
        "INCONCLUSIVE"
    ]

    error_message: str | None

    executed_at: datetime


class VerificationDetail(BaseModel):

    attempt: VerificationAttemptRead
    results: list[VerificationResultRead]