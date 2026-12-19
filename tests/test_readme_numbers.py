"""Fails if any headline number in README.md differs from results/summary.json written by the code."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_readme_matches_results():
    head = json.load(open(os.path.join(ROOT, "results", "summary.json")))["headline"]
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    blocks = re.findall(r"<!-- numbers:start -->(.*?)<!-- numbers:end -->", readme, re.S)
    assert blocks, "no numbers block in README"
    found = {}
    for b in blocks:
        for k, v in re.findall(r"`([a-z_]+)=([0-9.]+)`", b):
            found[k] = v
    assert found, "no tagged numbers in README"
    for k, v in found.items():
        assert k in head, f"{k} not in summary.json headline"
        assert float(v) == float(head[k]), f"{k}: README {v} vs results {head[k]}"


def test_headline_prose_numbers_are_tagged():
    """Every number in the Headline section must also appear as a tagged value somewhere in the README."""
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    sec = re.search(r"## Headline\n(.*?)\n## ", readme, re.S).group(1)
    tagged = set(v for _, v in re.findall(r"`([a-z_]+)=([0-9.]+)`", readme))
    prose = re.sub(r"`[^`]*`", "", sec)
    prose = re.sub(r"\[[^\]]*\]\([^)]*\)", "", prose)
    nums = set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])", prose)) - {"1", "2", "10"}
    missing = sorted(n for n in nums if n not in tagged)
    assert not missing, f"untagged numbers in Headline prose: {missing}"
