"""Live HTTP release smoke test. Run only on the local ResolveProof demo lab."""
from getpass import getpass
from pathlib import Path
import subprocess
import sys
from datetime import datetime

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
HELP = 'http://127.0.0.1:8110'
LAB = 'http://127.0.0.1:8111'
STATES = {'PASSED': 'VERIFIED_RESOLVED', 'FAILED': 'VERIFICATION_FAILED',
          'INCONCLUSIVE': 'EVIDENCE_REQUIRED'}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def fault(module, mode):
    # Suppress child output so configuration details do not appear in logs.
    result = subprocess.run([sys.executable, '-m', f'company_lab.{module}', mode],
                            cwd=ROOT, capture_output=True, text=True, timeout=45)
    require(result.returncode == 0, f'Fault command failed: {module} {mode}. Run it separately to diagnose.')
    print(f'  Lab: {module} {mode}')


def restore():
    errors = []
    for module, mode in [('database_faults', 'healthy'),
                         ('application_faults', 'restore-function'),
                         ('fault_simulator', 'restore-access')]:
        try:
            fault(module, mode)
        except Exception as exc:
            errors.append(f'{module}: {type(exc).__name__}')
    require(not errors, 'Cleanup failed: ' + ', '.join(errors))


def call(client, base, method, path, token=None, body=None, expected=200):
    kwargs = {'headers': {'Authorization': f'Bearer {token}'} if token else {}}
    if body is not None:
        kwargs['json'] = body
    response = client.request(method, base + path, **kwargs)
    require(response.status_code == expected,
            f'{method} {path}: expected HTTP {expected}, received {response.status_code}')
    return response.json()


def login(client, base, username, password):
    data = call(client, base, 'POST', '/auth/login', body={'username': username, 'password': password})
    token = data['access_token']
    identity = call(client, base, 'GET', '/auth/me', token)
    require(identity['username'] == username, 'Authenticated identity mismatch')
    return token, identity['user_id']


def main():
    config = dotenv_values(ROOT / '.env')
    require(config.get('DB_PORT') == '13311' and config.get('COMPANY_PORT') == '8111',
            'Run only from the isolated V1.1 review copy')
    print('LOCAL DEMO ONLY: this creates three permanent demo tickets and changes fictional lab state.')
    if input('Type RUN to start: ').strip() != 'RUN':
        print('Cancelled; no changes made.')
        return 0
    env = dotenv_values(ROOT / '.env', interpolate=False)
    require(bool(env.get('COMPANY_TEST_PRIYA_PASSWORD')), 'Missing Company Lab test credentials from Step 8.2')
    if not config.get('REVIEW_PASSWORD'):
        print('Enter your ResolveProof passwords.')
    passwords = {name: config.get('REVIEW_PASSWORD') or getpass(f'{name}: ') for name in ('priya', 'meera', 'vikram')}
    with httpx.Client(timeout=120, follow_redirects=False, trust_env=False) as client:
        for base in (HELP, LAB):
            call(client, base, 'GET', '/health')
        tokens, identities = {}, {}
        for name, password in passwords.items():
            tokens[name], identities[name] = login(client, HELP, name, password)
        passwords.clear()
        employee = tokens['priya']
        # Check servers and credentials before modifying the lab.
        assets = call(client, HELP, 'GET', '/assets', employee)
        asset = next(a for a in assets if a['asset_name'] == 'Company Lab' and a['is_active'])
        ids = []
        completed = 0
        run_id = datetime.now().strftime('%Y%m%d-%H%M%S')

        def create(name, description, profile, required_evidence, company_id=None):
            ticket = call(client, HELP, 'POST', '/tickets', employee, {
                'title': f'Release demo {name} {run_id}', 'description': description,
                'asset_id': asset['asset_id'],
                'incident_scope': {'kind': 'RESOURCE', 'operation': 'READ',
                                   'resource_key': 'salary_records' if name == 'Access' else 'employee_records'}}, 201)
            tid = ticket['ticket_id']
            ids.append(tid)
            print(f'\n{name}: ticket #{tid}')
            require(ticket['status'] == 'ASSIGNED', 'Ticket not assigned')
            engineer = next((n for n in ('meera', 'vikram') if identities[n] == ticket['assigned_engineer_id']), None)
            require(engineer is not None, 'Expected one of the two demo engineers')
            token = tokens[engineer]
            prefix = f'/tickets/{tid}'
            call(client, HELP, 'POST', prefix + '/investigation/start', token)
            records = call(client, HELP, 'POST', prefix + '/diagnostics', token,
                           {'company_user_id': company_id} if company_id is not None else {}, 201)
            evidence = next(r for r in records if r['test_function'] == required_evidence)
            if company_id is not None:
                require(evidence['status'] == 'COLLECTED' and evidence['observed_result']['data']['role'] == 'Employee',
                        'Expected missing access evidence')
            if name == 'Database':
                require(evidence['status'] == 'ERROR', 'Expected broken database diagnostic')
            # The root cause is known from the controlled demo fault, not inferred automatically.
            root = {'Access': 'Controlled lab fault: incorrect employee role assignment.',
                    'Application': 'Controlled lab fault: employee records content unavailable.',
                    'Database': 'Controlled lab fault: invalid database connection account.'}[name]
            call(client, HELP, 'POST', prefix + '/investigation/confirm', token, {
                'root_cause': root, 'contract_version_id': ticket['provisional_contract_version_id'],
                'diagnostic_id': evidence['diagnostic_id'], 'profile_key': profile})
            return tid, token

        def attempt(tid, token, description, expected, failed_check=None):
            nonlocal completed
            prefix = f'/tickets/{tid}'
            if description is not None:
                call(client, HELP, 'POST', prefix + '/corrective-actions', token,
                     {'action_description': description}, 201)
            report = call(client, HELP, 'POST', prefix + '/verification', token, expected=201)
            a = report['attempt']
            require(a['outcome'] == expected,
                    f'Ticket #{tid} attempt {a["attempt_number"]}: expected {expected}, got {a["outcome"]}')
            require(bool(report['results']), 'Verification report contains no checks')
            if expected == 'PASSED':
                require(all(r['status'] == 'PASSED' for r in report['results'] if r['is_mandatory']), 'Mandatory check did not pass')
            if failed_check:
                require(any(r['test_function'] == failed_check and r['status'] == 'FAILED' for r in report['results']),
                        f'Expected failed check: {failed_check}')
            ticket = call(client, HELP, 'GET', prefix, employee)
            require(ticket['status'] == STATES[expected], 'Persisted ticket status mismatch')
            saved = call(client, HELP, 'GET', prefix + f'/verification/{a["attempt_id"]}', token)
            require(saved == report, 'Saved report differs from verification response')
            audit = call(client, HELP, 'GET', prefix + '/audit?limit=100', token)
            require(any(e['event_type'] == 'VERIFICATION_COMPLETED' and e['event_details'].get('attempt_id') == a['attempt_id'] for e in audit), 'Missing verification audit record')
            notices = call(client, HELP, 'GET', '/notifications?limit=100', employee)
            message = {'PASSED': 'verified and resolved', 'FAILED': 'Verification failed', 'INCONCLUSIVE': 'additional evidence'}[expected]
            require(any(n['ticket_id'] == tid and message in n['message'] for n in notices), 'Missing employee notification')
            completed += 1
            print(f'  Attempt {a["attempt_number"]}: {expected} -> {ticket["status"]}')
            return a

        try:
            restore()
            _, company_id = login(client, LAB, 'priya', env['COMPANY_TEST_PRIYA_PASSWORD'])
            fault('fault_simulator', 'missing-access')
            tid, engineer = create('Access', 'Access denied to salary records.', 'ACCESS', 'employee_access_snapshot', company_id)
            attempt(tid, engineer, 'Attempted access repair; incorrect Employee role remains.', 'FAILED', 'resource_access_allowed')
            fault('fault_simulator', 'excessive-access')
            attempt(tid, engineer, 'Restored salary access by assigning Admin role for the lab demonstration.', 'FAILED', 'forbidden_resource_denied')
            fault('fault_simulator', 'restore-access')
            attempt(tid, engineer, 'Restored approved HR role and permissions.', 'PASSED')

            fault('application_faults', 'break-function')
            tid, engineer = create('Application', 'Application crashed when opening employee records.', 'APPLICATION', 'application_health')
            attempt(tid, engineer, 'Attempted resource repair; content remains unavailable.', 'FAILED', 'resource_content_matches')
            fault('application_faults', 'restore-function')
            attempt(tid, engineer, 'Restored expected employee records content.', 'PASSED')

            fault('database_faults', 'broken')
            tid, engineer = create('Database', 'Database connection failed in Company Lab.', 'DATABASE', 'database_diagnostics')
            attempt(tid, engineer, 'Attempted database recovery; database remains unavailable.', 'INCONCLUSIVE')
            fault('database_faults', 'insecure')
            attempt(tid, engineer, 'Restored connectivity using the overprivileged demo database account.', 'FAILED', 'database_security')
            fault('database_faults', 'healthy')
            attempt(tid, engineer, 'Restored the approved database account and configuration.', 'PASSED')
            require(completed == 8, 'Not all scenarios completed')
            print(f'\nPASS: {completed}/8 verification scenarios. Tickets: {ids}')
        finally:
            print('\nRestoring healthy Company Lab configuration...')
            restore()
            print(f'Demo ticket IDs (retained for history/screenshots): {ids}')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        # Avoid printing request headers, payloads, or credentials.
        if isinstance(error, RuntimeError):
            print(f'FAIL: {error}', file=sys.stderr)
        else:
            print(f'FAIL: {type(error).__name__}. Check local server logs without sharing secrets.', file=sys.stderr)
        sys.exit(1)
