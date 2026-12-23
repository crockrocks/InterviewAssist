from typing import TypedDict


class ScreeningState(TypedDict, total=False):
    application_id: str
    job_title: str
    criteria: list[dict]              # [{id, label, must, weight}]
    resume: str                       # cleaned text; quotes are checked against it
    queries: dict[str, str]           # criterion id -> search query
    pending: list[str]                # criterion ids to search for in the next retrieval
    evidence: dict[str, list[dict]]   # criterion id -> passages found so far
    weak: list[str]                   # criterion ids the grader wasn't satisfied with
    retries: int
    ratings: list[dict]               # [{id, rating, quote, gap}]
    summary: str
