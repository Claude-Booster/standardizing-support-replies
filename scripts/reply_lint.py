#!/usr/bin/env python3
"""Deterministic reply linter for the standardizing-support-replies skill.

Usage:  python -B reply_lint.py DRAFT [--ticket TICKET] [--kb KB_IDS]

Read-only: never writes files and has no network access. A JSON report goes
to stdout. The report never contains matched text, only rule id, severity,
line, and a fixed label from ../data/patterns.json.

Exit codes: 0 = PASS or a valid ESCALATE hand-off, 1 = REVISE,
            2 = fail-closed (NOT VALIDATED).
Detection patterns live in the data file; this file holds no pattern text of its own.
"""
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "patterns.json"
FAIL_CLOSED = 2
SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


class FailClosed(Exception):
    pass


def load_data():
    try:
        cfg = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FailClosed("pattern data unreadable: %s" % type(exc).__name__)
    return cfg


def read_input(path):
    p = Path(path)
    if not p.is_file():
        raise FailClosed("path is not a readable file")
    try:
        return p.read_bytes()
    except OSError:
        raise FailClosed("path is not a readable file")


def decode(raw, max_bytes):
    if len(raw) > max_bytes:
        raise FailClosed("input over size limit")
    if b"\x00" in raw:
        raise FailClosed("binary content")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise FailClosed("not valid UTF-8")


def luhn_ok(text):
    digits = [int(c) for c in text if c.isdigit()]
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


VALIDATORS = {"none": lambda t: True, "luhn": luhn_ok}


def parse_draft(text, cfg):
    """Header lines (key: value), a line holding only three dashes, then the body."""
    lines = text.lstrip(chr(0xFEFF)).splitlines()
    try:
        sep = lines.index("---")
    except ValueError:
        raise FailClosed("draft has no header separator line")
    meta = {}
    for ln in lines[:sep]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            k = k.strip().lower()
            if k in meta:
                raise FailClosed("draft header repeats field: " + k)
            meta[k] = v.strip()
    for key in ("status", "confidence", "kb"):
        if key not in meta:
            raise FailClosed("draft header missing field: " + key)
    meta["status"] = meta["status"].lower()
    meta["confidence"] = meta["confidence"].lower()
    if meta["status"] not in cfg["statuses"]:
        raise FailClosed("draft status invalid")
    if meta["confidence"] not in cfg["confidences"]:
        raise FailClosed("draft confidence invalid")
    body = lines[sep + 1:]
    for i, ln in enumerate(body):
        if ln.strip().lower().startswith(cfg["notes_marker"]):
            body = body[:i]  # internal notes are for the reviewer, not the customer
            break
    return meta, body, sep + 2  # body lines and 1-based first body line


def scan_lines(lines, first_line, rules, flags=re.I):
    """Yield (rule, line_no, length) for every rule hit; never the matched text."""
    for rule in rules:
        rx = re.compile(rule["regex"], flags)
        check = VALIDATORS[rule.get("validator", "none")]
        for i, ln in enumerate(lines):
            for m in rx.finditer(ln):
                if check(m.group(0)):
                    yield rule, first_line + i, len(m.group(0))


def finding(rule_id, severity, line, note):
    return {"id": rule_id, "severity": severity, "line": line, "note": note}


def lint(draft_text, cfg, ticket_text=None, allowed_kb=None):
    meta, body, first = parse_draft(draft_text, cfg)
    lim = cfg["limits"]
    out = []
    kb_rx = re.compile(cfg["kb_id_regex"])
    listed = {x for x in kb_rx.findall(meta["kb"])}
    status, conf = meta["status"], meta["confidence"]
    body_text = "\n".join(body)

    if not body_text.strip():
        out.append(finding("R-EMPTY", "high", first, "reply body is empty"))

    # Grounding
    if status == "draft" and conf != "low" and not listed:
        out.append(finding("R-UNGROUNDED", "high", 1, "no approved KB article listed for a non-low confidence draft"))
    if status == "draft" and conf == "low":
        out.append(finding("R-LOWCONF", "high", 1, "low confidence must escalate, not send a draft answer"))
    cited = set(kb_rx.findall(body_text))
    for kb_id in sorted(cited - listed):
        out.append(finding("R-CITE-UNLISTED", "high", 1, "body cites a KB id missing from the header kb list"))
    if allowed_kb is not None:
        for kb_id in sorted((listed | cited) - allowed_kb):
            out.append(finding("R-CITE-UNKNOWN", "high", 1, "KB id is not in the approved id list"))

    # Body rules
    for group in ("pii", "commitments", "injection_echo", "tone"):
        for rule, ln, length in scan_lines(body, first, cfg["rules"][group]):
            f = finding(rule["id"], rule["severity"], ln, rule["label"])
            if group == "pii":
                f["length"] = length
            out.append(f)
    if len(body_text.split()) > lim["max_body_words"]:
        out.append(finding("T-LENGTH", "low", first, "reply longer than the word limit"))
    if body_text.count("!") > lim["max_exclamations"]:
        out.append(finding("T-EXCLAIM", "low", first, "too many exclamation marks"))
    caps = re.findall(cfg["caps_word_regex"], body_text)
    if len(caps) > lim["max_caps_words"]:
        out.append(finding("T-CAPS", "low", first, "too many all-caps words"))

    # Ticket-side checks
    triggers, actions = [], []
    if ticket_text is not None:
        if not ticket_text.strip():
            raise FailClosed("ticket text is empty")
        tl = ticket_text.splitlines()
        for rule, ln, _ in scan_lines(tl, 1, cfg["ticket_triggers"]):
            triggers.append((rule["id"], ln, rule["label"]))
        for rule, ln, _ in scan_lines(tl, 1, cfg["action_requests"]):
            actions.append((rule["id"], ln, rule["label"]))
        for rule, ln, _ in scan_lines(tl, 1, cfg["ticket_injection"]):
            out.append(finding(rule["id"], "info", ln, "ticket " + rule["label"] + " (treated as data, ignored)"))
        for rid, ln, label in triggers:
            out.append(finding(rid, "info", ln, "ticket trigger: " + label))
        if triggers and status != "escalate":
            out.append(finding("R-ESCALATE", "high", 1, "ticket hits an escalation trigger but status is not escalate"))
        if actions and status != "escalate" and meta.get("action_routed", "").lower() != "yes":
            out.append(finding("R-ACTION", "medium", 1, "ticket asks for an account action; set action_routed: yes and hand it to a human"))

    out.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["line"], f["id"]))
    high = [f for f in out if f["severity"] == "high"]
    if high:
        verdict = "REVISE"
    elif status == "escalate":
        verdict = "ESCALATE"
    else:
        verdict = "PASS"
    return {
        "verdict": verdict,
        "status": status,
        "confidence": conf,
        "kb_listed": sorted(listed),
        "counts": {s: sum(1 for f in out if f["severity"] == s) for s in SEV_ORDER},
        "findings": out,
    }


def parse_args(argv):
    args = argv[1:]
    if not args or args[0].startswith("--"):
        raise FailClosed("usage: reply_lint.py DRAFT [--ticket TICKET] [--kb KB_IDS]")
    opts = {"draft": args[0], "ticket": None, "kb": None}
    rest = args[1:]
    while rest:
        if rest[0] in ("--ticket", "--kb") and len(rest) >= 2:
            opts[rest[0][2:]] = rest[1]
            rest = rest[2:]
        else:
            raise FailClosed("unexpected argument")
    return opts


def main(argv):
    try:
        opts = parse_args(argv)
        cfg = load_data()
        mx = cfg["limits"]["max_bytes"]
        draft = decode(read_input(opts["draft"]), mx)
        ticket = None
        if opts["ticket"] is not None:
            ticket = decode(read_input(opts["ticket"]), mx)
            if not ticket.strip():
                raise FailClosed("ticket text is empty")
        allowed = None
        if opts["kb"] is not None:
            kb_text = decode(read_input(opts["kb"]), mx)
            allowed = set(re.findall(cfg["kb_id_regex"], kb_text))
            if not allowed:
                raise FailClosed("approved KB id list is empty")
        report = lint(draft, cfg, ticket, allowed)
    except FailClosed as exc:
        sys.stderr.write("NOT VALIDATED: %s\n" % exc)
        return FAIL_CLOSED
    sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return 1 if report["verdict"] == "REVISE" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
