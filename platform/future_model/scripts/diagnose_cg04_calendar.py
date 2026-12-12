"""Public UD Chinese GSD r2.17 diagnostic only. Require both the exact license and corpus."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from psychohistory.decision_consequences import _CIVIL_DATE, civil_day


def verified(folder, name, digest):
    raw = (folder / name).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected UD r2.17 file: {name}")
    return raw.decode("utf-8")


def diagnose(folder):
    verified(folder, "LICENSE.txt", "899b1804a12ebc090b96339614eede1b64b686721b650a71430b55b5235f7f79")
    corpus = verified(folder, "zh_gsd-ud-test.conllu", "ff01a3d01d62b623756396085e78bdaeefb7c2b7935a890dde5b18e92712d54f")
    sentences = []
    numerals = 0
    for line in corpus.splitlines():
        if line.startswith("# text = "):
            sentences.append(line.removeprefix("# text = "))
        elif line and not line.startswith("#"):
            fields = line.split("\t")
            numerals += fields[0].isdigit() and fields[3] == "NUM"
    spans = [re.findall(_CIVIL_DATE, text) for text in sentences]
    valid = 0
    for group in spans:
        for token in group:
            try:
                civil_day(token)
            except (ValueError, TypeError):
                continue
            valid += 1
    return {"sentences": len(sentences), "NUM": numerals, "with_dates": sum(map(bool, spans)),
            "spans": sum(map(len, spans)), "valid": valid, "event_attribution": "NOT_RUN"}


if __name__ == "__main__":
    print(json.dumps(diagnose(Path(sys.argv[1]))))
