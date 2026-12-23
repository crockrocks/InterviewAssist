"""MongoDB access. Collections: users, sessions, workspaces, jobs, profiles, files, applications, events."""
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from config import Config

_client: AsyncIOMotorClient | None = None


def db() -> AsyncIOMotorDatabase:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(Config.MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=5000)
    return _client[Config.DB_NAME]


def close() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None


async def ensure_indexes() -> None:
    d = db()
    await d.users.create_index('email', unique=True)
    await d.sessions.create_index('expiresAt', expireAfterSeconds=0)
    await d.sessions.create_index('userId')
    await d.jobs.create_index('workspaceId')
    await d.profiles.create_index('userId', unique=True)
    await d.files.create_index('ownerId')
    await d.applications.create_index([('jobId', 1), ('userId', 1)], unique=True)
    await d.applications.create_index('workspaceId')
    await d.applications.create_index('userId')
    await d.applications.create_index('profile.resumeFile.id')
    await d.events.create_index([('applicationId', 1), ('at', 1)])


def now() -> datetime:
    return datetime.now(timezone.utc)


def oid(value: str) -> ObjectId:
    """Parse an id from a URL. A malformed id is just a record that doesn't exist."""
    if not ObjectId.is_valid(value):
        raise HTTPException(404, 'Not found.')
    return ObjectId(value)


def out(doc):
    """Make a MongoDB document JSON-friendly: ObjectIds become strings and _id becomes id."""
    if isinstance(doc, list):
        return [out(d) for d in doc]
    if isinstance(doc, dict):
        return {('id' if k == '_id' else k): out(v) for k, v in doc.items()}
    return str(doc) if isinstance(doc, ObjectId) else doc
