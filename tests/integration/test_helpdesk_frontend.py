import pytest
from fastapi.testclient import TestClient

from helpdesk.main import app

client = TestClient(app)


def test_frontend_page():
    response = client.get('/app')
    assert response.status_code == 200
    assert 'text/html' in response.headers['content-type']
    assert 'ResolveProof' in response.text
    assert 'id="login-form"' in response.text
    assert 'id="workspace"' in response.text
    assert '/app/assets/app.css' in response.text
    assert '/app/assets/app.js' in response.text


@pytest.mark.parametrize('path,content_type,marker', [
    ('/favicon.ico', 'image/svg+xml', '<svg'),
    ('/app/assets/mark.svg', 'image/svg+xml', '<svg'),
    ('/app/assets/app.css', 'text/css', '.workspace'),
    ('/app/assets/app.js', 'javascript', '/auth/login'),
])
def test_frontend_assets(path, content_type, marker):
    response = client.get(path)
    assert response.status_code == 200
    assert content_type in response.headers['content-type']
    assert marker in response.text


def test_frontend_security_headers():
    response = client.get('/app')
    policy = response.headers['content-security-policy']
    assert "script-src 'self'" in policy
    assert "connect-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "'unsafe-inline'" not in policy
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['cache-control'] == 'no-store'


def test_frontend_routes_excluded_from_openapi():
    paths = client.get('/openapi.json').json()['paths']
    assert '/app' not in paths
    assert '/app/assets/app.js' not in paths
    assert '/tickets' in paths
    assert '/auth/login' in paths


def test_unknown_frontend_asset_not_served():
    assert client.get('/app/assets/.env').status_code == 404


def test_existing_home_endpoint_preserved():
    response = client.get('/')
    assert response.status_code == 200
    assert response.json()['application'] == 'ResolveProof'
