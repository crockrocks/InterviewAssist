"""Résumé PDFs on disk. The database keeps the name, owner and text; the path never comes from a visitor."""
import asyncio
import logging
import os
import secrets
from pathlib import Path

from config import Config
from db import db, now
from retrieval.qdrant_client import delete_passages

logger = logging.getLogger(__name__)

FOLDER = Path(Config.DATA_DIR) / 'resumes'


async def save(owner_id, name: str, data: bytes, text: str) -> dict:
    file_id = secrets.token_urlsafe(18)
    path = FOLDER / f'{file_id}.pdf'

    def write():
        FOLDER.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    await asyncio.to_thread(write)
    clean = ''.join(ch for ch in os.path.basename(name) if ch.isprintable() and ch not in '"\\/')[-120:]
    doc = {'_id': file_id, 'ownerId': owner_id, 'name': clean or 'resume.pdf', 'size': len(data),
           'text': text, 'path': str(path), 'createdAt': now()}
    await db().files.insert_one(doc)
    return doc


async def _delete(query: dict) -> None:
    found = await db().files.find(query, {'path': 1, 'shared': 1}).to_list(None)
    for f in found:
        if not f.get('shared'):  # demo résumés are one set of PDFs used by every sandbox
            Path(f['path']).unlink(missing_ok=True)
    await db().files.delete_many({'_id': {'$in': [f['_id'] for f in found]}})


async def drop_unused(owner_id) -> None:
    """Remove a candidate's uploads that neither their profile nor an application uses any more."""
    used = await db().applications.distinct('profile.resumeFile.id', {'userId': owner_id})
    profile = await db().profiles.find_one({'userId': owner_id}, {'resumeFile': 1})
    if profile:
        used.append(profile['resumeFile']['id'])
    await _delete({'ownerId': owner_id, '_id': {'$nin': used}})


async def erase_applications(query: dict) -> None:
    """Delete applications with their history and search entries."""
    ids = await db().applications.distinct('_id', query)
    await db().applications.delete_many({'_id': {'$in': ids}})
    await db().events.delete_many({'applicationId': {'$in': ids}})
    try:
        await asyncio.to_thread(delete_passages, [str(i) for i in ids])
    except Exception as e:
        logger.warning('Could not remove search entries for %d applications: %s', len(ids), e)


async def erase_users(user_ids: list) -> None:
    """Delete people and everything stored about them."""
    who = {'$in': user_ids}
    await erase_applications({'userId': who})
    await _delete({'ownerId': who})
    await db().profiles.delete_many({'userId': who})
    await db().sessions.delete_many({'userId': who})
    await db().users.delete_many({'_id': who})
