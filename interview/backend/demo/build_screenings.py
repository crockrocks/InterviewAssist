"""Screen the demo résumés with the real model and save the results for new sandboxes.

Run from the backend folder after changing seed.py or the prompts (needs Qdrant and a Groq key):
    python -m demo.build_screenings            # everyone
    python -m demo.build_screenings meera leon # only these people
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import demo
from config import Config
from demo.seed import APPLICATIONS, JOBS, PEOPLE, UNSCREENED
from screening import screen


def one(pair: tuple[str, str]) -> tuple[str, dict]:
    job, key = pair
    done = screen(f'seed-{job}-{key}', {'title': JOBS[job]['title'], 'criteria': demo.job_criteria(job)},
                  PEOPLE[key]['name'], demo.resume(key)[1])['result']
    print(f'{job}/{key:8} {done["score"]:3}  {[c["rating"] for c in done["criteria"]]} '
          f'retries={done["retries"]} flagged={done["suspicious"]}', flush=True)
    return f'{job}/{key}', done


def main(only: list[str]):
    pairs = [(job, key) for job, key, *_ in APPLICATIONS if (job, key) != UNSCREENED and (not only or key in only)]
    saved = json.loads(demo.SCREENINGS.read_text(encoding='utf-8')) if only and demo.SCREENINGS.exists() else {}
    with ThreadPoolExecutor(Config.SCREENING_WORKERS) as pool:
        saved.update(pool.map(one, pairs))
    demo.SCREENINGS.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:])
