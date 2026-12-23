# Regression evidence

23 December 2026. Pytest passed 443 cases in 38.24 seconds. Zero failures, errors or skips. [JUnit results by case](regression.xml) omit the local hostname. The only warning was the Starlette TestClient deprecation for httpx.

| Module | Passed |
| --- | ---: |
| tests.integration.test_asset_resources | 4 |
| tests.integration.test_company_application_faults | 1 |
| tests.integration.test_company_auth | 8 |
| tests.integration.test_company_authorization | 7 |
| tests.integration.test_company_database_faults | 2 |
| tests.integration.test_company_diagnostics | 11 |
| tests.integration.test_company_faults | 1 |
| tests.integration.test_company_resources | 15 |
| tests.integration.test_database_connections | 4 |
| tests.integration.test_database_security | 8 |
| tests.integration.test_helpdesk_activity | 11 |
| tests.integration.test_helpdesk_assets | 18 |
| tests.integration.test_helpdesk_auth | 22 |
| tests.integration.test_helpdesk_contracts | 20 |
| tests.integration.test_helpdesk_corrective_actions | 20 |
| tests.integration.test_helpdesk_diagnostics | 18 |
| tests.integration.test_helpdesk_engineers | 24 |
| tests.integration.test_helpdesk_frontend | 9 |
| tests.integration.test_helpdesk_investigation | 16 |
| tests.integration.test_helpdesk_tickets | 33 |
| tests.integration.test_helpdesk_triage | 20 |
| tests.integration.test_helpdesk_users | 2 |
| tests.integration.test_helpdesk_verification | 25 |
| tests.integration.test_identity_mappings | 35 |
| tests.integration.test_verification_executor | 24 |
| tests.unit.test_classification_engine | 8 |
| tests.unit.test_company_security | 6 |
| tests.unit.test_helpdesk_security | 6 |
| tests.unit.test_incident_coverage | 8 |
| tests.unit.test_resource_catalog | 21 |
| tests.unit.test_verification_engine | 36 |
