"""Evidence ledger rules shared by the transition engine and reports."""
from datetime import date
from hashlib import sha256
import json
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class Invalid(ValueError):
    """A proposed record or transition violates the harness contract."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def known(value):
    return isinstance(value, str) and value.strip().casefold() not in {"", "unknown", "null"}


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value)


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


def source_key(row):
    if row["url"] is None:
        return normalized(row["locator"])
    url = urlsplit(row["url"])
    query = sorted((k, v) for k, v in parse_qsl(url.query)
                   if not k.casefold().startswith("utm_") and k.casefold() not in {"fbclid", "gclid"})
    base = urlunsplit((url.scheme.lower(), url.netloc.lower(), url.path.rstrip("/"), urlencode(query), ""))
    return base, normalized(row["locator"])


FIELDS = {
    "id", "url", "locator", "observed_at", "accessed_at", "segment", "observation",
    "level", "hypothesis_ids", "limitations", "counter_evidence_ids", "independent_group",
    "product_version", "kind", "accessed", "synthetic", "invalidated", "current_status", "experiment_id",
}
KINDS = {
    "ai_hypothesis", "official", "market_signal", "public_experience", "observed_workaround",
    "customer_interview", "product_behavior", "payment", "repeat_use",
}
LEVEL_BY_KIND = {
    "ai_hypothesis": {0}, "official": {1}, "market_signal": {1},
    "public_experience": {1, 2}, "observed_workaround": {1, 2, 3},
    "customer_interview": {3}, "product_behavior": {4}, "payment": {5}, "repeat_use": {5},
}


def validate_row(row, assumptions):
    require(isinstance(row, dict) and FIELDS <= set(row) <= FIELDS | {"observed_month"},
            "Evidence row fields differ from schema")
    require(identifier(row["id"]), "Invalid evidence ID")
    for key in ("locator", "observation", "limitations"):
        require(known(row[key]), f"Evidence requires {key}")
    for key in ("segment", "product_version", "independent_group"):
        require(row[key] is None or isinstance(row[key], str), f"Invalid {key}")
    for key in ("accessed", "synthetic", "invalidated"):
        require(type(row[key]) is bool, f"{key} must be boolean")
    for key in ("observed_at", "accessed_at"):
        if row[key] is not None:
            require(isinstance(row[key], str) and date.fromisoformat(row[key]).isoformat() == row[key],
                    f"{key} must be an ISO date or null")
    month = row.get("observed_month")
    if month is not None:
        require(row["observed_at"] is None and isinstance(month, str) and
                re.fullmatch(r"\d{4}-\d{2}", month) and date.fromisoformat(f"{month}-01"),
                "Use YYYY-MM for an observation known only to the month")
    if row["url"] is not None:
        require(isinstance(row["url"], str), "Evidence URL must be a string or null")
        url = urlsplit(row["url"])
        require(url.scheme in {"http", "https"} and url.hostname and not url.username,
                "Evidence URL must be an HTTP(S) source without credentials")
    require(row["experiment_id"] is None or identifier(row["experiment_id"]),
            "Experiment ID must be null or a test ID")
    require(row["kind"] in KINDS and type(row["level"]) is int and
            row["level"] in LEVEL_BY_KIND[row["kind"]], "Evidence kind and level disagree")
    require(row["current_status"] in {"current", "resolved", "unknown", "not_applicable"},
            "Invalid current status")
    require(isinstance(row["hypothesis_ids"], list) and row["hypothesis_ids"] and
            all(identifier(key) and key in assumptions for key in row["hypothesis_ids"]),
            "Evidence must link known hypotheses")
    require(isinstance(row["counter_evidence_ids"], list) and
            all(identifier(key) for key in row["counter_evidence_ids"]), "Invalid counter-evidence IDs")
    if row["accessed"] and row["level"] > 0:
        require(row["accessed_at"] and known(row["independent_group"]),
                "Accessed evidence requires an access date and origin group")
    if row["level"] >= 2 and row["kind"] == "public_experience":
        require((row["observed_at"] or month) and known(row["segment"]),
                "Problem evidence requires observation date and segment")


def usable(row):
    return row["level"] > 0 and row["accessed"] and not row["synthetic"] and not row["invalidated"]


def usable_rows(ledger, ids, *, allow_empty=False):
    require(isinstance(ids, list) and (allow_empty or ids) and
            all(identifier(key) and key in ledger for key in ids), "Missing or unknown evidence IDs")
    require(len(ids) == len(set(ids)), "Evidence IDs cannot be counted twice")
    rows = [ledger[key] for key in ids]
    require(all(usable(row) for row in rows), "Unaccessed, synthetic, invalidated or E0 evidence used as fact")
    return rows


def problem_rows(ledger, ids, hypothesis, segment):
    rows = usable_rows(ledger, ids)
    require(all(row["level"] >= 2 and row["kind"] in {"public_experience", "customer_interview",
                                                      "observed_workaround"} and
                row["current_status"] == "current" and (row["observed_at"] or row.get("observed_month")) and
                known(row["segment"]) and normalized(row["segment"]) == normalized(segment) and
                hypothesis in row["hypothesis_ids"] for row in rows),
            "Problem evidence must be current, dated customer experience for this claim and segment")
    require(len({source_key(row) for row in rows}) == len(rows) and
            len({normalized(row["independent_group"]) for row in rows}) == len(rows),
            "Duplicate original source or customer origin")
    require(len(rows) >= 2, "At least two independent problem observations are required")


def evidence_origins(ledger):
    return {digest(source_key(row)) for row in ledger.values() if usable(row)}


def new_origins(ledger, previous_sources, previous_groups):
    return {digest(source_key(row)) for row in ledger.values() if usable(row)
            and digest(source_key(row)) not in previous_sources
            and normalized(row["independent_group"]) not in previous_groups}
