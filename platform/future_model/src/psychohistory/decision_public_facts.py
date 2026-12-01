"""Opt-in ECB public reference feed and a bounded, local review cache."""
from contextlib import closing, contextmanager, nullcontext
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from http.client import HTTPException
import json
import re
import sqlite3
from threading import RLock
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4
from xml.etree import ElementTree

from .decision_knowledge_updates import ExternalFactQuarantine, ISO_DATE, PublicFactSource, _NoRedirects
from .storage import checked_path


VERSION = "public-reference-feed@1.0.0"
MAX_DOCUMENT_BYTES = 16 * 1024
SOURCE = PublicFactSource(
    id="ecb-eur-usd-reference-rate",
    url="https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml",
    publisher="European Central Bank",
    version="eurofxref-daily-xml@1",
    licence="ECB website terms: free reuse with accurate reproduction and source attribution",
    unit="USD per EUR",
    max_age_days=5,
)
REFERENCE_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
LICENCE_PAGE = "https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html"
_GESMES = "{http://www.gesmes.org/xml/2002-08-01}"
_CUBE = "{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube"
_CURRENCY = re.compile(r"[A-Z]{3}")
_RATE = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?")
_QUARANTINE = ExternalFactQuarantine((SOURCE,))


def _source():
    return {"id": SOURCE.id, "url": SOURCE.url, "publisher": SOURCE.publisher, "version": SOURCE.version,
            "licence": SOURCE.licence, "licence_url": LICENCE_PAGE, "reference_url": REFERENCE_PAGE,
            "unit": SOURCE.unit, "usage": "INFORMATION_ONLY"}


def _read_ecb_xml(url):
    request = Request(url, headers={"Accept": "application/xml, text/xml", "Accept-Encoding": "identity"},
                      method="GET")
    with build_opener(ProxyHandler({}), _NoRedirects()).open(request, timeout=5) as response:
        if (response.status != 200 or response.geturl() != url
                or response.headers.get_content_type() not in {"application/xml", "text/xml"}
                or response.headers.get("Content-Encoding", "identity").lower() != "identity"):
            return b""
        return response.read(MAX_DOCUMENT_BYTES + 1)


def _require_element(node, tag, attrs=(), children=0, text=""):
    if (node.tag != tag or set(node.attrib) != set(attrs)
            or (node.text or "").strip() != text or (node.tail or "").strip()
            or (children is not None and len(node) != children)):
        raise ValueError("unexpected ECB document structure")


def _normalized_observation(raw):
    if type(raw) is not bytes or len(raw) > MAX_DOCUMENT_BYTES:
        raise ValueError("public document exceeds bounds")
    text = raw.decode("utf-8")
    if "<!" in text or "<?" in text.removeprefix("\ufeff").removeprefix('<?xml '):
        raise ValueError("public document contains XML directives")
    envelope = ElementTree.fromstring(text)
    _require_element(envelope, _GESMES + "Envelope", children=3)
    subject, sender, cube = envelope
    _require_element(subject, _GESMES + "subject", text="Reference rates")
    _require_element(sender, _GESMES + "Sender", children=1)
    _require_element(sender[0], _GESMES + "name", text=SOURCE.publisher)
    _require_element(cube, _CUBE, children=1)
    day = cube[0]
    _require_element(day, _CUBE, attrs=("time",), children=None)
    if not ISO_DATE.fullmatch(day.attrib["time"]) or not 1 <= len(day) <= 100:
        raise ValueError("invalid ECB observation period")
    rates = {}
    for entry in day:
        _require_element(entry, _CUBE, attrs=("currency", "rate"))
        currency, rate = entry.attrib["currency"], entry.attrib["rate"]
        if (not _CURRENCY.fullmatch(currency) or currency in rates or currency == "EUR"
                or not _RATE.fullmatch(rate) or Decimal(rate) <= 0):
            raise ValueError("invalid ECB currency observation")
        rates[currency] = rate
    if "USD" not in rates:
        raise ValueError("ECB document has no USD observation")
    return json.dumps({"observed_on": day.attrib["time"], "value": rates["USD"]}, separators=(",", ":")).encode()


def _stage(raw, now):
    try:
        normalized = _normalized_observation(raw)
    except (ValueError, ElementTree.ParseError):
        return {"status": "REJECTED_PAYLOAD", "authority": "NONE"}
    return _QUARANTINE.stage(SOURCE.id, SOURCE.url, normalized, as_of=now.date())


@dataclass(frozen=True, slots=True)
class _CacheRow:
    generation: str = ""
    revision: int = 0
    source_version: str = SOURCE.version
    document: bytes | None = None
    document_sha256: str | None = None
    retrieved_at: str | None = None
    checked_at: str | None = None
    last_refresh: str | None = None

    def audit(self):
        return {"revision": self.revision, "document_sha256": self.document_sha256,
                "retrieved_at": self.retrieved_at, "checked_at": self.checked_at, "last_refresh": self.last_refresh}

    def review(self, now, *, availability):
        if self.document_sha256 is None and self.document is None:
            return _result("OFFLINE_UNAVAILABLE", self)
        if (self.source_version != SOURCE.version or self.document is None
                or sha256(self.document).hexdigest() != self.document_sha256):
            return _result("CACHE_UNVERIFIED", self)
        staged = _stage(self.document, now)
        if staged["status"] != "QUARANTINED":
            return _result("CACHE_UNVERIFIED", self)
        return {**staged, "source": _source(), "availability": availability,
                "transport_identity": "HTTPS_RETRIEVED", "audit": self.audit()}


def _result(status, row=None):
    result = {"status": status, "authority": "NONE", "source": _source()}
    if row is not None:
        result["audit"] = row.audit()
    return result


_SCHEMA = """CREATE TABLE IF NOT EXISTS public_fact (
    id INTEGER PRIMARY KEY CHECK (id=1), generation TEXT NOT NULL, revision INTEGER NOT NULL,
    source_version TEXT NOT NULL, document BLOB, document_sha256 TEXT, retrieved_at TEXT,
    checked_at TEXT, last_refresh TEXT
) STRICT"""


class PublicFactService:
    """Fixed public egress, separate from decision data and parameter admission."""

    def __init__(self, cache_path=None, *, clock=None):
        self._path = checked_path(cache_path) if cache_path is not None else None
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = RLock()
        if self._path is None:
            self._memory = sqlite3.connect(":memory:", check_same_thread=False)
            self._memory.execute(_SCHEMA)

    @staticmethod
    def status():
        return {"version": VERSION, "status": "OPT_IN_PUBLIC_REFERENCE", "authority": "NONE",
                "network_connector_available": True, "egress_allowed": False, "active_source_count": 1,
                "remote_updates": "EXPLICIT_REFRESH_ONLY", "sources": [_source()]}

    @contextmanager
    def _db(self, *, write=False):
        with self._lock:
            if self._path is None:
                connection = nullcontext(self._memory)
            else:
                path = checked_path(self._path)
                if not write and not path.is_file():
                    yield None
                    return
                if write:
                    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                mode = "rwc" if write else "ro"
                connection = closing(sqlite3.connect(path.as_uri() + f"?mode={mode}", uri=True, timeout=5))
            with connection as db, db:
                db.execute("PRAGMA trusted_schema=OFF")
                if write:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute(_SCHEMA)
                yield db

    @staticmethod
    def _fetch_row(db):
        row = db.execute("""SELECT generation, revision, source_version,
              CASE WHEN length(document) <= ? THEN document END, document_sha256,
              retrieved_at, checked_at, last_refresh FROM public_fact WHERE id=1""",
                         (MAX_DOCUMENT_BYTES,)).fetchone() if db else None
        return _CacheRow(*row) if row else _CacheRow()

    @staticmethod
    def _store_row(db, row):
        db.execute("""INSERT OR REPLACE INTO public_fact (id, generation, revision, source_version,
                   document, document_sha256, retrieved_at, checked_at, last_refresh)
                   VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)""",
                   (row.generation, row.revision, row.source_version, row.document, row.document_sha256,
                    row.retrieved_at, row.checked_at, row.last_refresh))

    def cached(self, source_id):
        if source_id != SOURCE.id:
            return _result("SOURCE_NOT_ALLOWED")
        try:
            with self._db() as db:
                return self._fetch_row(db).review(self._clock(), availability="CACHED_OFFLINE")
        except (OSError, ValueError, sqlite3.Error):
            return _result("CACHE_UNVERIFIED")

    def refresh(self, source_id, *, allow_network=False):
        if source_id != SOURCE.id:
            return _result("SOURCE_NOT_ALLOWED")
        if allow_network is not True:
            return _result("NETWORK_DISABLED")
        try:
            # Materialize the schema before release of the lock so withdrawal can cancel this attempt.
            with self._db(write=True) as db:
                expected = self._fetch_row(db).generation
            try:
                document = _read_ecb_xml(SOURCE.url)
            except (OSError, ValueError, HTTPException):
                document = None
            with self._db(write=True) as db:
                current = self._fetch_row(db)
                if current.generation != expected:
                    return _result("SOURCE_CHANGED", current)
                now = self._clock()
                updated, result = self._apply_refresh(current, document, now)
                self._store_row(db, updated)
                return result
        except (OSError, ValueError, sqlite3.Error):
            return _result("CACHE_UNVERIFIED")

    @staticmethod
    def _apply_refresh(current, document, now):
        previous = current.review(now, availability="CACHED_OFFLINE")
        staged = _stage(document, now) if document is not None else _result("NETWORK_UNAVAILABLE")
        outcome = staged["status"]
        updated = replace(current, generation=uuid4().hex, checked_at=now.isoformat(), last_refresh=outcome)
        if outcome == "QUARANTINED":
            if (previous["status"] == "QUARANTINED"
                    and staged["observation"]["observed_on"] < previous["observation"]["observed_on"]):
                updated = replace(updated, last_refresh="OLDER_OBSERVATION")
                return updated, _result("OLDER_OBSERVATION", updated)
            digest = sha256(document).hexdigest()
            changed = previous["status"] != "QUARANTINED" or digest != current.document_sha256
            updated = replace(updated, document=document, document_sha256=digest, source_version=SOURCE.version,
                              revision=current.revision + changed, retrieved_at=now.isoformat(),
                              last_refresh="UPDATED" if changed else "UNCHANGED")
            return updated, updated.review(now, availability="LIVE_FETCH")
        if outcome == "NETWORK_UNAVAILABLE" and previous["status"] == "QUARANTINED":
            return updated, {**previous, "audit": updated.audit()}
        return updated, _result(outcome, updated)

    def withdraw(self, source_id, *, confirmed=False):
        if source_id != SOURCE.id:
            return _result("SOURCE_NOT_ALLOWED")
        if confirmed is not True:
            return _result("CONFIRMATION_REQUIRED")
        try:
            with self._db(write=True) as db:
                current = self._fetch_row(db)
                cleared = _CacheRow(generation=uuid4().hex, revision=current.revision + 1,
                                    checked_at=self._clock().isoformat(), last_refresh="WITHDRAWN")
                self._store_row(db, cleared)
                return _result("WITHDRAWN", cleared)
        except (OSError, ValueError, sqlite3.Error):
            return _result("CACHE_UNVERIFIED")
