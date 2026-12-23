"""Demo sandboxes: a private workspace of made-up data for each visitor, deleted after a day."""
import asyncio
import json
import logging
import secrets
from datetime import timedelta
from functools import lru_cache
from html import escape
from pathlib import Path

import pymupdf
from bson import ObjectId

import files
from config import Config
from db import db, now
from demo.seed import APPLICATIONS, CANDIDATE_LOGIN, COMPANY, JOBS, PEOPLE
from parse import extract_text
from screening import criteria_version

logger = logging.getLogger(__name__)

# Real screenings of these résumés, saved by build_screenings.py, so opening a demo makes no model calls.
SCREENINGS = Path(__file__).with_name('screenings.json')
_PATH = ['applied', 'shortlisted', 'interview', 'offer']


def job_criteria(key: str) -> list[dict]:
    return [{'id': f'c{i}', 'label': label, 'must': must, 'weight': weight}
            for i, (label, must, weight) in enumerate(JOBS[key]['criteria'], 1)]


def _resume_html(key: str) -> str:
    p = PEOPLE[key]
    work = ''.join(
        f'<h3>{escape(title)}, {escape(company)}</h3><p class="when">{escape(when)}</p><ul>'
        + ''.join(f'<li>{escape(x)}</li>' for x in did) + '</ul>'
        for company, title, when, did in p['experiences'])
    projects = ''.join(
        f'<h3>{escape(name)}</h3><ul>' + ''.join(f'<li>{escape(x)}</li>' for x in details) + '</ul>'
        for name, details in p['projects'])
    degree, school, year = p['education']
    return (
        f'<h1>{escape(p["name"])}</h1><p class="when">{escape(p["position"])} | {key}@example.com | +91 90000 00000</p>'
        f'<h2>Skills</h2><p>{escape(", ".join(p["skills"]))}</p><h2>Experience</h2>{work}'
        + (f'<h2>Projects</h2>{projects}' if projects else '')
        + f'<h2>Education</h2><p>{escape(degree)}, {escape(school)}, {year}</p>'
        + (f'<p class="when">{escape(p["extra"])}</p>' if p['extra'] else ''))


@lru_cache(maxsize=None)
def resume(key: str) -> tuple[str, str, int]:
    """Path, text and size of a made-up résumé. The PDF is drawn once and shared by every sandbox."""
    folder = Path(Config.DATA_DIR) / 'demo'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{key}.pdf'
    css = ('* {font-family: sans-serif; font-size: 10.5px; line-height: 1.45} h1 {font-size: 22px} '
           'h2 {font-size: 13px; margin-top: 14px} h3 {font-size: 11px; margin-bottom: 0} .when {color: #666666; margin-top: 0}')
    story = pymupdf.Story(_resume_html(key), user_css=css)
    writer = pymupdf.DocumentWriter(str(path))
    page, more = pymupdf.paper_rect('a4'), 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (56, 56, -56, -56))
        story.draw(device)
        writer.end_page()
    writer.close()
    data = path.read_bytes()
    return str(path), extract_text(data), len(data)


def _profile(key: str, file_id: str, size: int) -> dict:
    p = PEOPLE[key]
    degree, school, year = p['education']
    return {
        'name': p['name'], 'email': f'{key}@example.com', 'phone': '+91 90000 00000', 'position': p['position'],
        'linkedin': '', 'github': '', 'skills': p['skills'],
        'experiences': [{'company': c, 'title': t, 'duration': w, 'responsibilities': d} for c, t, w, d in p['experiences']],
        'projects': [{'name': n, 'details': d} for n, d in p['projects']],
        'educations': [{'degree': degree, 'institution': school, 'year': year}], 'certifications': [],
        'resumeFile': {'id': file_id, 'name': f'{p["name"]} resume.pdf', 'size': size},
    }


def _history(application_id, name: str, stage: str, applied) -> list[dict]:
    """A believable trail of moves, spread between applying and today."""
    path = _PATH[:_PATH.index(stage) + 1] if stage in _PATH else ['applied', stage]
    gap = (now() - applied) / (len(path) + 1)
    events = [{'applicationId': application_id, 'type': 'applied', 'actor': name, 'to': 'applied', 'at': applied}]
    for i in range(1, len(path)):
        events.append({'applicationId': application_id, 'type': 'moved', 'actor': 'Demo recruiter',
                       'from': path[i - 1], 'to': path[i], 'at': applied + gap * i})
    return events


async def create(role: str) -> dict:
    """Build a sandbox and return the account to sign in with."""
    tag, start = secrets.token_hex(6), now()
    screenings = json.loads(SCREENINGS.read_text(encoding='utf-8')) if SCREENINGS.exists() else {}
    resumes = await asyncio.to_thread(lambda: {key: resume(key) for key in PEOPLE})

    workspace = {'_id': ObjectId(), 'name': COMPANY, 'demo': True, 'createdAt': start,
                 'expiresAt': start + timedelta(hours=Config.DEMO_HOURS)}
    base = {'workspaceId': workspace['_id'], 'demo': True, 'createdAt': start}
    recruiter = {'_id': ObjectId(), **base, 'name': 'Demo recruiter', 'email': f'recruiter-{tag}@demo.invalid',
                 'role': 'recruiter', 'demoLogin': 'recruiter'}
    people = {
        key: {'_id': ObjectId(), **base, 'name': p['name'], 'email': f'{key}-{tag}@demo.invalid', 'role': 'candidate',
              'demoLogin': 'candidate' if key == CANDIDATE_LOGIN else None}
        for key, p in PEOPLE.items()}
    jobs = {
        key: {'_id': ObjectId(), **base, 'company': COMPANY, 'status': 'open', 'updatedAt': start,
              **{k: v for k, v in j.items() if k != 'criteria'}, 'criteria': job_criteria(key),
              'createdAt': start - timedelta(days=16 - i)}
        for i, (key, j) in enumerate(JOBS.items())}

    stored, profiles = [], {}
    for key, (path, text, size) in resumes.items():
        file_id = secrets.token_urlsafe(18)
        profiles[key] = _profile(key, file_id, size)
        stored.append({'_id': file_id, 'ownerId': people[key]['_id'], 'name': profiles[key]['resumeFile']['name'],
                       'size': size, 'text': text, 'path': path, 'shared': True, 'createdAt': start})

    applications, events = [], []
    for job, key, stage, days, note in APPLICATIONS:
        applied = start - timedelta(days=days, hours=2)
        saved = screenings.get(f'{job}/{key}')
        history = _history(ObjectId(), PEOPLE[key]['name'], stage, applied)
        events += history
        applications.append({
            '_id': history[0]['applicationId'], 'jobId': jobs[job]['_id'], 'userId': people[key]['_id'],
            'workspaceId': workspace['_id'], 'stage': stage, 'appliedAt': applied, 'movedAt': history[-1]['at'],
            'note': '', 'profile': profiles[key],
            'screening': {'status': 'done', 'finishedAt': applied, **saved,
                          'criteriaVersion': criteria_version(jobs[job]['criteria'])} if saved else {'status': 'none'},
            'notes': [{'id': secrets.token_hex(6), 'author': 'Demo recruiter', 'text': note, 'at': history[-1]['at']}] if note else [],
        })

    await db().workspaces.insert_one(workspace)
    await db().users.insert_many([recruiter, *people.values()])
    await db().jobs.insert_many(list(jobs.values()))
    await db().files.insert_many(stored)
    await db().profiles.insert_many([{'userId': people[k]['_id'], **p, 'updatedAt': start} for k, p in profiles.items()])
    await db().applications.insert_many(applications)
    await db().events.insert_many(events)
    return recruiter if role == 'recruiter' else people[CANDIDATE_LOGIN]


async def delete_expired() -> int:
    expired = await db().workspaces.distinct('_id', {'demo': True, 'expiresAt': {'$lte': now()}})
    for workspace_id in expired:
        await files.erase_users(await db().users.distinct('_id', {'workspaceId': workspace_id}))
        await files.erase_applications({'workspaceId': workspace_id})
        await db().jobs.delete_many({'workspaceId': workspace_id})
        await db().workspaces.delete_one({'_id': workspace_id})  # last, so an interrupted clean-up is retried
    return len(expired)


async def cleanup_forever() -> None:
    while True:
        try:
            if removed := await delete_expired():
                logger.info('Removed %d expired demo sandboxes', removed)
        except Exception:
            logger.exception('Demo clean-up failed')
        await asyncio.sleep(3600)
