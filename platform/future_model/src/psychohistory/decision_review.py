"""Read-only adapters for authenticated logs. No imported payload grants access."""
from .continuity import project
from .decision_event_projection import project as evidence


def live_projection(events, *, session, generation, at, receipts, previous=None):
    """Caller supplies the live authorization generation, never from backup."""
    eligible = [e for e in events if e.generation == generation]
    result = evidence(eligible, session=session, at=at, host_receipts=receipts)
    current = set(result["active"].values())
    result.update(version="cg09/event/1", generation=generation,
                  invalidated=sorted(set((previous or {}).values()) - current))
    from .event_graph import evidence_view
    result["dependency_view"] = evidence_view(
        [e for e in eligible if e.session == session and e.kind == "fact" and e.receipt() in receipts and e.received <= at],
        current, generation)
    return result


def history(events, *, known=None):
    """One forecast per bound identity. The latest correction replaces only its score."""
    live = project(events)
    selected = [e for e in events if e["ref"] in live and (known is None or e["known"] <= known)]
    by_ref = {}
    stream = []
    for e in selected:
        ref, op = e["ref"], e["operation"]
        if op not in ("predict","baseline","act","observe"):
            continue
        row = by_ref.setdefault(ref, {})
        parent = row.get(op)
        deps = {"act":("predict",), "observe":("predict","act")}.get(op, ())
        event = dict(entity=ref, source="confirmed_journal", operation=op,
                     id=e["revision"], observed=e["occurred"], valid=e["occurred"],
                     recorded=e["recorded"], known=e["known"], value=e["value"],
                     scope="forecast" if op in ("predict","baseline") else "reported",
                     revises=parent["id"] if parent else None,
                     dependencies=[row[d]["id"] for d in deps if d in row])
        row[op] = event
        stream.append(event)
    errors = []
    for ref, row in by_ref.items():
        if not {"predict","act","observe"} <= row.keys():
            continue
        obs = row["observe"]
        err = obs["value"] - row["predict"]["value"]
        base = abs(obs["value"] - row["baseline"]["value"]) if "baseline" in row else None
        errors.append(dict(entity=ref, revision=obs["id"], error=err, absolute=abs(err),
                           baseline_absolute=base, counterfactual=None))
    errors.sort(key=lambda r:r["revision"])
    paired = [r for r in errors if r["baseline_absolute"] is not None]
    gain = 0
    trajectory = []
    for i, item in enumerate(paired, 1):
        gain += item["baseline_absolute"] - item["absolute"]
        trajectory.append(dict(revision=item["revision"], cumulative_gain=gain, pairs=i))
    return dict(version="cg09/event/1", trajectory=trajectory, events=stream, rolling=errors,
                forecasts=sum("predict" in row for row in by_ref.values()),
                chosen=sum("act" in row for row in by_ref.values()),
                observed=len(errors), paired=len(paired),
                paired_gain=sum(r["baseline_absolute"]-r["absolute"] for r in paired),
                automatic_update=False, authority="NONE")
