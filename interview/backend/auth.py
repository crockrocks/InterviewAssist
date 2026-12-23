"""Cookie sessions and the permission checks every route goes through."""
import asyncio
import hashlib
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import db, now, oid

_DUMMY_HASH = generate_password_hash(secrets.token_hex(8))


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(generate_password_hash, password)


async def check_password(user: dict | None, password: str) -> bool:
    # Hash even when the account doesn't exist, so response time doesn't reveal who has one.
    stored = (user or {}).get('password') or _DUMMY_HASH
    ok = await asyncio.to_thread(check_password_hash, stored, password)
    return ok and bool(user and user.get('password'))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def start_session(request: Request, response: Response, user: dict) -> None:
    await end_session(request, response)
    token = secrets.token_urlsafe(32)
    life = timedelta(hours=Config.DEMO_HOURS) if user.get('demo') else timedelta(days=Config.SESSION_DAYS)
    await db().sessions.insert_one(
        {'_id': _digest(token), 'userId': user['_id'], 'createdAt': now(), 'expiresAt': now() + life}
    )
    response.set_cookie(
        Config.COOKIE_NAME, token, max_age=int(life.total_seconds()), path=Config.COOKIE_PATH,
        httponly=True, samesite='lax', secure=request.url.scheme == 'https',
    )


async def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(Config.COOKIE_NAME)
    if token:
        await db().sessions.delete_one({'_id': _digest(token)})
    response.delete_cookie(Config.COOKIE_NAME, path=Config.COOKIE_PATH)


async def find_user(request: Request) -> dict | None:
    """The signed-in user, or None for a guest."""
    token = request.cookies.get(Config.COOKIE_NAME)
    session = token and await db().sessions.find_one({'_id': _digest(token), 'expiresAt': {'$gt': now()}})
    return await db().users.find_one({'_id': session['userId']}) if session else None


async def current_user(user: dict | None = Depends(find_user)) -> dict:
    if not user:
        raise HTTPException(401, 'Please sign in.')
    return user


async def recruiter(user: dict = Depends(current_user)) -> dict:
    if user['role'] != 'recruiter':
        raise HTTPException(403, 'Only recruiters can do that.')
    return user


async def candidate(user: dict = Depends(current_user)) -> dict:
    if user['role'] != 'candidate':
        raise HTTPException(403, 'Only candidates can do that.')
    return user


# Ownership. Someone else's record looks exactly like one that doesn't exist.

async def own_job(job_id: str, user: dict = Depends(recruiter)) -> dict:
    job = await db().jobs.find_one({'_id': oid(job_id), 'workspaceId': user['workspaceId']})
    if not job:
        raise HTTPException(404, 'Job not found.')
    return job


async def reviewed_application(application_id: str, user: dict = Depends(recruiter)) -> dict:
    found = await db().applications.find_one({'_id': oid(application_id), 'workspaceId': user['workspaceId']})
    if not found:
        raise HTTPException(404, 'Application not found.')
    return found


async def my_application(application_id: str, user: dict = Depends(candidate)) -> dict:
    found = await db().applications.find_one({'_id': oid(application_id), 'userId': user['_id']})
    if not found:
        raise HTTPException(404, 'Application not found.')
    return found


def visible_jobs(user: dict) -> dict:
    """Openings a candidate may see: a demo only shows its own sandbox, real accounts never see demos."""
    scope = {'workspaceId': user['workspaceId']} if user.get('demo') else {'demo': {'$ne': True}}
    return {**scope, 'status': 'open'}
