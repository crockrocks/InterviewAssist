import time
from datetime import timedelta
from pathlib import Path

import pytest

import demo
from conftest import JOB
from db import now
from llm_factory import KeyRejected


def wait_for_screening(recruiter, application):
    for _ in range(50):
        found = recruiter.get(f'/api/applications/{application}').json()
        if found['screening']['status'] in ('done', 'failed'):
            return found
        time.sleep(0.05)
    raise AssertionError('screening never finished')


# ── Accounts ────────────────────────────────────────────────────

def test_session_lifecycle(client, sign_up, mongo):
    c = sign_up('recruiter', 'Rec@Example.com')
    assert c.get('/api/me').json()['company'] == 'Acme'
    stolen = c.cookies['ia_session']
    assert mongo.sessions.find_one({'_id': stolen}) is None  # only a hash is stored
    assert c.post('/api/logout').status_code == 204
    c.cookies.set('ia_session', stolen)
    assert c.get('/api/me').json() is None  # the old cookie is dead, not just forgotten

    again = client()
    assert again.post('/api/login', json={'email': 'rec@example.com', 'password': 'nope'}).status_code == 401
    r = again.post('/api/login', json={'email': 'REC@example.com', 'password': 'long enough'})
    assert r.status_code == 200 and 'httponly' in r.headers['set-cookie'].lower()
    assert 'password' not in r.text


def test_registration_problems_are_explained(client, sign_up):
    sign_up('candidate', 'a@example.com')
    base = {'name': 'A', 'email': 'a@example.com', 'password': 'long enough', 'role': 'candidate'}
    assert client().post('/api/register', json=base).status_code == 409
    r = client().post('/api/register', json=base | {'email': 'b@example.com', 'password': 'short'})
    assert r.status_code == 422 and isinstance(r.json()['detail'], str) and r.json()['field'] == 'password'
    r = client().post('/api/register', json=base | {'email': 'b@example.com', 'role': 'recruiter'})
    assert 'Company' in r.json()['detail']


# ── Jobs ────────────────────────────────────────────────────────

def test_editing_and_closing_a_job(hiring, client, sign_up):
    recruiter, person, job, _ = hiring
    r = recruiter.put(f"/api/jobs/{job['id']}", json=JOB | {'title': 'Senior ML Engineer'})
    assert r.status_code == 200 and r.json()['title'] == 'Senior ML Engineer'
    assert recruiter.put(f"/api/jobs/{job['id']}", json=JOB | {'title': 'Senior ML Engineer'}).status_code == 200
    assert recruiter.put(f"/api/jobs/{job['id']}", json=JOB | {'workspaceId': 'x'}).status_code == 422

    assert recruiter.delete(f"/api/jobs/{job['id']}").json() == {'result': 'closed'}
    stranger = sign_up('candidate', 'late@example.com')
    assert stranger.get('/api/openings').json() == []
    assert stranger.get(f"/api/openings/{job['id']}").status_code == 404
    assert person.get(f"/api/openings/{job['id']}").status_code == 200  # they applied, so they can still read it

    empty = recruiter.post('/api/jobs', json=JOB).json()
    assert recruiter.delete(f"/api/jobs/{empty['id']}").json() == {'result': 'deleted'}
    assert recruiter.get('/api/jobs/not-an-id').status_code == 404


def test_search_is_literal(hiring):
    _, person, _, _ = hiring
    assert len(person.get('/api/openings', params={'q': 'pytorch acme'}).json()) == 1
    assert person.get('/api/openings', params={'q': '.*'}).json() == []


# ── Résumés ─────────────────────────────────────────────────────

def test_bad_uploads_are_refused(sign_up, pdf):
    c = sign_up('candidate', 'a@example.com')

    def send(name, data):
        return c.post('/api/profile/resume', files={'resume': (name, data, 'application/pdf')})

    assert send('cv.pdf', b'MZ not really a pdf').status_code == 422
    assert send('cv.pdf', b'%PDF-1.7 broken').status_code == 422
    assert send('cv.pdf', b'%PDF-' + b'0' * (5 * 1024 * 1024)).status_code == 413
    r = send('../../../etc/passwd.pdf', pdf)
    assert r.status_code == 200 and r.json()['file']['name'] == 'passwd.pdf'


@pytest.mark.parametrize('error, said', [(RuntimeError('model down'), 'did not answer'), (KeyRejected(), 'switched off')])
def test_a_model_outage_does_not_block_the_upload(sign_up, pdf, monkeypatch, error, said):
    def broken(text):
        raise error
    monkeypatch.setattr('routes.candidates.parse_resume', broken)
    r = sign_up('candidate', 'a@example.com').post('/api/profile/resume', files={'resume': ('cv.pdf', pdf)})
    assert r.status_code == 200 and said in r.json()['warning']
    assert r.json()['parsed']['phone'] and 'name' not in r.json()['parsed']  # contacts never need the model


def test_recruiter_keeps_the_resume_that_was_sent(hiring, pdf, mongo):
    recruiter, person, _, _ = hiring
    assert recruiter.get(f'/api/files/{person.file_id}').content == pdf
    new = person.post('/api/profile/resume', files={'resume': ('new.pdf', pdf)}).json()['file']
    person.put('/api/profile', json={'name': 'Asha Rao', 'resumeFileId': new['id']})
    assert recruiter.get(f'/api/files/{person.file_id}').status_code == 200
    assert recruiter.get(f"/api/files/{new['id']}").status_code == 404  # never sent to them


def test_deleting_an_account_erases_everything(hiring, mongo):
    recruiter, person, _, application = hiring
    path = Path(mongo.files.find_one({'_id': person.file_id})['path'])
    assert path.exists()
    assert person.request('DELETE', '/api/account', json={'password': 'wrong'}).status_code == 403
    assert person.request('DELETE', '/api/account', json={'password': 'long enough'}).status_code == 204
    assert not path.exists()
    assert person.get('/api/me').json() is None
    assert recruiter.get(f'/api/applications/{application}').status_code == 404
    assert [mongo[c].count_documents({}) for c in ('files', 'profiles', 'applications', 'events')] == [0, 0, 0, 0]


# ── Pipeline ────────────────────────────────────────────────────

def test_stage_moves_and_conflicts(hiring):
    recruiter, person, _, application = hiring
    move = lambda a, b: recruiter.post(f'/api/applications/{application}/stage', json={'expected': a, 'to': b})  # noqa: E731
    assert move('applied', 'shortlisted').json() == {'stage': 'shortlisted'}
    late = move('applied', 'rejected')
    assert late.status_code == 409 and 'shortlisted' in late.json()['detail']
    assert move('shortlisted', 'withdrawn').status_code == 422  # only the candidate can withdraw

    seen = recruiter.get(f'/api/applications/{application}').json()
    assert seen['stage'] == 'shortlisted' and [e['to'] for e in seen['history']] == ['applied', 'shortlisted']
    mine = person.get('/api/my-applications').json()[0]
    assert mine['stage'] == 'shortlisted' and 'screening' not in mine and 'notes' not in mine

    assert person.post(f'/api/my-applications/{application}/withdraw').status_code == 200
    assert move('shortlisted', 'offer').status_code == 409
    assert person.post(f'/api/my-applications/{application}/withdraw').status_code == 409


def test_applying_twice_and_after_withdrawing(hiring, sign_up):
    recruiter, person, job, application = hiring
    path = f"/api/openings/{job['id']}/apply"
    assert person.post(path, json={}).status_code == 409
    person.post(f'/api/my-applications/{application}/withdraw')
    assert person.post(path, json={}).json()['id'] == application
    assert sign_up('candidate', 'new@example.com').post(path, json={}).status_code == 409  # no résumé yet


def test_notes(hiring):
    recruiter, _, job, application = hiring
    note = recruiter.post(f'/api/applications/{application}/notes', json={'text': ' Call her '}).json()
    assert note['text'] == 'Call her'
    assert recruiter.get(f"/api/jobs/{job['id']}/applications").json()[0]['noteCount'] == 1
    assert recruiter.delete(f"/api/applications/{application}/notes/{note['id']}").status_code == 204
    assert recruiter.get(f'/api/applications/{application}').json()['notes'] == []


# ── Screening queue ─────────────────────────────────────────────

def test_applying_queues_a_screening_that_never_moves_anyone(hiring):
    recruiter, _, job, application = hiring
    done = wait_for_screening(recruiter, application)
    assert done['screening']['score'] == 80 and done['stage'] == 'applied'
    assert recruiter.post(f"/api/jobs/{job['id']}/screen").json() == {'queued': 0}  # already up to date
    changed = JOB | {'criteria': JOB['criteria'][:1]}
    recruiter.put(f"/api/jobs/{job['id']}", json=changed)
    assert recruiter.post(f"/api/jobs/{job['id']}/screen").json() == {'queued': 1}


def test_a_failed_screening_is_visible_and_can_be_retried(hiring, monkeypatch):
    recruiter, _, _, application = hiring
    wait_for_screening(recruiter, application)

    def broken(*_):
        raise RuntimeError('secret detail')
    monkeypatch.setattr('screening.screen', broken)
    recruiter.post(f'/api/applications/{application}/screen')
    failed = wait_for_screening(recruiter, application)['screening']
    assert failed['status'] == 'failed' and 'secret' not in failed['error']
    assert recruiter.post(f'/api/applications/{application}/screen').json() == {'queued': True}


# ── Demo ────────────────────────────────────────────────────────

def test_demo_sandbox(client, sign_up, mongo, app):
    a, b = client(), client()
    assert a.post('/api/demo', json={'role': 'recruiter'}).json()['demo'] is True
    b.post('/api/demo', json={'role': 'candidate'})
    jobs = a.get('/api/jobs').json()
    assert len(jobs) == 3 and sum(sum(j['counts'].values()) for j in jobs) == 12
    assert len(b.get('/api/openings').json()) == 3  # its own sandbox, not a's
    assert sign_up('candidate', 'real@example.com').get('/api/openings').json() == []

    assert a.post('/api/demo/switch', json={'role': 'candidate'}).json()['role'] == 'candidate'
    applied = a.get('/api/my-applications').json()
    assert applied[0]['stage'] == 'offer' and [h['to'] for h in applied[0]['history']][-1] == 'offer'

    mongo.workspaces.update_many({}, {'$set': {'expiresAt': now() - timedelta(minutes=1)}})
    assert app.portal.call(demo.delete_expired) == 2
    for name in ('workspaces', 'jobs', 'files', 'profiles', 'applications', 'events'):
        assert mongo[name].count_documents({}) == 0, name
    assert mongo.users.count_documents({}) == 1  # the real account stays
    assert Path(demo.resume('meera')[0]).exists()  # the shared PDFs stay too
