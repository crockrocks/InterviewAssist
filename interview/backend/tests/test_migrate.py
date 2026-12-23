import asyncio

from bson import ObjectId
from werkzeug.security import generate_password_hash

import db as database
import migrate


def _run(coroutine):
    async def fresh():
        database.close()  # the app's client belongs to another event loop
        try:
            return await coroutine
        finally:
            database.close()
    return asyncio.run(fresh())


def test_import_twice_and_use_it(mongo, tmp_path, pdf):
    mongo.client.drop_database(mongo.name)
    old = mongo.client['interviewassist_test_old']
    mongo.client.drop_database(old.name)
    (tmp_path / 'cv.pdf').write_bytes(pdf)
    job = ObjectId()
    old.User.insert_one({'name': 'Asha', 'email': 'Asha@example.com', 'password': generate_password_hash('old password'), 'employee': False, 'emp_code': None})
    old.UserResume.insert_many([
        {'email': 'Asha@example.com', 'name': 'Asha', 'skills': ['Python'], 'coverLetter': 'x', 'resume_filename': 'cv.pdf',
         'experiences': [{'company': 'A', 'duration': '2 y', 'responsibilities': ['Built it']}]},
        {'email': 'gone@example.com', 'name': 'Gone', 'resume_filename': '../../secret.pdf'}])
    old.JobOpening.insert_one({'_id': job, 'id': 1, 'title': 'ML Engineer', 'company': 'Old Co', 'fullDescription': 'Work on models'})
    old.application.insert_one({'userId': 'x', 'jobId': str(job), 'email': 'Asha@example.com', 'status': 'accepted', 'appliedAt': database.now()})

    first = _run(migrate.run(old.name, tmp_path))
    assert first['added'] == {'users': 1, 'profiles': 1, 'jobs': 1, 'applications': 1}
    assert len(first['skipped']) == 1
    mongo.applications.update_one({}, {'$set': {'stage': 'interview'}})
    second = _run(migrate.run(old.name, tmp_path))
    assert sum(second['added'].values()) == 0
    assert mongo.applications.find_one()['stage'] == 'interview'  # later changes survive a second run
    assert mongo.events.count_documents({}) == 2
    assert mongo.workspaces.count_documents({}) == 1

    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        assert c.post('/api/login', json={'email': 'asha@example.com', 'password': 'old password'}).status_code == 200
        profile = c.get('/api/profile').json()
        assert profile['experiences'][0]['responsibilities'] == ['Built it']
        assert c.get(f"/api/files/{profile['resumeFile']['id']}").content == pdf
        assert c.get('/api/my-applications').json()[0]['stage'] == 'interview'
        c.post('/api/logout')
        c.post('/api/register', json={'name': 'R', 'email': 'r@example.com', 'password': 'long enough', 'role': 'recruiter', 'company': 'New Co'})
        assert c.get('/api/jobs').json() == []
    assert _run(migrate.give('asha@example.com')).startswith('No recruiter')
    assert _run(migrate.give('r@example.com')).startswith('Done')
    with TestClient(main.app) as c:
        c.post('/api/login', json={'email': 'r@example.com', 'password': 'long enough'})
        jobs = c.get('/api/jobs').json()
        assert [j['title'] for j in jobs] == ['ML Engineer'] and jobs[0]['counts'] == {'interview': 1}
    mongo.client.drop_database(old.name)
