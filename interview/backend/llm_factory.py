"""The only place that talks to a language model, so every call counts towards the daily cap."""
import logging
import os
from functools import lru_cache
from typing import TypeVar

from langchain_core.callbacks import BaseCallbackHandler
from pydantic import BaseModel

from config import Config
from daily_budget import DailyBudget

T = TypeVar('T', bound=BaseModel)
logger = logging.getLogger(__name__)

budget = DailyBudget(os.path.join(Config.DATA_DIR, 'daily_budget.json'), {'llm': Config.CAP_LLM_CALLS_PER_DAY})


class AIUnavailable(Exception):
    """No answer is possible right now, and retrying won't help. The message is shown to the visitor."""


class KeyRejected(AIUnavailable):
    def __init__(self):
        super().__init__('The AI is switched off right now.')


class BudgetExceeded(AIUnavailable):
    def __init__(self):
        super().__init__("Today's AI budget for this demo is used up. It resets at midnight.")


class _CountCalls(BaseCallbackHandler):
    raise_error = True  # otherwise LangChain logs the exception and makes the call anyway

    def on_chat_model_start(self, *args, **kwargs):
        if Config.PREVIEW_LIMITS and not budget.take('llm'):
            raise BudgetExceeded()


@lru_cache
def get_llm():
    # A local model is slower and may answer one request at a time, so a call may wait its turn.
    timeout = 170 if Config.USE_LOCAL_LLM else 90
    common = dict(temperature=0, max_retries=4, timeout=timeout, callbacks=[_CountCalls()])
    if Config.USE_LOCAL_LLM:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(base_url=Config.LOCAL_LLM_URL, api_key='not-needed', model=Config.MODEL, **common)
    from langchain_groq import ChatGroq
    return ChatGroq(api_key=Config.GROQ_AI_KEY, model=Config.MODEL, **common)


def ask(schema: type[T], system: str, user: str) -> T:
    """Ask for an answer in the shape of `schema`. A malformed answer gets one more try."""
    llm = get_llm().with_structured_output(schema, method='json_schema')
    messages = [('system', system), ('human', user)]
    try:
        answer = llm.invoke(messages)
    except AIUnavailable:
        raise
    except Exception as e:
        if getattr(e, 'status_code', None) in (401, 403):
            logger.error('The model provider rejected the API key. Check GROQ_AI_KEY in .env and restart.')
            raise KeyRejected() from e
        answer = None
    if answer is None:
        answer = llm.invoke(messages)
    if answer is None:
        raise ValueError('The model returned an empty answer.')
    return answer
