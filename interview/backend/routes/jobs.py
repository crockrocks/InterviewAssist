import asyncio

from fastapi import APIRouter, Depends, HTTPException, Response

import screening
from auth import own_job, recruiter
from db import db, now, out
from llm_factory import AIUnavailable
from models import CriteriaDraftIn, JobIn

router = APIRouter(prefix='/api/jobs')

# What a board card or table row needs; the full résumé is loaded with the candidate panel.
_CARD = {
    'stage': 1, 'appliedAt': 1, 'movedAt': 1, 'profile.name': 1, 'profile.position': 1, 'profile.skills': 1,
    'screening': 1, 'noteCount': {'$size': '$notes'},
}


@router.get('')
async def list_jobs(user: dict = Depends(recruiter)):
    jobs = await db().jobs.find({'workspaceId': user['workspaceId']}, {'description': 0}).sort('createdAt', -1).to_list(500)
    counts: dict = {}
    async for row in db().applications.aggregate([
        {'$match': {'workspaceId': user['workspaceId']}},
        {'$group': {'_id': {'job': '$jobId', 'stage': '$stage'}, 'n': {'$sum': 1}}},
    ]):
        counts.setdefault(row['_id']['job'], {})[row['_id']['stage']] = row['n']
    return [{**out(j), 'counts': counts.get(j['_id'], {})} for j in jobs]


@router.post('', status_code=201)
async def create_job(data: JobIn, user: dict = Depends(recruiter)):
    workspace = await db().workspaces.find_one({'_id': user['workspaceId']})
    job = {**data.model_dump(), 'workspaceId': user['workspaceId'], 'company': workspace['name'],
           'demo': bool(user.get('demo')), 'createdAt': now(), 'updatedAt': now()}
    job['_id'] = (await db().jobs.insert_one(job)).inserted_id
    return out(job)


@router.post('/draft-criteria')
async def draft_criteria(data: CriteriaDraftIn, _: dict = Depends(recruiter)):
    try:
        return await asyncio.to_thread(screening.draft_criteria, data.title, data.level, data.description)
    except AIUnavailable as e:
        raise HTTPException(503, str(e))
    except Exception:
        raise HTTPException(502, 'The AI did not answer. Try again, or add criteria yourself.')


@router.get('/{job_id}')
async def get_job(job: dict = Depends(own_job)):
    return {**out(job), 'criteriaVersion': screening.criteria_version(job['criteria'])}


@router.put('/{job_id}')
async def update_job(data: JobIn, job: dict = Depends(own_job)):
    await db().jobs.update_one({'_id': job['_id']}, {'$set': {**data.model_dump(), 'updatedAt': now()}})
    return out(await db().jobs.find_one({'_id': job['_id']}))


@router.delete('/{job_id}')
async def delete_job(response: Response, job: dict = Depends(own_job)):
    """Delete a job nobody applied to. With applicants it is closed instead, so their history survives."""
    if await db().applications.count_documents({'jobId': job['_id']}, limit=1):
        await db().jobs.update_one({'_id': job['_id']}, {'$set': {'status': 'closed', 'updatedAt': now()}})
        return {'result': 'closed'}
    await db().jobs.delete_one({'_id': job['_id']})
    return {'result': 'deleted'}


@router.get('/{job_id}/applications')
async def job_applications(job: dict = Depends(own_job)):
    rows = await db().applications.aggregate([
        {'$match': {'jobId': job['_id']}}, {'$sort': {'appliedAt': 1}}, {'$project': _CARD}]).to_list(1000)
    return out(rows)


@router.post('/{job_id}/screen')
async def screen_all(job: dict = Depends(own_job)):
    """Queue every active applicant without an up-to-date score."""
    if not job['criteria']:
        raise HTTPException(409, 'Add screening criteria to this job first.')
    waiting = db().applications.find({
        'jobId': job['_id'], 'stage': {'$nin': ['rejected', 'withdrawn', 'hired']},
        'screening.criteriaVersion': {'$ne': screening.criteria_version(job['criteria'])}}, {'_id': 1})
    return {'queued': sum([await screening.enqueue(a['_id']) async for a in waiting])}
