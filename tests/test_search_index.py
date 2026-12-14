import json
import tempfile
import unittest
from itertools import accumulate
from pathlib import Path
from unittest.mock import patch

import search_index


@patch.object(search_index, "SHARD_BITS", 3)
class TestSearchIndex(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.docs = [
            {
                "url": "./5.html",
                "title": "AaA",
                "excerpt": "",
                "content": "😀学习A",
                "image": "",
            },
            {
                "url": "./22.html",
                "title": "学习",
                "excerpt": "B",
                "content": "AnKI",
                "image": "cover",
            },
        ]

    def postings(self, gram):
        key = search_index.shard_for(gram)
        revision, data = json.loads((self.base / f"{key}.json").read_text())
        self.assertEqual(revision, self.revision)
        return list(accumulate(data.get(gram, [])))

    def test_unicode_offsets_repetitions_and_page_boundaries(self):
        starts, self.revision = search_index.write_search_shards(self.docs, self.base)
        # Each UTF-32 code point counts once, including the emoji. The gap
        # ensures that an exact phrase can't span two articles.
        self.assertEqual(starts, {"./5.html": 0, "./22.html": 10})
        self.assertEqual(self.postings("aa"), [0, 1])
        self.assertEqual(self.postings("😀学"), [5])
        self.assertEqual(self.postings("学习"), [6, 10])
        self.assertEqual(self.postings("学"), [0, 1])
        self.assertEqual(self.postings("a"), [0, 1])
        self.assertEqual(self.postings("ki"), [17])
        self.assertEqual(self.postings("a学"), [])
        self.assertEqual(self.postings("绿"), [])
        self.assertEqual(len(list(self.base.glob("*.json"))), 8)
        self.assertEqual(
            json.loads((self.base / "docs/22.json").read_text()),
            {"content": "AnKI", "excerpt": "B", "image": "cover"},
        )

    def test_version_changes_when_offsets_or_source_data_change(self):
        def build():
            return search_index.write_search_shards(self.docs, self.base)[1]

        version = build()
        self.assertEqual(version, build())
        self.docs.reverse()
        self.assertNotEqual(version, build())
        self.docs.reverse()
        self.docs[1]["content"] = "anki"
        self.assertNotEqual(version, build())

    def test_colliding_keys_have_distinct_lists(self):
        _, self.revision = search_index.write_search_shards(self.docs, self.base)
        # Exercise real hash collisions by using only eight shards.
        for path in self.base.glob("*.json"):
            _, data = json.loads(path.read_text())
            for gram in data:
                self.assertEqual(path.stem, str(search_index.shard_for(gram)))
            if len(data) > 1 and len(set(tuple(x) for x in data.values())) > 1:
                return
        self.fail("Test fixture lacks distinct posting lists in a shared shard")
