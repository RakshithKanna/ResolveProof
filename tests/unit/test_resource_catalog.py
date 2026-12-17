import pytest
from pydantic import ValidationError

from helpdesk.core.resource_catalog import APPROVED_BASE_URL, resources_for
from helpdesk.schemas.asset import AssetCreate
from helpdesk.schemas.incident_scope import IncidentScopeRead, ReportedScope


READ_SCOPE = dict(kind="RESOURCE", resource_key="company_notices", operation="READ")


def test_catalog_matches_registered_target():
    asset = AssetCreate(asset_name="Lab", base_url=APPROVED_BASE_URL)
    resources = resources_for(asset.base_url)
    assert {r.resource_key for r in resources} == {
        "company_notices", "employee_records", "salary_records", "system_settings"
    }
    for resource in resources:
        assert resource.operations == ("READ",)
        scope = ReportedScope(
            kind="RESOURCE", resource_key=resource.resource_key, operation="READ"
        )
        scope.validate_for_asset(asset.base_url)


def test_asset_must_match_exactly():
    url = APPROVED_BASE_URL + "/other"
    assert resources_for(url) == ()
    with pytest.raises(ValueError):
        ReportedScope(**READ_SCOPE).validate_for_asset(url)


def test_unknown_resource_key_is_not_an_approved_resource():
    scope = ReportedScope(kind="RESOURCE", resource_key="other", operation="READ")
    with pytest.raises(ValueError):
        scope.validate_for_asset(APPROVED_BASE_URL)


@pytest.mark.parametrize("kind", ["UNKNOWN", "UNSUPPORTED"])
def test_uncertain_reports_do_not_claim_a_supported_operation(kind):
    scope = ReportedScope(kind=kind)
    scope.validate_for_asset(APPROVED_BASE_URL)
    assert scope.resource_key is None and scope.operation is None


@pytest.mark.parametrize("override", [
    {"kind": "UNKNOWN"}, {"kind": "UNSUPPORTED"}, {"kind": "COVERED"},
    {"resource_key": None}, {"resource_key": "../salary_records"},
    {"resource_key": "https://example.invalid"}, {"operation": None},
    {"operation": "EXPORT"}, {"operation": "read"}, {"revision": 2},
    {"company_user_id": 42}, {"expected_role": "HR"}, {"reported_by": 1},
    {"ticket_parameters": {}}, {"contract_version_id": 1},
])
def test_invalid_or_server_controlled_input(override):
    with pytest.raises(ValidationError):
        ReportedScope.model_validate({**READ_SCOPE, **override})


def test_only_server_response_has_revision():
    assert IncidentScopeRead(**READ_SCOPE, revision=1).revision == 1
    with pytest.raises(ValidationError):
        IncidentScopeRead(**READ_SCOPE, revision=0)
