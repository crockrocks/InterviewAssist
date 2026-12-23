"""Tests use a throwaway MongoDB (TEST_MONGO_URI) and never a hosted one. No model, Qdrant or network is needed."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

URI = os.environ.get('TEST_MONGO_URI', 'mongodb://127.0.0.1:27018')
if not URI.startswith(('mongodb://127.0.0.1', 'mongodb://localhost')):
    raise SystemExit('Refusing to run: TEST_MONGO_URI must point at this machine.')
# Set before config is imported, so the developer's .env can't win.
os.environ.update(MONGO_URI=URI, DB_NAME='interviewassist_test', DATA_DIR=tempfile.mkdtemp(prefix='ia-test-'),
                  GROQ_AI_KEY='not-a-key', PREVIEW_LIMITS='0', RAGAS_SAMPLE_RATE='0', QDRANT_PORT='1', DIST_DIR='')

import pymongo  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import demo  # noqa: E402
import main  # noqa: E402
import screening  # noqa: E402

JOB = {'title': 'ML Engineer', 'description': 'Train and ship PyTorch models for real customers. ' * 3,
       'criteria': [{'id': 'c1', 'label': 'PyTorch in production', 'must': True, 'weight': 3},
                    {'id': 'c2', 'label': 'Docker', 'must': False, 'weight': 1}]}


@pytest.fixture
def mongo():
    return pymongo.MongoClient(URI, tz_aware=True)['interviewassist_test']


@pytest.fixture
def app(mongo, monkeypatch):
    mongo.client.drop_database(mongo.name)
    monkeypatch.setattr(main, 'ensure_collection', lambda: None)
    monkeypatch.setattr(main, 'get_dense_model', lambda: None)
    monkeypatch.setattr('files.delete_passages', lambda ids: None)
    monkeypatch.setattr(screening, 'screen', lambda *a: {'result': {
        'score': 80, 'summary': 'ok', 'criteria': [], 'retries': 0, 'suspicious': False, 'model': 'fake',
        'criteriaVersion': screening.criteria_version(a[1]['criteria'])}, 'passages': []})
    monkeypatch.setattr('routes.candidates.parse_resume', lambda text: {'name': 'Asha'})
    with TestClient(main.app) as running:
        yield running


@pytest.fixture
def client(app):
    """Make another browser: its own cookies, same running app."""
    def make() -> TestClient:
        other = TestClient(main.app)
        other.portal = app.portal  # share the event loop the database client belongs to
        return other
    return make


@pytest.fixture
def pdf() -> bytes:
    return Path(demo.resume('meera')[0]).read_bytes()


@pytest.fixture
def sign_up(client):
    def make(role: str, email: str) -> TestClient:
        c = client()
        body = {'name': email.split('@')[0].title(), 'email': email, 'password': 'long enough', 'role': role}
        r = c.post('/api/register', json=body | ({'company': 'Acme'} if role == 'recruiter' else {}))
        assert r.status_code == 201, r.text
        return c
    return make


@pytest.fixture
def applicant(sign_up, pdf):
    def make(email: str) -> TestClient:
        c = sign_up('candidate', email)
        file = c.post('/api/profile/resume', files={'resume': ('cv.pdf', pdf, 'application/pdf')}).json()['file']
        r = c.put('/api/profile', json={'name': 'Asha Rao', 'skills': ['PyTorch'], 'resumeFileId': file['id']})
        assert r.status_code == 200, r.text
        c.file_id = file['id']
        return c
    return make


@pytest.fixture
def hiring(sign_up, applicant):
    """A recruiter with one job, and one person who applied to it."""
    recruiter, person = sign_up('recruiter', 'rec@example.com'), applicant('asha@example.com')
    job = recruiter.post('/api/jobs', json=JOB).json()
    applied = person.post(f"/api/openings/{job['id']}/apply", json={'note': 'Hello'}).json()
    return recruiter, person, job, applied['id']
