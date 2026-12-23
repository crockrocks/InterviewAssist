import asyncio
import logging
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import db as database
import demo
import screening
from config import Config
from llm_factory import budget
from retrieval.embeddings import get_dense_model
from retrieval.qdrant_client import ensure_collection
from routes import applications, auth, candidates, jobs

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
logging.getLogger('httpx').setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await database.ensure_indexes()
    for name, prepare in (('Qdrant', ensure_collection), ('Embedding model', get_dense_model)):
        try:
            await asyncio.to_thread(prepare)
        except Exception as e:  # screening will report it; the rest of the app works without
            logger.warning('%s is not ready: %s', name, e)
    tasks = [*await screening.start_workers(), asyncio.create_task(demo.cleanup_forever())]
    yield
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    database.close()


app = FastAPI(title='InterviewAssist API', version='3.0.0', lifespan=lifespan,
              docs_url=None if Config.PREVIEW_LIMITS else '/api/docs', redoc_url=None,
              openapi_url=None if Config.PREVIEW_LIMITS else '/api/openapi.json')

if Config.PREVIEW_LIMITS:
    from preview_limits import PreviewLimits
    app.add_middleware(PreviewLimits)


@app.middleware('http')
async def same_site_only(request: Request, call_next):
    """Refuse changes sent from another website. SameSite cookies cover most of this; it is the second lock."""
    origin = request.headers.get('origin')
    if request.method not in ('GET', 'HEAD', 'OPTIONS') and origin:
        if urlsplit(origin).hostname != request.url.hostname:
            return JSONResponse({'detail': 'Request refused: it came from another site.'}, 403)
    response = await call_next(request)
    if request.url.path.startswith('/api/'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, error: RequestValidationError):
    """One readable sentence, plus the field it is about."""
    first = error.errors()[0]
    field = next((str(p) for p in reversed(first['loc']) if isinstance(p, str) and p != 'body'), '')
    message = first['msg'].removeprefix('Value error, ')
    return JSONResponse({'detail': f'{field}: {message}' if field else message, 'field': field}, 422)


@app.get('/api/health')
async def health():
    try:
        await database.db().command('ping')
    except Exception:
        return JSONResponse({'ok': False, 'detail': 'Database unavailable.'}, 503)
    return {'ok': True, 'ai': budget.snapshot() if Config.PREVIEW_LIMITS else None}


for module in (auth, jobs, applications, candidates):
    app.include_router(module.router)


# ── Production build of the frontend ────────────────────────────

DIST_DIR = os.getenv('DIST_DIR')
if DIST_DIR and os.path.isdir(DIST_DIR):
    app.mount('/assets', StaticFiles(directory=os.path.join(DIST_DIR, 'assets')), name='assets')

    @app.get('/{full_path:path}', include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith('api/'):
            raise HTTPException(404, 'Not found.')
        root = os.path.realpath(DIST_DIR)
        target = os.path.realpath(os.path.join(root, full_path))
        if full_path and target.startswith(root + os.sep) and os.path.isfile(target):
            return FileResponse(target)
        if '.' in full_path.rsplit('/', 1)[-1]:
            raise HTTPException(404, 'Not found.')
        return FileResponse(os.path.join(root, 'index.html'), headers={'Cache-Control': 'no-cache'})


if __name__ == '__main__':
    import uvicorn
    uvicorn.run('main:app', host='127.0.0.1', port=8000, reload=True)
