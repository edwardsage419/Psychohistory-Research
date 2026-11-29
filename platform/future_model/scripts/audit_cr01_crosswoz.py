"""Audit pinned CrossWOZ train/public validation aggregates without exporting dialogue text."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from unicodedata import normalize
from zipfile import ZipFile

HASHES = {
    "train.json.zip": "b81f6a0845011bb4593d21dd58e2d76af4dd5d52e300ecc68cb8dee17ccc3cf8",
    "val.json.zip": "b2b717990f6f0a1c98daaf5dc465e61d42f7de69c0d31e88e674275b1f34c94c",
    "LICENSE": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
}
SLOTS = {"人均消费", "游玩时间", "门票", "价格", "评分"}


def canonical(text):
    return "".join(normalize("NFKC", text).split())


def audit(directory, split):
    with ZipFile(directory / f"{split}.json.zip") as archive:
        dialogues = json.loads(archive.read(f"{split}.json"))
    slots, user_text, transcripts = defaultdict(Counter), set(), set()
    user_turns = 0
    for dialogue in dialogues.values():
        messages = dialogue["messages"]
        transcripts.add(tuple((turn["role"], canonical(turn["content"])) for turn in messages))
        for turn in messages:
            if turn["role"] != "usr":
                continue
            user_turns += 1
            text = canonical(turn["content"])
            user_text.add(text)
            for intent, _, slot, value in turn["dialog_act"]:
                if intent == "Inform" and slot in SLOTS:
                    slots[slot]["annotations"] += 1
                    surface = canonical(value) if isinstance(value, str) else ""
                    slots[slot]["unique_literal_hits"] += bool(surface and text.count(surface) == 1)
    return ({"dialogues": len(dialogues), "unique_transcripts": len(transcripts), "user_turns": user_turns,
             "unique_user_texts": len(user_text),
             "slots": {key: dict(slots[key]) for key in sorted(slots)}}, transcripts, user_text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if any(sha256((args.directory / file).read_bytes()).hexdigest() != digest for file, digest in HASHES.items()):
        raise ValueError("Unexpected source bytes")
    train, train_dialogues, train_turns = audit(args.directory, "train")
    val, val_dialogues, val_turns = audit(args.directory, "val")
    print(json.dumps({"files_sha256": HASHES, "train": train, "public_validation": val,
                      "cross_split_identical_transcripts": len(train_dialogues & val_dialogues),
                      "cross_split_identical_user_texts": len(train_turns & val_turns)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
