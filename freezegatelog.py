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


def audit(b):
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

    def taint(split, i, reason):
        tainted.setdefault(split, []).append({"event": i, "reason": reason})

    for i, e in enumerate(events):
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
            reports.append({"event": i, "split": s, "blind": e["blind"], "issues": reasons})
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
    p.add_argument("bundle", type=Path)
    a = p.parse_args(argv)
    try:
        if a.bundle.stat().st_size > 16_000_000:
            raise ValueError("input exceeds 16 MB")
        b = _read_json(a.bundle.read_text(encoding="utf-8"))
        r = audit(b)
        if a.summary:
            verdict = "PASS" if r["pass"] else "REVIEW"
            print(f"{verdict}  reports={len(r['reports'])}  exposed={len(r['taint'])}")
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
