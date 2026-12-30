"""Audit declared evaluation access against immutable revision freeze events."""


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _finite_number(token):
    import math

    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value


def _read_json(text):
    import json

    return json.loads(
        text,
        object_pairs_hook=_unique_object,
        parse_constant=_finite_number,
        parse_float=_finite_number,
    )


def _score_issues(report, identity, scores):
    if "score_event" not in report:
        return ["score_link_missing"]
    index = report["score_event"]
    if type(index) is not int or index < 0:
        raise ValueError("score_event must be a nonnegative event index")
    if index not in scores:
        return ["score_event_unavailable"]
    actual, revision, frozen = scores[index]
    issues = []
    if actual != identity:
        issues.append("score_data_mismatch")
    if revision != report["revision"]:
        issues.append("score_revision_mismatch")
    if frozen is None or frozen != revision:
        issues.append("score_not_frozen")
    return issues


def audit(b, *, require_score_link=False):
    if not isinstance(b, dict):
        raise ValueError("JSON object required")
    splits = b["splits"]
    events = b["events"]
    if not isinstance(splits, dict) or not splits:
        raise ValueError("split roles dev/holdout required")
    roles = {}
    identities = {}
    for alias, v in splits.items():
        if not isinstance(alias, str) or not alias:
            raise ValueError("nonempty split alias required")
        role = v.get("role") if isinstance(v, dict) else v
        data_id = v.get("data_id") if isinstance(v, dict) else alias
        if role not in ("dev", "holdout") or not isinstance(data_id, str) or not data_id:
            raise ValueError("invalid split role/data_id")
        roles[alias] = role
        identities[alias] = data_id
    holdouts = {identities[a] for a in roles if roles[a] == "holdout"}
    conflicting = holdouts & {identities[a] for a in roles if roles[a] == "dev"}
    if not isinstance(events, list):
        raise ValueError("events must be ordered list")
    current = None
    frozen = None
    seen_revs = set()
    accessed = set()
    tainted = {}
    reports = []
    scores = {}

    def taint(split, i, reason):
        tainted.setdefault(split, []).append({"event": i, "reason": reason})

    for i, e in enumerate(events):
        if not isinstance(e, dict) or "type" not in e:
            raise ValueError(f"event {i} must have a type")
        typ = e["type"]
        if typ == "change":
            new = e["revision"]
            if not isinstance(new, str) or not new or new in seen_revs:
                raise ValueError("each change requires a new revision ID")
            for s in sorted(accessed):
                taint(s, i, "changed_after_holdout_evidence")
            current = new
            seen_revs.add(new)
            frozen = None
        elif typ == "freeze":
            if current is None or e["revision"] != current:
                raise ValueError("can only freeze current revision")
            frozen = current
        elif typ == "access":
            s = e["split"]
            kind = e["kind"]
            if s not in splits or kind not in ("features", "labels", "score"):
                raise ValueError("invalid access")
            if kind == "score":
                if "revision" in e and (not isinstance(e["revision"], str) or not e["revision"]):
                    raise ValueError("score revision must be a nonempty string")
                scores[i] = (identities[s], e.get("revision", current), frozen)
            if identities[s] in holdouts and kind in ("labels", "score"):
                identity = identities[s]
                accessed.add(identity)
                if frozen is None:
                    taint(identity, i, "holdout_evidence_before_freeze")
        elif typ == "report":
            s = e["split"]
            if s not in splits or type(e["blind"]) is not bool:
                raise ValueError("invalid report")
            reasons = []
            if e["blind"]:
                if roles[s] != "holdout":
                    reasons.append("not_holdout")
                if frozen is None or e["revision"] != frozen:
                    reasons.append("revision_not_frozen")
                if identities[s] in conflicting:
                    reasons.append("same_data_declared_dev_and_holdout")
                if identities[s] in tainted:
                    reasons.append("previous_evidence_exposure")
                if identities[s] not in accessed:
                    reasons.append("no_declared_holdout_evaluation")
            row = {"event": i, "split": s, "blind": e["blind"], "issues": reasons}
            if e["blind"] and (require_score_link or "score_event" in e):
                reasons.extend(_score_issues(e, identities[s], scores))
                row["score_event"] = e.get("score_event")
            reports.append(row)
        else:
            raise ValueError("unknown event " + str(typ))
    if not reports:
        raise ValueError("no report claims")
    return {
        "pass": all(not r["issues"] for r in reports),
        "reports": reports,
        "taint": tainted,
        "split_identities": identities,
    }


__version__ = "0.2.1"


def main(argv=None):
    import argparse
    import json
    import sys
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=f"freezegatelog {__version__}")
    output = p.add_mutually_exclusive_group()
    output.add_argument("--summary", action="store_true", help="Print a one-line verdict")
    output.add_argument("--json", action="store_true", help="Print the full JSON report (default)")
    p.add_argument(
        "--require-score-link",
        action="store_true",
        help="Require every blind claim to identify an earlier score_event",
    )
    p.add_argument("bundle", type=Path)
    a = p.parse_args(argv)
    try:
        if a.bundle.stat().st_size > 16_000_000:
            raise ValueError("input exceeds 16 MB")
        b = _read_json(a.bundle.read_text(encoding="utf-8"))
        r = audit(b, require_score_link=a.require_score_link)
        if a.summary:
            verdict = "PASS" if r["pass"] else "REVIEW"
            suffix = ""
            if a.require_score_link:
                issues = sum(
                    reason.startswith("score_") for row in r["reports"] for reason in row["issues"]
                )
                suffix = f"  score_link_issues={issues}"
            print(f"{verdict}  reports={len(r['reports'])}  exposed={len(r['taint'])}{suffix}")
        else:
            print(json.dumps(r, indent=2, ensure_ascii=True, allow_nan=False))
        return 0 if r["pass"] else 1
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        OverflowError,
        AttributeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
