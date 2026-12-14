"""Build the sharded full-text index used by the archive homepage."""

from array import array
from collections import defaultdict
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path


# Keep the number of bits and the hash in sync with shardFor() in assets/search.js.
SHARD_BITS = 12


def shard_for(gram: str) -> int:
    value = ord(gram[0]) * 0x9E3779B1
    if len(gram) == 2:
        value ^= ord(gram[1]) * 0x85EBCA77
    return (value & 0xFFFFFFFF) >> (32 - SHARD_BITS)


def deltas(positions: array) -> list[int]:
    return [positions[0], *(b - a for a, b in pairwise(positions))]


def compact_json(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


def write_search_shards(
    docs: list[dict], directory: Path
) -> tuple[dict[str, int], str]:
    """Return URL -> start offsets for the existing homepage rows and a cache key.

    Positions count Unicode code points in the lowercased text, with one unused
    position between pages. Adjacent pairs can therefore be joined exactly without
    ever matching across pages. Single-character queries only need document IDs.
    """
    directory.mkdir(parents=True, exist_ok=True)
    details = directory / "docs"
    details.mkdir(exist_ok=True)
    digest = sha256(f"pairs-v1-{SHARD_BITS}".encode())
    starts = {}
    offset = 0
    postings = defaultdict(lambda: array("I"))
    for doc_id, doc in enumerate(docs):
        url = doc["url"]
        starts[url] = offset
        text = " ".join((doc["title"], doc["excerpt"], doc["content"])).lower()
        for char in set(text):
            postings[char].append(doc_id)
        for index in range(len(text) - 1):
            postings[text[index : index + 2]].append(offset + index)
        offset += len(text) + 1
        # Load the original text for visible results or a short candidate list.
        data = compact_json({k: doc[k] for k in ("content", "excerpt", "image")})
        (details / (Path(url).stem + ".json")).write_bytes(data)
        digest.update(compact_json([url, doc["title"]]))
        digest.update(data)

    version = digest.hexdigest()[:16]
    shards = [{} for _ in range(1 << SHARD_BITS)]
    for gram, values in postings.items():
        shards[shard_for(gram)][gram] = values
    for number, shard in enumerate(shards):
        # Include empty shards so an absent word is distinguishable from a 404.
        data = {gram: deltas(shard[gram]) for gram in sorted(shard)}
        (directory / f"{number}.json").write_bytes(compact_json([version, data]))
    return starts, version
