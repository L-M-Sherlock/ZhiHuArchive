import argparse
import json
from pathlib import Path

import requests

from radar import _USER_AGENT, get_cookie


LOCKS_PATH = Path(__file__).with_name("question_locks.json")
CONTROL_URL = "https://api.zhihu.com/content/publish/control/v2"
LOCK_MESSAGE = "当前问题暂不支持新增和更新回答"


def check_lock(question_id: str, cookie: str) -> bool:
    response = requests.get(
        CONTROL_URL,
        params={"scene": "answer", "questionToken": question_id},
        headers={
            "Cookie": cookie,
            "User-Agent": _USER_AGENT,
            "Referer": f"https://www.zhihu.com/question/{question_id}",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    write = (payload.get("data") or {}).get("write") or {}
    message = write.get("msg")
    instruction = write.get("instruction")
    if payload.get("code") == 0:
        if instruction is True and message == LOCK_MESSAGE:
            return True
        if instruction is False and message == "":
            return False
    raise ValueError(f"Question {question_id}: unrecognized write permission")


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Zhihu question write restrictions.")
    parser.add_argument("question_ids", nargs="+")
    parser.add_argument("--cookie-key", choices=("COOKIE_A", "COOKIE_B"), default="COOKIE_B")
    args = parser.parse_args()
    if any(not qid.isascii() or not qid.isdecimal() for qid in args.question_ids):
        parser.error("question IDs must be numeric")

    cookie = get_cookie(args.cookie_key)
    locked = set(json.loads(LOCKS_PATH.read_text(encoding="utf-8")))
    for question_id in dict.fromkeys(args.question_ids):
        if check_lock(question_id, cookie):
            locked.add(question_id)
            print(f"{question_id}: locked")
        else:
            locked.discard(question_id)
            print(f"{question_id}: no question write restriction reported")

    temporary = LOCKS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(sorted(locked, key=int), indent=2) + "\n", encoding="utf-8")
    temporary.replace(LOCKS_PATH)


if __name__ == "__main__":
    main()
