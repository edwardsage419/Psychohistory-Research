"""CG10 derived views over trusted complete snapshots. No persistence or grant API."""
from collections import defaultdict
from dataclasses import dataclass, asdict
from hashlib import sha256
from threading import RLock

from .contracts import canonical

VERSION = "cg10/events/1"


@dataclass(frozen=True)
class Record:
    uid: str
    entity: str
    kind: str
    source: str
    generation: int
    version: int
    occurred: int | str
    known: int | str
    valid: int | str
    recorded: int | str
    branch: str = "trial"
    dependencies: tuple[str, ...] = ()
    replaces: str | None = None
    # Resource keys include owner, period and unit. A plan may consume several.
    quantities: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        if (not all((self.uid, self.entity, self.kind, self.source, self.branch))
                or self.branch == "live" and self.kind in ("proposal", "hypothesis")
                or len(dict(self.quantities)) != len(self.quantities)
                or any(not key or type(n) is not int or n < 0 for key, n in self.quantities)):
            raise ValueError("invalid event")


def select(rows, generation, branch):
    heads, ids = defaultdict(set), {}
    for e in rows:
        if e.generation != generation or e.branch != branch:
            continue
        if ids.setdefault(e.uid, e) != e:
            raise ValueError("identity collision")
        heads[e.entity].add(e)
    active = {}
    for group in heads.values():
        v = max(e.version for e in group)
        latest = [e for e in group if e.version == v]
        if len(latest) != 1 or any(e.kind in ("withdraw", "delete") for e in group):
            continue
        e = latest[0]
        seen = set()
        cursor = e
        while cursor.replaces:
            parent = ids.get(cursor.replaces)
            if parent not in group or parent.version >= cursor.version or parent in seen:
                break
            seen.add(parent)
            cursor = parent
        else:
            if len(seen) + 1 == len(group):
                active[e.uid] = e
    return active


def reference_heads(rows, generation, branch):
    """Independent forward chain check for full replay, never follows head pointers."""
    by_uid = {}
    groups = defaultdict(list)
    for row in rows:
        if (row.branch, row.generation) != (branch, generation):
            continue
        if row.uid in by_uid:
            if row != by_uid[row.uid]:
                raise ValueError("identity collision")
            continue
        by_uid[row.uid] = row
        groups[row.entity].append(row)
    heads = {}
    for chain in groups.values():
        chain.sort(key=lambda e: e.version)
        if chain[0].replaces or any(e.kind in {"delete", "withdraw"} for e in chain):
            continue
        if all(a.version < b.version and b.replaces == a.uid
               for a, b in zip(chain, chain[1:])):
            heads[chain[-1].uid] = chain[-1]
    return heads


def replay(rows, generation, branch):
    """Full reference via monotone closure and direct per-plan scans."""
    heads = reference_heads(rows, generation, branch)
    live = {}
    for _ in heads:
        for e in heads.values():
            if all(k in live for k in e.dependencies):
                live[e.uid] = e
    result = {}
    for p in live.values():
        if p.kind != "plan":
            continue
        gaps = {}
        for key, _ in p.quantities:
            caps = [dict(e.quantities)[key] for e in live.values()
                    if e.kind == "capacity" and key in dict(e.quantities)]
            spent = sum(dict(e.quantities).get(key, 0) for e in live.values() if e.kind == "plan")
            gaps[key] = spent - caps[0] if len(caps) == 1 else None
        result[p.uid] = gaps
    return result


class Subscriber:
    """One per trusted stream. Epoch and sequence come from the live host."""
    def __init__(self):
        self.lock = RLock()
        self.watermark = (-1, -1)
        self.digest = None
        self.cells = {}

    def __deepcopy__(self, memo):
        # Conversation transactions copy their snapshot before applying edits.
        with self.lock:
            clone = Subscriber()
            clone.watermark, clone.digest = self.watermark, self.digest
            clone.cells = self.cells.copy() if isinstance(self.cells, dict) else {}
            return clone

    def refresh(self, rows, generation, sequence, branch="trial"):
        with self.lock:
            rows = frozenset(rows)
            mark = generation, sequence
            digest = sha256(canonical([branch, sorted(canonical(asdict(r)) for r in rows)]).encode()).digest()
            if mark < self.watermark or mark == self.watermark and self.digest != digest:
                raise ValueError("stale or divergent snapshot")
            heads = select(rows, generation, branch)
            users, count = defaultdict(list), {}
            for e in heads.values():
                count[e.uid] = len(e.dependencies)
                for dep in e.dependencies:
                    users[dep].append(e.uid)
            todo = [k for k in heads if not count[k]]
            live, resources = {}, defaultdict(list)
            while todo:
                k = todo.pop()
                live[k] = e = heads[k]
                if e.kind in ("plan", "capacity"):
                    for key, n in e.quantities:
                        resources[key].append((e.kind, k, n))
                for child in users[k]:
                    count[child] -= 1
                    if not count[child]:
                        todo.append(child)
            updated, cells, gaps = [], {}, {}
            for key, items in resources.items():
                signature = (generation, branch, key, tuple(sorted(items)))
                cell = self.cells.get(key) if isinstance(self.cells, dict) else None
                if (type(cell) is tuple and len(cell) == 3 and cell[0] == signature
                        and (cell[1] is None or type(cell[1]) is int)
                        and cell[2] == sha256(canonical(cell[:2]).encode()).digest()):
                    value = cell[1]
                else:
                    caps = [n for op, _, n in items if op == "capacity"]
                    value = sum(n for op, _, n in items if op == "plan") - caps[0] if len(caps) == 1 else None
                    updated.append(key)
                gaps[key] = value
                cells[key] = (signature, value, sha256(canonical((signature, value)).encode()).digest())
            plans = {k: {key: gaps[key] for key, _ in e.quantities}
                     for k, e in live.items() if e.kind == "plan"}
            self.cells, self.watermark, self.digest = cells, mark, digest
            return dict(schema=VERSION, authority="NONE", active=sorted(live), plans=plans,
                        recomputed=sorted(updated), invalidated=sorted(set(heads)-set(live)))


def journal_view(events, generation):
    """Only caller-verified, still-visible journal events. Never expose consent tokens."""
    records = []
    for e in events:
        records.append(Record(str(e["id"]), e["entity"] + "/" + e["operation"],
                              e["operation"], e["source"], generation, e["id"],
                              e["observed"], e["known"], e["valid"], e["recorded"],
                              "live", tuple(map(str, e["dependencies"])),
                              str(e["revises"]) if e["revises"] else None))
    return Subscriber().refresh(records, generation, len(records), "live")


def evidence_view(events, active, generation):
    earliest = {e.event_id: e for e in sorted(events, key=lambda e: -e.received)}
    records = [Record(e.event_id, e.source, e.kind, e.raw_sha256, generation, e.version,
                      e.occurred, e.received, e.occurred, e.received,
                      "verified_snapshot", e.dependencies)
               for e in earliest.values() if e.event_id in active]
    return Subscriber().refresh(records, generation, 0, "verified_snapshot")
