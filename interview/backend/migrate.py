"""Bring accounts, résumés, jobs and applications over from the first version of InterviewAssist.

    python migrate.py run --from SIH --uploads path/to/old/uploads
    python migrate.py give you@example.com      # make a recruiter account the owner of the imported jobs

The old database is only read. Records keep their ids, so running this twice changes nothing.
"""
import argparse
import asyncio
import re
from pathlib import Path

from bson import ObjectId

import files
from config import Config
from db import close, db, ensure_indexes, now
from models import ProfileIn
from parse import extract_text

WORKSPACE = 'Imported jobs'
STAGES = {'accepted': 'shortlisted', 'selected': 'shortlisted', 'shortlisted': 'shortlisted', 'rejected': 'rejected'}


async def _keep(collection: str, doc: dict) -> int:
    """Insert a record unless it was already imported (it may have changed since)."""
    result = await db()[collection].update_one({'_id': doc.pop('_id')}, {'$setOnInsert': doc}, upsert=True)
    return int(result.upserted_id is not None)


async def _workspace():
    await db().workspaces.update_one({'imported': True}, {'$setOnInsert': {'name': WORKSPACE, 'createdAt': now()}}, upsert=True)
    return (await db().workspaces.find_one({'imported': True}))['_id']


async def _resume_file(user_id, old: dict, uploads: Path) -> dict | None:
    file_id = f'imported-{user_id}'
    if not await db().files.find_one({'_id': file_id}):
        name = Path(old.get('resume_filename') or '').name
        source = uploads / name
        if not name or not source.is_file():
            return None
        data = source.read_bytes()
        files.FOLDER.mkdir(parents=True, exist_ok=True)
        path = files.FOLDER / f'{file_id}.pdf'
        path.write_bytes(data)
        await db().files.insert_one({'_id': file_id, 'ownerId': user_id, 'name': name, 'size': len(data),
                                     'text': extract_text(data), 'path': str(path), 'createdAt': now()})
    file = await db().files.find_one({'_id': file_id})
    return {'id': file_id, 'name': file['name'], 'size': file['size']}


async def run(source: str, uploads: Path) -> dict:
    old = db().client[source]
    await ensure_indexes()
    workspace = await _workspace()
    added = dict.fromkeys(('users', 'profiles', 'jobs', 'applications'), 0)
    skipped = []

    async for u in old.User.find():
        recruiter = bool(u.get('employee'))
        added['users'] += await _keep('users', {
            '_id': u['_id'], 'name': u['name'], 'email': u['email'].lower(), 'password': u['password'],
            'role': 'recruiter' if recruiter else 'candidate', 'workspaceId': workspace if recruiter else None, 'createdAt': now()})

    async for r in old.UserResume.find():
        user = await db().users.find_one({'email': r['email'].lower()})
        resume = user and await _resume_file(user['_id'], r, uploads)
        if not resume:
            skipped.append(f"résumé {r['_id']}: no matching account or PDF")
            continue
        fields = {k: r[k] for k in ProfileIn.model_fields if r.get(k)}
        details = ProfileIn(**{'name': user['name'], **fields, 'resumeFileId': resume['id']}).model_dump(exclude={'resumeFileId'})
        added['profiles'] += await _keep('profiles', {
            '_id': r['_id'], 'userId': user['_id'], **details, 'email': user['email'], 'resumeFile': resume, 'updatedAt': now()})

    async for j in old.JobOpening.find():
        added['jobs'] += await _keep('jobs', {
            '_id': j['_id'], 'title': j['title'], 'company': j.get('company', ''), 'location': j.get('location', ''),
            'level': j.get('level', ''), 'pay': j.get('pay', ''), 'summary': j.get('shortDescription', ''),
            'description': j.get('fullDescription', ''), 'status': 'open', 'criteria': [], 'demo': False,
            'workspaceId': workspace, 'createdAt': j['_id'].generation_time, 'updatedAt': now()})

    async for a in old.application.find():
        job = await db().jobs.find_one({'_id': ObjectId(a['jobId'])}) if ObjectId.is_valid(a.get('jobId') or '') else None
        user = await db().users.find_one({'email': a['email'].lower()})
        profile = user and await db().profiles.find_one({'userId': user['_id']}, {'_id': 0, 'userId': 0, 'updatedAt': 0})
        if not (job and profile):
            skipped.append(f"application {a['_id']}: its job or résumé no longer exists")
            continue
        stage = STAGES.get(str(a.get('status', '')).lower(), 'applied')
        new = await _keep('applications', {
            '_id': a['_id'], 'jobId': job['_id'], 'userId': user['_id'], 'workspaceId': workspace, 'stage': stage,
            'appliedAt': a['appliedAt'], 'movedAt': a['appliedAt'], 'note': '', 'profile': profile,
            'screening': {'status': 'none'}, 'notes': []})
        added['applications'] += new
        if new:
            await db().events.insert_one({'applicationId': a['_id'], 'type': 'applied', 'actor': user['name'],
                                          'to': 'applied', 'at': a['appliedAt']})
            if stage != 'applied':
                await db().events.insert_one({'applicationId': a['_id'], 'type': 'moved', 'actor': 'Import',
                                              'from': 'applied', 'to': stage, 'at': a['appliedAt']})
    return {'added': added, 'skipped': skipped}


async def give(email: str) -> str:
    user = await db().users.find_one({'email': email.lower(), 'role': 'recruiter'})
    if not user:
        return 'No recruiter account has that email. Create one in the app first (choose "Hiring").'
    workspace = await _workspace()
    if user['workspaceId'] != workspace and await db().jobs.find_one({'workspaceId': user['workspaceId']}):
        return 'That account already has jobs of its own. Use a new recruiter account, so those are not lost.'
    await db().users.update_one({'_id': user['_id']}, {'$set': {'workspaceId': workspace}})
    company = await db().workspaces.find_one({'_id': user['workspaceId']})
    if company and not company.get('imported'):
        await db().workspaces.update_one({'_id': workspace}, {'$set': {'name': company['name']}})
    return 'Done. Sign in with that account to see the imported jobs.'


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    run_args = commands.add_parser('run')
    run_args.add_argument('--from', dest='source', required=True)
    run_args.add_argument('--uploads', type=Path, required=True)
    commands.add_parser('give').add_argument('email')
    args = parser.parse_args()
    if not re.match(r'mongodb://(localhost|127\.0\.0\.1|mongo)(:|/|$)', Config.MONGO_URI):
        parser.error('MONGO_URI is not a local database. This script does not touch hosted ones.')
    try:
        print(await (run(args.source, args.uploads) if args.command == 'run' else give(args.email)))
    finally:
        close()


if __name__ == '__main__':
    asyncio.run(main())
