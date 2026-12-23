import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017')
    DB_NAME = os.environ.get('DB_NAME', 'interviewassist')
    DATA_DIR = os.environ.get('DATA_DIR', 'data')

    # Sessions
    COOKIE_PATH = os.environ.get('COOKIE_PATH', '/')
    # Browsers share cookies between ports, so a copy on another path of the same host needs its own name.
    COOKIE_NAME = 'ia_session' + COOKIE_PATH.rstrip('/').replace('/', '_')
    SESSION_DAYS = 14
    DEMO_HOURS = 24

    # LLM: Groq, or a local OpenAI-compatible server such as llama.cpp
    GROQ_AI_KEY = os.environ.get('GROQ_AI_KEY')
    GROQ_MODEL = os.environ.get('GROQ_MODEL', 'openai/gpt-oss-20b')
    USE_LOCAL_LLM = os.environ.get('USE_LOCAL_LLM', 'false').lower() == 'true'
    LOCAL_LLM_URL = os.environ.get('LOCAL_LLM_URL', 'http://localhost:8080/v1')
    LOCAL_LLM_MODEL = os.environ.get('LOCAL_LLM_MODEL', 'local')
    MODEL = LOCAL_LLM_MODEL if USE_LOCAL_LLM else GROQ_MODEL

    # Public preview: per-IP limits and a daily cap on model calls
    PREVIEW_LIMITS = os.environ.get('PREVIEW_LIMITS') == '1'
    CAP_LLM_CALLS_PER_DAY = int(os.environ.get('CAP_LLM_CALLS_PER_DAY', '200'))

    # Retrieval
    QDRANT_HOST = os.environ.get('QDRANT_HOST', 'localhost')
    QDRANT_PORT = int(os.environ.get('QDRANT_PORT', '6333'))
    QDRANT_COLLECTION = 'resume_chunks'
    EMBEDDING_MODEL = 'BAAI/bge-small-en-v1.5'
    DENSE_VECTOR_SIZE = 384
    CHUNK_CHARS = 400
    PASSAGES_PER_CRITERION = 4
    MAX_RETRIEVAL_RETRIES = 2

    # Screening
    SCREENING_WORKERS = 2
    MAX_JOB_CHARS = 8000
    MAX_RESUME_CHARS = 20000

    # Uploads
    MAX_RESUME_BYTES = 5 * 1024 * 1024
    MAX_RESUME_PAGES = 15

    # Evaluation: share of screenings that also get a RAGAS run
    RAGAS_SAMPLE_RATE = float(os.environ.get('RAGAS_SAMPLE_RATE', '0.2'))
    MLFLOW_TRACKING_URI = os.environ.get('MLFLOW_TRACKING_URI', 'http://localhost:5001')
    MLFLOW_EXPERIMENT_NAME = 'interview_assist_screening'
