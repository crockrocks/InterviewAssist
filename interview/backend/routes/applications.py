"""The recruiter's side of an application: review, stages, notes and screening."""
import secrets

from fastapi import APIRouter, Depends, HTTPException

import screening
from auth import recruiter, reviewed_application
from db import db, now, out
from models import NoteIn, StageIn

router = APIRouter(prefix='/api/applications')


@router.get('/{application_id}')
async def get_application(application: dict = Depends(reviewed_application)):
    history = await db().events.find({'applicationId': application['_id']}).sort('at', 1).to_list(500)
    return {**out(application), 'history': out(history)}


@router.post('/{application_id}/stage')
async def move(data: StageIn, application: dict = Depends(reviewed_application), user: dict = Depends(recruiter)):
    if application['stage'] == 'withdrawn':
        raise HTTPException(409, 'The candidate withdrew this application.')
    if data.expected == data.to:
        return {'stage': data.to}
    # Matching on the stage the recruiter saw means two people can't silently overwrite each other.
    moved = await db().applications.update_one(
        {'_id': application['_id'], 'stage': data.expected}, {'$set': {'stage': data.to, 'movedAt': now()}})
    if not moved.modified_count:
        raise HTTPException(409, f'Someone already moved this candidate to "{application["stage"]}".')
    await db().events.insert_one({
        'applicationId': application['_id'], 'type': 'moved', 'actor': user['name'],
        'from': data.expected, 'to': data.to, 'at': now()})
    return {'stage': data.to}


@router.post('/{application_id}/notes', status_code=201)
async def add_note(data: NoteIn, application: dict = Depends(reviewed_application), user: dict = Depends(recruiter)):
    note = {'id': secrets.token_hex(6), 'author': user['name'], 'text': data.text, 'at': now()}
    await db().applications.update_one({'_id': application['_id']}, {'$push': {'notes': note}})
    return note


@router.delete('/{application_id}/notes/{note_id}', status_code=204)
async def delete_note(note_id: str, application: dict = Depends(reviewed_application)):
    await db().applications.update_one({'_id': application['_id']}, {'$pull': {'notes': {'id': note_id}}})


@router.post('/{application_id}/screen', status_code=202)
async def screen(application: dict = Depends(reviewed_application)):
    job = await db().jobs.find_one({'_id': application['jobId']})
    if not job or not job['criteria']:
        raise HTTPException(409, 'Add screening criteria to this job first.')
    if application['stage'] == 'withdrawn':
        raise HTTPException(409, 'The candidate withdrew this application.')
    return {'queued': await screening.enqueue(application['_id'])}
