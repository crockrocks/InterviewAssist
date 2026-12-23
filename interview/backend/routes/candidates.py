"""The candidate's side: résumé and profile, openings, and their own applications."""
import asyncio
import logging
import re

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

import files
import screening
from auth import candidate, current_user, my_application, visible_jobs
from config import Config
from db import db, now, oid, out
from llm_factory import AIUnavailable
from models import ApplyIn, ProfileIn
from parse import BadResume, extract_text, find_contacts, parse_resume

router = APIRouter(prefix='/api')
logger = logging.getLogger(__name__)

_JOB_CARD = ('title', 'company', 'location', 'level', 'pay', 'summary', 'createdAt', 'status')


# ── Résumé and profile ──────────────────────────────────────────

@router.post('/profile/resume')
async def upload_resume(resume: UploadFile = File(...), user: dict = Depends(candidate)):
    data = await resume.read(Config.MAX_RESUME_BYTES + 1)
    if len(data) > Config.MAX_RESUME_BYTES:
        raise HTTPException(413, 'That file is larger than 5 MB.')
    try:
        text = await asyncio.to_thread(extract_text, data)
    except BadResume as e:
        raise HTTPException(422, str(e))
    await files.drop_unused(user['_id'])
    file = await files.save(user['_id'], resume.filename or '', data, text)
    warning = None
    try:
        parsed = await asyncio.to_thread(parse_resume, text)
    except Exception as e:
        logger.warning('Résumé parsing failed: %s', type(e).__name__)
        parsed = find_contacts(text)
        reason = str(e) if isinstance(e, AIUnavailable) else 'The AI did not answer.'
        warning = (f'{reason} Your PDF is uploaded, but only contact details were read from it. '
                   'Fill in or correct the rest below, then save.')
    return {'file': {'id': file['_id'], 'name': file['name'], 'size': file['size']}, 'parsed': parsed, 'warning': warning}


@router.get('/profile')
async def get_profile(user: dict = Depends(candidate)):
    return out(await db().profiles.find_one({'userId': user['_id']}))


@router.put('/profile')
async def save_profile(data: ProfileIn, user: dict = Depends(candidate)):
    file = await db().files.find_one({'_id': data.resumeFileId, 'ownerId': user['_id']})
    if not file:
        raise HTTPException(422, 'Upload your résumé first.')
    profile = {
        **data.model_dump(exclude={'resumeFileId'}), 'email': user['email'], 'updatedAt': now(),
        'resumeFile': {'id': file['_id'], 'name': file['name'], 'size': file['size']},
    }
    await db().profiles.update_one({'userId': user['_id']}, {'$set': profile}, upsert=True)
    await files.drop_unused(user['_id'])
    return out(await db().profiles.find_one({'userId': user['_id']}))


@router.get('/files/{file_id}')
async def download(file_id: str, user: dict = Depends(current_user)):
    """A résumé opens for its owner, and for recruiters it was sent to."""
    file = await db().files.find_one({'_id': file_id})
    allowed = file and (
        file['ownerId'] == user['_id']
        or user['role'] == 'recruiter' and await db().applications.find_one(
            {'workspaceId': user['workspaceId'], 'profile.resumeFile.id': file_id}, {'_id': 1}))
    if not allowed:
        raise HTTPException(404, 'File not found.')
    return FileResponse(file['path'], media_type='application/pdf', filename=file['name'],
                        content_disposition_type='inline', headers={'Cache-Control': 'private, no-store'})


# ── Openings ────────────────────────────────────────────────────

@router.get('/openings')
async def openings(q: str = '', user: dict = Depends(candidate)):
    query = visible_jobs(user)
    words = [re.escape(w) for w in q[:100].split()]
    if words:
        query['$and'] = [
            {'$or': [{f: {'$regex': w, '$options': 'i'}} for f in ('title', 'company', 'location', 'summary', 'description')]}
            for w in words]
    jobs = await db().jobs.find(query, dict.fromkeys(_JOB_CARD, 1)).sort('createdAt', -1).to_list(200)
    applied = {a['jobId']: a['stage'] async for a in db().applications.find({'userId': user['_id']}, {'jobId': 1, 'stage': 1})}
    return [{**out(j), 'myStage': applied.get(j['_id'])} for j in jobs]


@router.get('/openings/{job_id}')
async def opening(job_id: str, user: dict = Depends(candidate)):
    mine = await db().applications.find_one({'jobId': oid(job_id), 'userId': user['_id']}, {'stage': 1})
    # Someone who applied can still read the job after it closes.
    job = await db().jobs.find_one({'_id': oid(job_id)} if mine else {**visible_jobs(user), '_id': oid(job_id)},
                                   dict.fromkeys((*_JOB_CARD, 'description'), 1))
    if not job:
        raise HTTPException(404, 'This job is no longer open.')
    return {**out(job), 'application': out(mine)}


@router.post('/openings/{job_id}/apply', status_code=201)
async def apply(job_id: str, data: ApplyIn, user: dict = Depends(candidate)):
    job = await db().jobs.find_one({**visible_jobs(user), '_id': oid(job_id)})
    if not job:
        raise HTTPException(404, 'This job is no longer open.')
    profile = await db().profiles.find_one({'userId': user['_id']}, {'_id': 0, 'userId': 0, 'updatedAt': 0})
    if not profile:
        raise HTTPException(409, 'Add your résumé before applying.')
    fresh = {'workspaceId': job['workspaceId'], 'stage': 'applied', 'appliedAt': now(), 'movedAt': now(),
             'note': data.note, 'profile': profile, 'screening': {'status': 'none'}, 'notes': []}
    # Insert, or revive an application the candidate withdrew earlier. Anything else is a duplicate.
    who = {'jobId': job['_id'], 'userId': user['_id']}
    application = await db().applications.find_one({**who})
    if application and application['stage'] != 'withdrawn':
        raise HTTPException(409, 'You already applied for this job.')
    if application:
        fresh['notes'] = application['notes']
    await db().applications.update_one(who, {'$set': fresh}, upsert=True)
    application = await db().applications.find_one(who)
    await db().events.insert_one({'applicationId': application['_id'], 'type': 'applied', 'actor': user['name'],
                                  'to': 'applied', 'at': now()})
    if job['criteria']:
        await screening.enqueue(application['_id'])
    return {'id': str(application['_id']), 'stage': 'applied'}


# ── My applications ─────────────────────────────────────────────

@router.get('/my-applications')
async def my_applications(user: dict = Depends(candidate)):
    mine = await db().applications.find(
        {'userId': user['_id']}, {'jobId': 1, 'stage': 1, 'appliedAt': 1, 'movedAt': 1}).sort('appliedAt', -1).to_list(500)
    jobs = {j['_id']: j async for j in db().jobs.find(
        {'_id': {'$in': [a['jobId'] for a in mine]}}, dict.fromkeys(_JOB_CARD, 1))}
    history: dict = {}
    async for e in db().events.find({'applicationId': {'$in': [a['_id'] for a in mine]}}).sort('at', 1):
        history.setdefault(e['applicationId'], []).append({'to': e['to'], 'at': e['at']})
    return [{**out(a), 'job': out(jobs.get(a['jobId'])), 'history': history.get(a['_id'], [])} for a in mine]


@router.post('/my-applications/{application_id}/withdraw')
async def withdraw(application: dict = Depends(my_application), user: dict = Depends(candidate)):
    changed = await db().applications.update_one(
        {'_id': application['_id'], 'stage': {'$nin': ['withdrawn', 'hired', 'rejected']}},
        {'$set': {'stage': 'withdrawn', 'movedAt': now()}})
    if not changed.modified_count:
        raise HTTPException(409, 'This application is already finished.')
    await db().events.insert_one({
        'applicationId': application['_id'], 'type': 'moved', 'actor': user['name'],
        'from': application['stage'], 'to': 'withdrawn', 'at': now()})
    return {'stage': 'withdrawn'}
