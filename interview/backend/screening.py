"""Screening one application, and the small background queue that does it."""
import asyncio
import hashlib
import json
import logging
import random

from bson import ObjectId
from pydantic import BaseModel

from config import Config
from db import db, now
from evaluation.ragas_mlflow import compute_and_log_ragas
from graph.graph import get_compiled_graph
from llm_factory import AIUnavailable, ask
from retrieval.qdrant_client import index_passages
from score import chunk, redact, strip_instructions, total

logger = logging.getLogger(__name__)

_queue: asyncio.Queue[ObjectId] | None = None


# ── Criteria ────────────────────────────────────────────────────

class DraftCriterion(BaseModel):
    label: str
    must: bool
    weight: int


class DraftCriteria(BaseModel):
    criteria: list[DraftCriterion]


def draft_criteria(title: str, level: str, description: str) -> list[dict]:
    answer = ask(
        DraftCriteria,
        'You turn a job description into 5 to 8 screening criteria that a résumé can show evidence for. '
        'Each label is one specific skill or kind of experience, under 12 words. must is true only when the '
        'description clearly requires it. weight is 1 (minor), 2 (normal) or 3 (core to the job). '
        'Never use age, gender, origin, religion, family, health, photo, or the name of a school or employer. '
        'Leave out traits a résumé cannot prove, such as "team player".',
        f'Title: {title}\nLevel: {level}\n\n<description>\n{description[:Config.MAX_JOB_CHARS]}\n</description>',
    )
    return [
        {'id': f'c{i}', 'label': c.label.strip()[:200], 'must': c.must, 'weight': min(3, max(1, c.weight))}
        for i, c in enumerate(answer.criteria[:8], 1) if len(c.label.strip()) >= 3
    ]


def criteria_version(criteria: list[dict]) -> str:
    """Changes whenever the criteria do, so an old score can be marked as out of date."""
    return hashlib.sha256(json.dumps(criteria, sort_keys=True).encode()).hexdigest()[:12]


# ── One screening ───────────────────────────────────────────────

def screen(application_id: str, job: dict, name: str, resume_text: str) -> dict:
    """Run the graph. Blocking: call it from a worker thread."""
    resume, suspicious = strip_instructions(redact(resume_text, name))
    index_passages(application_id, chunk(resume))
    criteria = job['criteria']
    state = get_compiled_graph().invoke({
        'application_id': application_id,
        'job_title': job['title'],
        'criteria': criteria,
        'resume': resume,
        'queries': {c['id']: c['label'] for c in criteria},
        'pending': [c['id'] for c in criteria],
        'retries': 0,
    })
    ratings = {r['id']: r for r in state['ratings']}
    result = {
        'score': total(criteria, {i: r['rating'] for i, r in ratings.items()}),
        'summary': state['summary'],
        'criteria': [{**c, **{k: ratings[c['id']][k] for k in ('rating', 'quote', 'gap')}} for c in criteria],
        'criteriaVersion': criteria_version(criteria),
        'retries': state['retries'],
        'suspicious': suspicious,
        'model': Config.MODEL,
    }
    passages = {p['position']: p['text'] for found in state['evidence'].values() for p in found}
    return {'result': result, 'passages': [passages[n] for n in sorted(passages)]}


def _evaluate(job: dict, done: dict) -> dict:
    question = f"How well does the résumé meet these criteria for {job['title']}: " + '; '.join(
        c['label'] for c in job['criteria']) + '?'
    answer = ' '.join(
        f'{c["label"]}: the résumé says "{c["quote"]}".' for c in done['result']['criteria'] if c['quote'])
    return compute_and_log_ragas(question, answer, done['passages'], done['result']['score']) if answer else {}


async def run_one(application_id: ObjectId) -> None:
    """Claim a queued application, screen it and store the outcome."""
    application = await db().applications.find_one_and_update(
        {'_id': application_id, 'screening.status': 'queued'}, {'$set': {'screening.status': 'running'}})
    if not application:
        return  # withdrawn, deleted, or already taken
    where = {'_id': application_id}
    try:
        job = await db().jobs.find_one({'_id': application['jobId']})
        file = await db().files.find_one({'_id': application['profile']['resumeFile']['id']})
        if not job or not job['criteria'] or not file:
            raise ValueError('missing job, criteria or résumé')
        done = await asyncio.to_thread(
            screen, str(application_id), job, application['profile']['name'], file['text'])
    except Exception as e:
        logger.exception('Screening %s failed', application_id)
        message = str(e) if isinstance(e, AIUnavailable) else 'Screening did not finish. Try again in a minute.'
        await db().applications.update_one(where, {'$set': {'screening.status': 'failed', 'screening.error': message}})
        return
    await db().applications.update_one(
        where, {'$set': {'screening': {'status': 'done', 'finishedAt': now(), **done['result']}}})

    if random.random() < Config.RAGAS_SAMPLE_RATE:
        try:
            scores = await asyncio.to_thread(_evaluate, job, done)
            if scores:
                await db().applications.update_one(where, {'$set': {'screening.ragas': scores}})
        except Exception as e:
            logger.warning('RAGAS run for %s failed: %s', application_id, e)


# ── Queue ───────────────────────────────────────────────────────

async def enqueue(application_id: ObjectId) -> bool:
    """Queue an application unless it is already waiting or running."""
    changed = await db().applications.update_one(
        {'_id': application_id, 'screening.status': {'$nin': ['queued', 'running']}},
        {'$set': {'screening': {'status': 'queued'}}})
    if changed.modified_count and _queue is not None:
        _queue.put_nowait(application_id)
    return bool(changed.modified_count)


async def _worker(queue: asyncio.Queue) -> None:
    while True:
        application_id = await queue.get()
        try:
            await run_one(application_id)
        except Exception:
            logger.exception('Screening worker error on %s', application_id)
        finally:
            queue.task_done()


async def start_workers() -> list[asyncio.Task]:
    """Start the workers and pick up whatever a restart interrupted."""
    global _queue
    _queue = asyncio.Queue()
    await db().applications.update_many({'screening.status': 'running'}, {'$set': {'screening.status': 'queued'}})
    async for waiting in db().applications.find({'screening.status': 'queued'}, {'_id': 1}):
        _queue.put_nowait(waiting['_id'])
    return [asyncio.create_task(_worker(_queue)) for _ in range(Config.SCREENING_WORKERS)]
