import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import requests
from tqdm import tqdm


LOCKS_PATH = Path(__file__).with_name("question_locks.json")
CONTROL_URL = "https://api.zhihu.com/content/publish/control/v2"
LOCK_MESSAGE = "当前问题暂不支持新增和更新回答"


def check_lock(question_id: str, cookie: str) -> bool:
    response = requests.get(
        CONTROL_URL,
        params={"scene": "answer", "questionToken": question_id},
        headers={
            "Cookie": cookie,
            "User-Agent": "Mozilla/5.0",
            "Referer": f"https://www.zhihu.com/question/{question_id}",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    data = payload.get("data") if isinstance(payload, dict) else None
    write = data.get("write") if isinstance(data, dict) else None
    if isinstance(write, dict) and payload.get("code") == 0:
        message = write.get("msg")
        instruction = write.get("instruction")
        if instruction is True and message == LOCK_MESSAGE:
            return True
        if instruction is False and message == "":
            return False
    raise ValueError(f"Question {question_id}: unrecognized write permission")


def save_lock_results(results: dict[str, bool]) -> None:
    locked = set(json.loads(LOCKS_PATH.read_text(encoding="utf-8")))
    locked.difference_update(results)
    locked.update(question_id for question_id, is_locked in results.items() if is_locked)
    temporary = LOCKS_PATH.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(sorted(locked, key=int), indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(LOCKS_PATH)


def check_archived_questions(cookie: str) -> None:
    question_ids = set()
    for path in Path("answer").glob("*.json"):
        answer = json.loads(path.read_text(encoding="utf-8"))
        question_id = str(answer["question"]["id"])
        if not question_id.isascii() or not question_id.isdecimal():
            raise ValueError(f"{path}: invalid question ID")
        question_ids.add(question_id)

    confirmed = {}
    unknown = []
    pending = iter(sorted(question_ids, key=int))
    with (
        ThreadPoolExecutor(max_workers=4) as pool,
        tqdm(total=len(question_ids), desc="Checking question locks") as progress,
    ):
        while batch := list(islice(pending, 4)):
            futures = {qid: pool.submit(check_lock, qid, cookie) for qid in batch}
            for question_id, future in futures.items():
                try:
                    confirmed[question_id] = future.result()
                except requests.HTTPError as error:
                    status = error.response.status_code
                    if status in (401, 403, 429):
                        raise RuntimeError(
                            f"Question lock scan stopped at {question_id} (HTTP {status})"
                        ) from None
                    unknown.append(question_id)
                except (requests.RequestException, ValueError):
                    unknown.append(question_id)
                progress.update()
            time.sleep(0.4)

    save_lock_results(confirmed)
    locked_count = sum(confirmed.values())
    print(
        f"Question locks: {locked_count} locked, "
        f"{len(confirmed) - locked_count} unrestricted, {len(unknown)} unknown"
    )
    if unknown:
        print("Previous status retained for question IDs: " + ", ".join(unknown))


def main() -> None:
    from radar import get_cookie

    parser = argparse.ArgumentParser(description="Check Zhihu question write restrictions.")
    parser.add_argument("question_ids", nargs="+")
    parser.add_argument("--cookie-key", choices=("COOKIE_A", "COOKIE_B"), default="COOKIE_B")
    args = parser.parse_args()
    if any(not qid.isascii() or not qid.isdecimal() for qid in args.question_ids):
        parser.error("question IDs must be numeric")

    cookie = get_cookie(args.cookie_key)
    results = {}
    for question_id in dict.fromkeys(args.question_ids):
        is_locked = check_lock(question_id, cookie)
        results[question_id] = is_locked
        if is_locked:
            print(f"{question_id}: locked")
        else:
            print(f"{question_id}: no question write restriction reported")
    save_lock_results(results)


if __name__ == "__main__":
    main()
