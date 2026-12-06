from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from threading import Event

import pytest


SOURCE_ID = "ecb-eur-usd-reference-rate"
URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
TODAY = datetime(2026, 11, 29, 12, tzinfo=UTC)
XML = b'''<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
  <gesmes:subject>Reference rates</gesmes:subject>
  <gesmes:Sender><gesmes:name>European Central Bank</gesmes:name></gesmes:Sender>
  <Cube><Cube time="2026-11-27"><Cube currency="USD" rate="1.2345"/>
    <Cube currency="JPY" rate="160.00"/></Cube></Cube>
</gesmes:Envelope>'''


def test_explicit_refresh_projects_only_fixed_reference_and_persists_auditable_bytes(tmp_path, monkeypatch):
    from psychohistory import decision_public_facts as facts

    outgoing = []

    def remote(url):
        outgoing.append(url)
        return XML

    monkeypatch.setattr(facts, "_read_ecb_xml", remote)
    path = tmp_path / "public-facts.sqlite"
    service = facts.PublicFactService(path, clock=lambda: TODAY)
    assert service.status()["sources"][0]["id"] == SOURCE_ID
    assert not service.status()["egress_allowed"]
    assert service.cached(SOURCE_ID)["status"] == "OFFLINE_UNAVAILABLE"
    assert service.refresh(SOURCE_ID, allow_network=1)["status"] == "NETWORK_DISABLED"
    assert service.refresh("private text", allow_network=True)["status"] == "SOURCE_NOT_ALLOWED"
    assert outgoing == []
    assert not path.exists()

    accepted = service.refresh(SOURCE_ID, allow_network=True)
    assert outgoing == [URL]
    assert accepted["status"] == "QUARANTINED"
    assert accepted["authority"] == "NONE"
    assert accepted["source"]["publisher"] == "European Central Bank"
    assert accepted["source"]["usage"] == "INFORMATION_ONLY"
    assert accepted["observation"] == {"value": "1.2345", "unit": "USD per EUR", "observed_on": "2026-11-27"}
    assert accepted["audit"]["document_sha256"] == sha256(XML).hexdigest()
    assert accepted["audit"]["retrieved_at"] == TODAY.isoformat()
    assert service.refresh(SOURCE_ID, allow_network=True)["audit"]["revision"] == accepted["audit"]["revision"]

    restarted = facts.PublicFactService(path, clock=lambda: datetime(2026, 12, 10, tzinfo=UTC))
    cached = restarted.cached(SOURCE_ID)
    assert cached["availability"] == "CACHED_OFFLINE"
    assert cached["freshness"] == "STALE"
    assert cached["audit"]["document_sha256"] == accepted["audit"]["document_sha256"]
    assert outgoing == [URL, URL]


@pytest.mark.parametrize("payload, status", [
    (XML.replace(b'currency="JPY"', b'currency="USD"'), "REJECTED_PAYLOAD"),
    (XML.replace(b'currency="JPY"', b'currency="JPY" execute="send personal data"'), "REJECTED_PAYLOAD"),
    (XML.replace(b'1.2345', b'99oops'), "REJECTED_PAYLOAD"),
    (XML.replace(b'1.2345', b'0.00'), "REJECTED_PAYLOAD"),
    (XML.replace(b'2026-11-27', b'2026-12-01'), "REJECTED_PAYLOAD"),
    (XML.replace(b'2026-11-27', b'2026-11-26'), "OLDER_OBSERVATION"),
    (XML.replace(b'<gesmes:Envelope', b'<!DOCTYPE Envelope SYSTEM "file:///etc/passwd"><gesmes:Envelope'),
     "REJECTED_PAYLOAD"),
    (XML + b' ' * 20_000, "REJECTED_PAYLOAD"),
])
def test_invalid_increment_is_audited_without_replacing_prior_public_bytes(tmp_path, monkeypatch, payload, status):
    from psychohistory import decision_public_facts as facts

    responses = iter((XML, payload))
    monkeypatch.setattr(facts, "_read_ecb_xml", lambda _: next(responses))
    service = facts.PublicFactService(tmp_path / "facts.sqlite", clock=lambda: TODAY)
    service.refresh(SOURCE_ID, allow_network=True)
    assert service.refresh(SOURCE_ID, allow_network=True)["status"] == status
    current = service.cached(SOURCE_ID)
    assert current["observation"]["value"] == "1.2345"
    assert current["audit"]["last_refresh"] == status
    assert current["audit"]["revision"] == 1


def test_same_value_different_publisher_document_changes_audit_identity(tmp_path, monkeypatch):
    from psychohistory import decision_public_facts as facts

    updated = XML.replace(b'160.00', b'160.01')
    responses = iter((XML, updated))
    monkeypatch.setattr(facts, "_read_ecb_xml", lambda _: next(responses))
    service = facts.PublicFactService(tmp_path / "facts.sqlite", clock=lambda: TODAY)
    first = service.refresh(SOURCE_ID, allow_network=True)
    second = service.refresh(SOURCE_ID, allow_network=True)
    assert first["observation"] == second["observation"]
    assert first["audit"]["revision"] != second["audit"]["revision"]
    assert second["audit"]["document_sha256"] == sha256(updated).hexdigest()


def test_withdrawal_from_another_service_invalidates_an_in_flight_request(tmp_path, monkeypatch):
    from psychohistory import decision_public_facts as facts

    started, finish = Event(), Event()

    def remote(_):
        started.set()
        assert finish.wait(5)
        return XML

    monkeypatch.setattr(facts, "_read_ecb_xml", remote)
    path = tmp_path / "facts.sqlite"
    service = facts.PublicFactService(path, clock=lambda: TODAY)
    other = facts.PublicFactService(path, clock=lambda: TODAY)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(service.refresh, SOURCE_ID, allow_network=True)
        try:
            assert started.wait(5)
            assert other.withdraw(SOURCE_ID)["status"] == "CONFIRMATION_REQUIRED"
            assert other.withdraw(SOURCE_ID, confirmed=True)["status"] == "WITHDRAWN"
        finally:
            finish.set()
        assert pending.result(timeout=5)["status"] == "SOURCE_CHANGED"
    assert service.cached(SOURCE_ID)["status"] == "OFFLINE_UNAVAILABLE"


def test_failed_refresh_labels_previous_observation_as_cached(tmp_path, monkeypatch):
    from psychohistory import decision_public_facts as facts

    responses = iter((XML, TimeoutError()))

    def remote(_):
        item = next(responses)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(facts, "_read_ecb_xml", remote)
    service = facts.PublicFactService(tmp_path / "facts.sqlite", clock=lambda: TODAY)
    service.refresh(SOURCE_ID, allow_network=True)
    result = service.refresh(SOURCE_ID, allow_network=True)
    assert result["status"] == "QUARANTINED"
    assert result["availability"] == "CACHED_OFFLINE"
    assert result["audit"]["last_refresh"] == "NETWORK_UNAVAILABLE"


def test_qualified_domain_keeps_unknown_slots_and_rejects_same_value_new_version():
    from psychohistory.decision_knowledge_updates import ParameterScope, PublicFactCache, PublicFactSource

    first = PublicFactSource("source-a", "https://example.invalid/a", "Fixture A", "1", "Fixture", "USD", 3)
    second = PublicFactSource("source-b", "https://example.invalid/b", "Fixture B", "1", "Fixture", "USD", 3)
    scope_a = ParameterScope("required fee", "cost", "USD", "day 2", "world-a", "temporary_analysis")
    scope_b = ParameterScope("required fee", "cost", "USD", "day 2", "world-b", "temporary_analysis")
    as_of = date(2026, 11, 29)
    raw = b'{"observed_on":"2026-11-29","value":"10.01"}'
    cache = PublicFactCache((first, second))
    for source in (first, second):
        cache.stage(source.id, source.url, raw, as_of=as_of)
    ticket_a = cache.qualify(first.id, scope_a, epoch="scope-1", verify=lambda *_: True, as_of=as_of)
    ticket_b = cache.qualify(second.id, scope_b, epoch="scope-1", verify=lambda *_: True, as_of=as_of)
    partial = cache.snapshot({"b": (None, scope_b), "a": (ticket_a, scope_a)}, epoch="scope-1", as_of=as_of)
    assert tuple(slot for slot, _ in partial.parameters) == ("a", "b")
    assert partial.parameters[0][1].value == Decimal("10.01")
    assert partial.parameters[1][1] is None

    domain = cache.snapshot({"a": (ticket_a, scope_a), "b": (ticket_b, scope_b)}, epoch="scope-1", as_of=as_of)
    assert domain.receipt_sha256 != partial.receipt_sha256
    assert cache.publish(domain, lambda: "published", as_of=as_of) == "published"

    cache.set_source(PublicFactSource(second.id, second.url, second.publisher, "2", second.licence, second.unit, 3))
    cache.stage(second.id, second.url, raw, as_of=as_of)
    assert cache.publish(domain, lambda: pytest.fail("published a stale snapshot"), as_of=as_of) is None
    replacement = cache.qualify(second.id, scope_b, epoch="scope-1", verify=lambda *_: True, as_of=as_of)
    revised = cache.snapshot({"a": (ticket_a, scope_a), "b": (replacement, scope_b)}, epoch="scope-1", as_of=as_of)
    assert tuple(x.value for _, x in revised.parameters) == (Decimal("10.01"), Decimal("10.01"))
    assert revised.receipt_sha256 != domain.receipt_sha256
    assert cache.publish(revised, lambda: pytest.fail("published at another audit date"),
                         as_of=date(2026, 11, 30)) is None
    cache.revoke(ticket_a)
    assert cache.publish(revised, lambda: pytest.fail("published after ticket revocation"), as_of=as_of) is None
