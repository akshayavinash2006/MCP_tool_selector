"""Two-person manual verification of the query set (PRD: >= 40% verified by both).

    python -m scripts.verify_queries sample --frac 0.4          # stratified sample to review
    python -m scripts.verify_queries review --reviewer aditya   # interactive: accept / reject / comment
    python -m scripts.verify_queries review --reviewer akshay
    python -m scripts.verify_queries resolve                    # agreements -> verified; disagreements resolved + logged
    python -m scripts.verify_queries status

Reviews live in data/verification/<reviewer>.json; every resolution is appended to
data/verification/log.jsonl.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict

from core.data import load_tools
from core.paths import DATA, QUERIES_JSON, ensure

VDIR = DATA / "verification"
SAMPLE = VDIR / "sample.json"
LOG = VDIR / "log.jsonl"


def _queries() -> list[dict]:
    return json.loads(QUERIES_JSON.read_text(encoding="utf-8"))


def _save_queries(qs: list[dict]) -> None:
    QUERIES_JSON.write_text(json.dumps(qs, indent=1, ensure_ascii=False), encoding="utf-8")


def cmd_sample(args) -> None:
    ensure(VDIR)
    rng = random.Random(args.seed)
    by_type = defaultdict(list)
    for q in _queries():
        by_type[q["type"]].append(q["query_id"])
    chosen = []
    for ids in by_type.values():
        chosen += rng.sample(ids, max(1, round(len(ids) * args.frac)))
    SAMPLE.write_text(json.dumps(sorted(chosen), indent=1), encoding="utf-8")
    print(f"{len(chosen)} queries sampled -> {SAMPLE}")


def cmd_review(args) -> None:
    ensure(VDIR)
    ids = set(json.loads(SAMPLE.read_text())) if SAMPLE.exists() and not args.all else None
    tools = {t.tool_id: t for t in load_tools()}
    path = VDIR / f"{args.reviewer}.json"
    reviews = json.loads(path.read_text()) if path.exists() else {}
    todo = [q for q in _queries() if (ids is None or q["query_id"] in ids) and q["query_id"] not in reviews]
    print(f"{len(todo)} queries to review. Keys: a=accept, r=reject, c=comment+reject, s=skip, q=quit\n")
    for q in todo:
        print(f"[{q['query_id']}] ({q['type']}, {q['split']})  {q['text']}")
        for gt in q["ground_truth"]:
            print(f"    -> {gt}: {tools[gt].description}")
        ans = input("  verdict> ").strip().lower()
        if ans == "q":
            break
        if ans == "s" or ans not in ("a", "r", "c"):
            continue
        comment = input("  comment> ").strip() if ans == "c" else ""
        reviews[q["query_id"]] = {"verdict": "accept" if ans == "a" else "reject", "comment": comment, "ts": time.time()}
        path.write_text(json.dumps(reviews, indent=1), encoding="utf-8")
    print(f"saved {len(reviews)} reviews -> {path}")


def cmd_resolve(args) -> None:
    files = sorted(VDIR.glob("*.json"))
    reviewers = {p.stem: json.loads(p.read_text()) for p in files if p.stem != "sample"}
    if len(reviewers) < 2:
        raise SystemExit(f"need two reviewers, found {list(reviewers)}")
    (a, ra), (b, rb) = list(reviewers.items())[:2]
    qs = _queries()
    by_id = {q["query_id"]: q for q in qs}
    with open(LOG, "a", encoding="utf-8") as log:
        for qid in sorted(set(ra) & set(rb)):
            va, vb = ra[qid]["verdict"], rb[qid]["verdict"]
            if va == vb:
                by_id[qid]["verified"] = va == "accept"
                continue
            q = by_id[qid]
            print(f"\nDISAGREEMENT [{qid}] {q['text']}\n  gt={q['ground_truth']}\n  {a}: {va} {ra[qid]['comment']}\n  {b}: {vb} {rb[qid]['comment']}")
            final = input("  final verdict (a/r)> ").strip().lower()
            note = input("  resolution note> ").strip()
            by_id[qid]["verified"] = final == "a"
            log.write(json.dumps({"query_id": qid, a: va, b: vb, "final": "accept" if final == "a" else "reject", "note": note, "ts": time.time()}) + "\n")
    _save_queries(qs)
    cmd_status(args)


def cmd_status(args) -> None:
    qs = _queries()
    v = sum(q["verified"] for q in qs)
    print(f"verified: {v}/{len(qs)} = {v / len(qs):.0%} (target >= 40%)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=7)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--frac", type=float, default=0.4)
    r = sub.add_parser("review")
    r.add_argument("--reviewer", required=True)
    r.add_argument("--all", action="store_true", help="review every query, not just the sample")
    sub.add_parser("resolve")
    sub.add_parser("status")
    args = ap.parse_args()
    {"sample": cmd_sample, "review": cmd_review, "resolve": cmd_resolve, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    main()
