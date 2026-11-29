"""Measure conservative source spans and fixed candidate recovery on CrossWOZ."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from audit_cr01_crosswoz import HASHES, canonical
from psychohistory.decision_sequence_language import load_sequence, _quantity_span

DIGEST = "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5"
MODEL = Path(__file__).resolve().parents[1] / "models/v15_sequence_zh.json"
NUM = r"(?:[0-9０-９]+(?:[.．][0-9０-９]+)?|[零〇一二两三四五六七八九十百千万]+)"
BOUNDARY = frozenset("0123456789０１２３４５６７８９零〇一二两三四五六七八九十百千万.．")
MONEY = re.compile(NUM + r"\s*(?:元|块钱|块)")
TIME = re.compile(NUM + r"\s*(?:分钟|小时|天)")
SLOTS = {"人均消费": MONEY, "价格": MONEY, "门票": MONEY, "游玩时间": TIME}


def source_span(text, value, pattern):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        return None
    start = text.find(value)
    if start < 0 or text.find(value, start + 1) >= 0:
        return None
    end = start + len(value)
    if (start > 0 and text[start - 1] in BOUNDARY) or (end < len(text) and text[end] in BOUNDARY):
        return None
    return start, end


def load_dialogues(directory, split):
    with ZipFile(directory / f"{split}.json.zip") as archive:
        return json.loads(archive.read(f"{split}.json"))


def user_texts(dialogues):
    return {canonical(turn["content"]) for item in dialogues.values()
            for turn in item["messages"] if turn["role"] == "usr"}


def audit(dialogues, excluded, model):
    counts, groups, seen = defaultdict(Counter), set(), set()
    for identity, item in dialogues.items():
        for turn in item["messages"]:
            if turn["role"] != "usr":
                continue
            text = turn["content"]
            normalized = canonical(text)
            fixed = None
            for intent, _, slot, value in turn["dialog_act"]:
                if intent != "Inform" or slot not in SLOTS:
                    continue
                row = counts[slot]
                row["annotations"] += 1
                if normalized in excluded:
                    row["excluded_shared_text"] += 1
                    continue
                span = source_span(text, value, SLOTS[slot])
                if span is None:
                    continue
                row["grounded_annotations"] += 1
                key = (normalized, slot, canonical(value))
                if key in seen:
                    continue
                seen.add(key)
                groups.add(identity)
                row["deduplicated_spans"] += 1
                if model is not None:
                    if fixed is None:
                        fixed = {_quantity_span(entry) for entry in model.hybrid_readings(text)}
                    row["v15_exact_span"] += span in fixed
    return {"dialogue_groups": len(groups), "slots": {key: dict(counts[key]) for key in sorted(counts)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if any(sha256((args.directory / file).read_bytes()).hexdigest() != digest for file, digest in HASHES.items()):
        raise ValueError("Unexpected source bytes")
    train = load_dialogues(args.directory, "train")
    val = load_dialogues(args.directory, "val")
    shared = user_texts(train) & user_texts(val)
    model = load_sequence(MODEL.read_bytes(), DIGEST)
    print(json.dumps({"fixed_model_sha256": DIGEST, "shared_user_texts_excluded": len(shared),
                      "train": audit(train, shared, None), "public_validation": audit(val, shared, model)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
