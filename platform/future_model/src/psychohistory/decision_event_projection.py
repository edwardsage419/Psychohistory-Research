"""Local bitemporal evidence projection. Receipts are trusted by the host, never by payload flags."""
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import re

from .contracts import canonical


@dataclass(frozen=True)
class Event:
    session: str
    source: str
    object_id: str
    event_id: str
    raw_sha256: str
    generation: int
    version: int
    occurred: int
    received: int
    expires: int | None = None
    kind: str = "fact"
    withdrawn: bool = False
    dependencies: tuple[str, ...] = ()

    def __post_init__(self):
        if (not isinstance(self.dependencies, tuple)
                or not all(isinstance(x, str) and x.strip() for x in
                           (self.session, self.source, self.object_id, self.event_id, *self.dependencies))
                or not re.fullmatch("[0-9a-f]{64}", self.raw_sha256)
                or any(type(i) is not int or i < 0 for i in
                       (self.generation, self.version, self.occurred, self.received))
                or self.version == 0 or self.received < self.occurred
                or self.expires is not None and (type(self.expires) is not int or self.expires <= self.occurred)
                or self.kind not in ("fact", "hypothesis", "forecast") or type(self.withdrawn) is not bool):
            raise ValueError("Invalid evidence envelope")

    def receipt(self):
        return sha256(canonical({"schema": "local-event/1", **asdict(self)}).encode()).hexdigest()


def project(events, *, session, at, host_receipts):
    """Integer UTC ticks. One stream per source. Dependencies pin immutable event IDs."""
    if type(at) is not int or at < 0:
        raise ValueError("Invalid query time")
    streams = defaultdict(lambda: defaultdict(set))
    identities = defaultdict(set)
    for event in events:
        if (event.session != session or event.received > at or event.kind != "fact"
                or event.receipt() not in host_receipts):
            continue
        normalized = replace(event, received=event.occurred)
        identities[event.event_id].add(normalized)
        streams[event.source][event.generation, event.version].add(normalized)
    collisions = {key for key, values in identities.items() if len(values) > 1}
    conflicts, heads = [], {}
    for source, versions in streams.items():
        generation, version = max(versions)
        revoked = False
        for (g, v), values in versions.items():
            if len(values) > 1:
                conflicts.append((source, g, v))
            if g == generation and any(e.withdrawn for e in values):
                revoked = True
        latest = versions[generation, version]
        if len(latest) != 1 or revoked:
            continue
        event = next(iter(latest))
        if event.event_id not in collisions and (event.expires is None or at < event.expires):
            heads[source] = event
    # Least fixed point excludes cycles and their dependents.
    live = set()
    while more := {e.event_id for e in heads.values() if live.issuperset(e.dependencies)} - live:
        live.update(more)
    return {"schema": "local-projection/1", "at": at, "session": session, "authority": "NONE",
            "active": {k: heads[k].event_id for k in sorted(heads) if heads[k].event_id in live},
            "conflicts": sorted(conflicts), "identity_conflicts": sorted(collisions)}


def funding_snapshot(proofs, *, session, revision, generation, today):
    """Project validated current proof envelopes in civil-day ticks.

    Reception means this query's observation of the snapshot. Never backdate
    the time when the host first knew an imported receipt.
    """
    from datetime import date

    events = []
    at = today.toordinal()
    for proof in proofs:
        receipt = proof.get("ledger_receipt")
        if not receipt or proof["status"] not in {"APPLIES", "DOES_NOT_APPLY"}:
            continue
        day = date.fromisoformat(receipt["date"]).toordinal()
        if day > at:
            continue
        source = receipt["event_id"]
        events.append(Event(session, source, proof["selection"]["candidate_id"],
                            source + ":" + receipt["event_sha256"], receipt["event_sha256"],
                            generation, revision, day, at, expires=at + 1))
    return project(events, session=session, at=at, host_receipts={e.receipt() for e in events})
