"""Every route is checked, including ones added later."""
import pytest

import auth
import main
from conftest import JOB

PUBLIC = {('POST', '/api/register'), ('POST', '/api/login'), ('POST', '/api/demo'), ('GET', '/api/health'), ('GET', '/api/me')}
SOME_ID = '6b2a1735d1e9bbc8ea205691'


def api_routes():
    """(method, path, dependencies) of every API route, however the routers are nested."""
    def walk(routes):
        for r in routes:
            if hasattr(r, 'dependant'):
                calls, todo = set(), [r.dependant]
                while todo:
                    d = todo.pop()
                    calls.add(d.call)
                    todo += d.dependencies
                yield from ((m, r.path, calls) for m in r.methods if r.path.startswith('/api/'))
            else:
                inner = getattr(r, 'original_router', None) or getattr(r, 'router', None)
                yield from walk(getattr(inner, 'routes', None) or getattr(r, 'routes', None) or [])
    return list(walk(main.app.routes))


def url(path: str) -> str:
    return '/'.join(SOME_ID if part.startswith('{') else part for part in path.split('/'))


def test_the_list_of_routes_is_complete():
    documented = {(m.upper(), p) for p, methods in main.app.openapi()['paths'].items() for m in methods}
    assert {(m, p) for m, p, _ in api_routes()} == documented
    assert len(documented) > 25


def test_guests_are_turned_away_everywhere(client):
    guest = client()
    for method, path, _ in api_routes():
        if (method, path) not in PUBLIC:
            assert guest.request(method, url(path)).status_code == 401, (method, path)


@pytest.mark.parametrize('role, needs', [('candidate', auth.recruiter), ('recruiter', auth.candidate)])
def test_the_wrong_role_is_refused(sign_up, role, needs):
    person = sign_up(role, 'x@example.com')
    checked = [(m, p) for m, p, calls in api_routes() if needs in calls]
    assert checked
    for method, path in checked:
        assert person.request(method, url(path)).status_code == 403, (method, path)


def test_another_workspace_sees_nothing(hiring, sign_up):
    _, person, job, application = hiring
    rival = sign_up('recruiter', 'rival@example.com')
    assert rival.get('/api/jobs').json() == []
    for method, path in [
        ('GET', f"/api/jobs/{job['id']}"), ('PUT', f"/api/jobs/{job['id']}"), ('DELETE', f"/api/jobs/{job['id']}"),
        ('GET', f"/api/jobs/{job['id']}/applications"), ('POST', f"/api/jobs/{job['id']}/screen"),
        ('GET', f'/api/applications/{application}'), ('POST', f'/api/applications/{application}/stage'),
        ('POST', f'/api/applications/{application}/notes'), ('DELETE', f'/api/applications/{application}/notes/abc'),
        ('POST', f'/api/applications/{application}/screen'), ('GET', f'/api/files/{person.file_id}'),
    ]:
        body = JOB if method == 'PUT' else {'expected': 'applied', 'to': 'hired'} if path.endswith('stage') else {'text': 'hi'}
        r = rival.request(method, path, json=None if method == 'GET' else body)
        assert r.status_code == 404, (method, path, r.status_code)


def test_another_candidate_sees_nothing(hiring, sign_up):
    _, person, _, application = hiring
    other = sign_up('candidate', 'other@example.com')
    assert other.get(f'/api/files/{person.file_id}').status_code == 404
    assert other.post(f'/api/my-applications/{application}/withdraw').status_code == 404
    assert other.get('/api/my-applications').json() == []
    # Someone else's upload can't be attached to your own profile either.
    assert other.put('/api/profile', json={'name': 'O', 'resumeFileId': person.file_id}).status_code == 422


def test_changes_from_another_site_are_refused(hiring):
    recruiter, _, job, _ = hiring
    assert recruiter.delete(f"/api/jobs/{job['id']}", headers={'Origin': 'https://evil.example'}).status_code == 403
