# Change inventory

Comparison of the executable build at [c0cb043](https://github.com/RakshithKanna/ResolveProof/tree/c0cb043) with [v1.0.0](https://github.com/RakshithKanna/ResolveProof/tree/v1.0.0). Python definitions are compared by syntax tree. JavaScript names indicate changed top-level function blocks. Imports, constants, SQL, styling and inline handlers are covered by the file comparison and [technical report](V1.1-report.md). Tests include changed fixtures.

| Path | Change | Added or changed definitions |
| --- | --- | --- |
| [.env.example](../.env.example) | Modified | File or module change |
| [.gitignore](../.gitignore) | Modified | File or module change |
| [database/migrations/v1_1/001_incident_scope.sql](../database/migrations/v1_1/001_incident_scope.sql) | Added | File or module change |
| [database/migrations/v1_1/002_employee_identity_mappings.sql](../database/migrations/v1_1/002_employee_identity_mappings.sql) | Added | File or module change |
| [database/migrations/v1_1/002_identity_mappings.md](../database/migrations/v1_1/002_identity_mappings.md) | Added | File or module change |
| [database/migrations/v1_1/002_mapping_grants.sql](../database/migrations/v1_1/002_mapping_grants.sql) | Added | File or module change |
| [database/migrations/v1_1/README.md](../database/migrations/v1_1/README.md) | Added | File or module change |
| [database/resolveproof_permissions.sql](../database/resolveproof_permissions.sql) | Modified | File or module change |
| [docs/evidence/FAILED.png](../docs/evidence/FAILED.png) | Added | File or module change |
| [docs/evidence/PASSED.png](../docs/evidence/PASSED.png) | Added | File or module change |
| [docs/evidence/browser.txt](../docs/evidence/browser.txt) | Added | File or module change |
| [docs/evidence/intake.png](../docs/evidence/intake.png) | Added | File or module change |
| [docs/evidence/isolation.txt](../docs/evidence/isolation.txt) | Added | File or module change |
| [docs/evidence/login.png](../docs/evidence/login.png) | Added | File or module change |
| [docs/evidence/mobile.png](../docs/evidence/mobile.png) | Added | File or module change |
| [docs/evidence/regression.xml](../docs/evidence/regression.xml) | Added | File or module change |
| [docs/evidence/results.md](../docs/evidence/results.md) | Added | File or module change |
| [docs/evidence/smoke.txt](../docs/evidence/smoke.txt) | Added | File or module change |
| [helpdesk/core/recovery_profiles.py](../helpdesk/core/recovery_profiles.py) | Modified | get_profile, expected_parameters, binding, bind_parameters |
| [helpdesk/core/resource_catalog.py](../helpdesk/core/resource_catalog.py) | Added | Resource, resources_for, supports_operation |
| [helpdesk/engines/coverage.py](../helpdesk/engines/coverage.py) | Added | incident_checks, validate_results |
| [helpdesk/engines/diagnostic_engine.py](../helpdesk/engines/diagnostic_engine.py) | Modified | collect_employee_snapshot, collect_diagnostics |
| [helpdesk/engines/verification_executor.py](../helpdesk/engines/verification_executor.py) | Modified | access_policy, resource_check |
| [helpdesk/main.py](../helpdesk/main.py) | Modified | File or module change |
| [helpdesk/repositories/diagnostic_repository.py](../helpdesk/repositories/diagnostic_repository.py) | Modified | authorized_ticket, load_context, save_results |
| [helpdesk/repositories/identity_repository.py](../helpdesk/repositories/identity_repository.py) | Added | transaction, list_employees, list_mappings, context, audit, create_mapping, deactivate_mapping, current_mapping, resolve_identity |
| [helpdesk/repositories/investigation_repository.py](../helpdesk/repositories/investigation_repository.py) | Modified | load_ticket, confirm_investigation |
| [helpdesk/repositories/ticket_repository.py](../helpdesk/repositories/ticket_repository.py) | Modified | InvalidScopeError, ticket_with_scope, validate_asset, create_ticket, classify_existing_ticket, list_tickets, get_ticket |
| [helpdesk/repositories/verification_repository.py](../helpdesk/repositories/verification_repository.py) | Modified | load_verification_context, run_verification |
| [helpdesk/routers/assets.py](../helpdesk/routers/assets.py) | Modified | read_resources |
| [helpdesk/routers/diagnostics.py](../helpdesk/routers/diagnostics.py) | Modified | run_diagnostics |
| [helpdesk/routers/frontend.py](../helpdesk/routers/frontend.py) | Modified | favicon |
| [helpdesk/routers/identities.py](../helpdesk/routers/identities.py) | Added | prevent_caching, MappingCreate, MappingRead, run_mapping_action, employees, history, create, resolve, deactivate |
| [helpdesk/routers/tickets.py](../helpdesk/routers/tickets.py) | Modified | report_incident |
| [helpdesk/schemas/asset.py](../helpdesk/schemas/asset.py) | Modified | AssetCreate |
| [helpdesk/schemas/incident_scope.py](../helpdesk/schemas/incident_scope.py) | Added | ReportedScope, IncidentScopeRead |
| [helpdesk/schemas/investigation.py](../helpdesk/schemas/investigation.py) | Modified | InvestigationConfirm |
| [helpdesk/schemas/ticket.py](../helpdesk/schemas/ticket.py) | Modified | TicketCreate, TicketRead |
| [helpdesk/services/identity_service.py](../helpdesk/services/identity_service.py) | Added | MappingError, validate_identity |
| [helpdesk/static/resolveproof/app.css](../helpdesk/static/resolveproof/app.css) | Modified | File or module change |
| [helpdesk/static/resolveproof/app.js](../helpdesk/static/resolveproof/app.js) | Modified | createTicketForm, operationLabel, reportedScope, showTickets, showTicket, confirmationForm, verificationReport, identityPanel, showAdmin |
| [helpdesk/static/resolveproof/index.html](../helpdesk/static/resolveproof/index.html) | Modified | File or module change |
| [helpdesk/static/resolveproof/mark.svg](../helpdesk/static/resolveproof/mark.svg) | Added | File or module change |
| [scripts/browser_review.py](../scripts/browser_review.py) | Added | fault, click, login, choose, mapping, scenario |
| [scripts/check_isolation.py](../scripts/check_isolation.py) | Added | File or module change |
| [scripts/release_smoke.py](../scripts/release_smoke.py) | Modified | main |
| [scripts/review.py](../scripts/review.py) | Added | copy_source, admin, start, backup, seed, initialize |
| [tests/integration/conftest.py](../tests/integration/conftest.py) | Added | scoped_employee |
| [tests/integration/test_asset_resources.py](../tests/integration/test_asset_resources.py) | Added | app, test_resources_require_authentication, test_resources_are_scoped_and_do_not_disclose_technical_details |
| [tests/integration/test_helpdesk_activity.py](../tests/integration/test_helpdesk_activity.py) | Modified | ticket, test_complete_activity_workflow |
| [tests/integration/test_helpdesk_corrective_actions.py](../tests/integration/test_helpdesk_corrective_actions.py) | Modified | make_case |
| [tests/integration/test_helpdesk_diagnostics.py](../tests/integration/test_helpdesk_diagnostics.py) | Modified | RollbackConnection, make_ticket, mock_http, test_access_diagnostics, test_invalid_diagnostic_parameters, test_diagnostic_authorization, test_diagnostic_errors, test_employee_identity_mismatch, test_changed_target_username_not_exposed |
| [tests/integration/test_helpdesk_frontend.py](../tests/integration/test_helpdesk_frontend.py) | Modified | test_frontend_assets |
| [tests/integration/test_helpdesk_investigation.py](../tests/integration/test_helpdesk_investigation.py) | Modified | make_case, test_confirm_investigation, test_wrong_recovery_profile |
| [tests/integration/test_helpdesk_tickets.py](../tests/integration/test_helpdesk_tickets.py) | Modified | saved_ticket, test_reject_invalid_scope, test_scoped_report_requires_employee, test_create_ticket_identity |
| [tests/integration/test_helpdesk_triage.py](../tests/integration/test_helpdesk_triage.py) | Modified | demo_ticket, TemporaryConnection, rollback_connection, test_classify_existing_open_ticket, test_scope_survives_triage, test_scope_survives_reclassification, test_resource_must_belong_to_locked_asset, removed TestConnection |
| [tests/integration/test_helpdesk_verification.py](../tests/integration/test_helpdesk_verification.py) | Modified | TemporaryConnection, db, make_case, test_stale_or_uncovered_incident_never_closes, removed TestConnection |
| [tests/integration/test_identity_mappings.py](../tests/integration/test_identity_mappings.py) | Added | user, headers, admin, db, payload, target, transport, resolve, test_actual_lab_and_mapping_history, test_admin_only, test_strict_request, test_invalid_context_never_contacts_lab, test_stale_target_fails_closed, test_no_unverified_mapping, test_application_and_target_uniqueness, test_mapping_and_audit_are_atomic, test_database_rejects_incomplete_retirement, test_admin_can_retire_even_when_lab_is_offline, test_changed_asset_during_creation, test_retired_while_revalidating, test_missing_diagnostic_configuration, test_runtime_cannot_delete_or_rewrite_identity |
| [tests/unit/test_incident_coverage.py](../tests/unit/test_incident_coverage.py) | Added | scenario, test_exact_read, test_no_approved_access_or_control |
| [tests/unit/test_resource_catalog.py](../tests/unit/test_resource_catalog.py) | Added | test_catalog_matches_registered_target, test_asset_must_match_exactly, test_unknown_resource_key_is_not_an_approved_resource, test_uncertain_reports_do_not_claim_a_supported_operation, test_invalid_or_server_controlled_input, test_only_server_response_has_revision |
