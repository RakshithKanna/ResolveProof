import pytest

from helpdesk.engines.classification_engine import (
    classify_incident
)


RULES = [
    {
        "category_id": 1,
        "keyword": "access denied",
        "priority": 10
    },
    {
        "category_id": 1,
        "keyword": "permission denied",
        "priority": 10
    },
    {
        "category_id": 2,
        "keyword": "application crashed",
        "priority": 10
    },
    {
        "category_id": 3,
        "keyword": "database timeout",
        "priority": 10
    }
]


@pytest.mark.parametrize(
    "title,description,expected",
    [
        ("ACCESS DENIED", "", 1),

        ("Problem", "Permission    denied", 1),

        ("Incident", "Application crashed.", 2),

        (
            "Access denied",
            "Permission denied",
            1
        ),

        (
            "Access denied",
            "Database timeout",
            None
        ),

        ("Something is wrong", "", None),

        ("preaccess denied", "", None)
    ]
)
def test_incident_classification(
    title,
    description,
    expected
):

    assert classify_incident(
        title,
        description,
        RULES
    ) == expected


def test_higher_priority_wins():

    rules = [
        *RULES,
        {
            "category_id": 3,
            "keyword": "database timeout",
            "priority": 20
        }
    ]

    result = classify_incident(
        "Access denied and permission denied",
        "Database timeout",
        rules
    )

    assert result == 3