import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from on_this_day import (
    build_on_this_day_data,
    generate_on_this_day,
    render_on_this_day_html,
)


def utc_ts(year: int, month: int, day: int, hour: int, minute: int = 0) -> int:
    return int(datetime(year, month, day, hour, minute, tzinfo=timezone.utc).timestamp())


class TestOnThisDay(unittest.TestCase):
    def test_utc_plus_8_day_boundary_and_leap_day(self) -> None:
        articles = [
            {
                "file_stem": "1001",
                "title": "Cross-midnight UTC article",
                "author": {"name": "Thoughts Memo"},
                "column": {"title": "测试专栏"},
                # 2023-12-10 16:30 UTC == 2023-12-11 00:30 UTC+08:00
                "created": utc_ts(2023, 12, 10, 16, 30),
                # Same CST date -> updated_date should be omitted
                "updated": utc_ts(2023, 12, 11, 2, 0),
                "voteup_count": 42,
                "favorite_count": 10,
            },
            {
                "file_stem": "1002",
                "title": "Leap day article",
                "author": {"name": "Jarrett Ye"},
                # 2024-02-29 04:00 UTC == 2024-02-29 12:00 UTC+08:00
                "created": utc_ts(2024, 2, 29, 4, 0),
                # Later CST date -> updated_date should be present
                "updated": utc_ts(2024, 3, 1, 5, 0),
                "voteup_count": 7,
                "favorite_count": 3,
            },
        ]
        answers = [
            {
                "file_stem": "2001",
                "question": {"id": 999, "title": "Locked & censored question"},
                "author": {"name": "Thoughts Memo"},
                # 2025-12-11 01:02 UTC == 2025-12-11 09:02 UTC+08:00
                "created_time": utc_ts(2025, 12, 11, 1, 2),
                "updated_time": utc_ts(2025, 12, 11, 1, 2),
                "voteup_count": 100,
                "favorite_count": None,
            }
        ]

        result = build_on_this_day_data(
            articles=articles,
            answers=answers,
            censorship_data={"/answer/2001": True},
            restorations_data={"/p/1001": {"label": "restored-v1"}},
            locked_questions={"999"},
        )

        self.assertEqual(result["timezone"], "+08:00")
        self.assertEqual(result["total_count"], 3)
        self.assertEqual(list(result["days"].keys()), ["02-29", "12-11"])

        dec11 = result["days"]["12-11"]
        self.assertEqual(len(dec11), 2)
        # Sorted newest year first
        self.assertEqual(dec11[0]["id"], "2001")
        self.assertEqual(dec11[0]["type"], "answer")
        self.assertEqual(dec11[0]["year"], 2025)
        self.assertEqual(dec11[0]["time"], "09:02")
        self.assertTrue(dec11[0]["locked"])
        self.assertTrue(dec11[0]["censored"])
        self.assertNotIn("updated_date", dec11[0])
        self.assertEqual(
            dec11[0]["zhihu_url"], "https://www.zhihu.com/question/999/answer/2001"
        )

        self.assertEqual(dec11[1]["id"], "1001")
        self.assertEqual(dec11[1]["type"], "article")
        self.assertEqual(dec11[1]["year"], 2023)
        self.assertEqual(dec11[1]["time"], "00:30")
        self.assertEqual(dec11[1]["column"], "测试专栏")
        self.assertEqual(dec11[1]["restored_label"], "restored-v1")
        self.assertNotIn("updated_date", dec11[1])
        self.assertNotIn("censored", dec11[1])

        feb29 = result["days"]["02-29"]
        self.assertEqual(len(feb29), 1)
        self.assertEqual(feb29[0]["updated_date"], "2024-03-01")
        self.assertNotIn("column", feb29[0])

    def test_generate_on_this_day_writes_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            data = generate_on_this_day(
                articles=[
                    {
                        "file_stem": "12345",
                        "title": "Sample",
                        "author": {"name": "Thoughts Memo"},
                        "created": utc_ts(2022, 6, 1, 4, 0),
                        "updated": utc_ts(2022, 6, 1, 4, 0),
                        "voteup_count": 1,
                        "favorite_count": 2,
                    }
                ],
                answers=[],
                censorship_data={},
                restorations_data={},
                locked_questions=set(),
                output_dir=out_dir,
            )
            self.assertEqual(data["total_count"], 1)

            json_file = out_dir / "on-this-day-data.json"
            html_file = out_dir / "on-this-day.html"
            self.assertTrue(json_file.exists())
            self.assertTrue(html_file.exists())

            loaded = json.loads(json_file.read_text(encoding="utf-8"))
            self.assertIn("06-01", loaded["days"])

            html = html_file.read_text(encoding="utf-8")
            self.assertIn("历史上的今天", html)
            self.assertIn("on-this-day-data.json", html)
            self.assertIn("./index.html", html)

    def test_render_html_contains_expected_controls(self) -> None:
        html = render_on_this_day_html("https://example.com/archive")
        self.assertIn("https://example.com/archive/on-this-day.html", html)
        for element_id in (
            "month-select",
            "day-select",
            "prev-day-btn",
            "next-day-btn",
            "today-btn",
            "random-day-btn",
            "type-filters",
            "author-filters",
            "sort-select",
        ):
            self.assertIn(f'id="{element_id}"', html)


if __name__ == "__main__":
    unittest.main()
