from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pymongo.errors import DuplicateKeyError

import demo
import files
from auth import check_password, candidate, current_user, end_session, find_user, hash_password, start_session
from db import db, now
from models import DeleteAccountIn, DemoIn, LoginIn, RegisterIn

router = APIRouter(prefix='/api')


async def _me(user: dict) -> dict:
    workspace = user.get('workspaceId') and await db().workspaces.find_one({'_id': user['workspaceId']})
    return {
        'id': str(user['_id']), 'name': user['name'], 'email': user['email'], 'role': user['role'],
        'demo': bool(user.get('demo')), 'company': workspace['name'] if workspace else None,
        'hasProfile': bool(await db().profiles.find_one({'userId': user['_id']}, {'_id': 1})),
    }


@router.post('/register', status_code=201)
async def register(data: RegisterIn, request: Request, response: Response):
    user = {'name': data.name, 'email': data.email.lower(), 'password': await hash_password(data.password),
            'role': data.role, 'workspaceId': None, 'createdAt': now()}
    try:
        user['_id'] = (await db().users.insert_one(user)).inserted_id
    except DuplicateKeyError:
        raise HTTPException(409, 'That email already has an account. Sign in instead.')
    if data.role == 'recruiter':
        made = await db().workspaces.insert_one({'name': data.company, 'createdAt': now()})
        user['workspaceId'] = made.inserted_id
        await db().users.update_one({'_id': user['_id']}, {'$set': {'workspaceId': made.inserted_id}})
    await start_session(request, response, user)
    return await _me(user)


@router.post('/login')
async def login(data: LoginIn, request: Request, response: Response):
    user = await db().users.find_one({'email': data.email.lower()})
    if not await check_password(user, data.password):
        raise HTTPException(401, 'Wrong email or password.')
    await start_session(request, response, user)
    return await _me(user)


@router.get('/me')
async def me(user: dict | None = Depends(find_user)):
    return await _me(user) if user else None  # a guest is an ordinary answer, not an error


@router.post('/logout', status_code=204)
async def logout(request: Request, response: Response, _: dict = Depends(current_user)):
    await end_session(request, response)


@router.delete('/account', status_code=204)
async def delete_account(data: DeleteAccountIn, request: Request, response: Response, user: dict = Depends(candidate)):
    if not user.get('demo') and not await check_password(user, data.password):
        raise HTTPException(403, 'Wrong password.')
    await end_session(request, response)
    await files.erase_users([user['_id']])


@router.post('/demo', status_code=201)
async def start_demo(data: DemoIn, request: Request, response: Response):
    user = await demo.create(data.role)
    await start_session(request, response, user)
    return await _me(user)


@router.post('/demo/switch')
async def switch_demo(data: DemoIn, request: Request, response: Response, user: dict = Depends(current_user)):
    """Look at the same sandbox from the other side."""
    if not user.get('demo'):
        raise HTTPException(403, 'Only demo accounts can switch sides.')
    other = await db().users.find_one({'workspaceId': user['workspaceId'], 'demoLogin': data.role})
    if not other:
        raise HTTPException(404, 'This demo no longer has that account. Start a new one.')
    await start_session(request, response, other)
    return await _me(other)
