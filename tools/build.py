#!/usr/bin/env python3
"""Check the newest edition and rebuild data/index.json. Run: python tools/build.py
Exits 1 and lists the problems if an edition would break the page or the house rules."""
import json, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
ED = ROOT / "editions"
load = lambda p: json.loads(p.read_text(encoding="utf-8"))
words = lambda t: len(re.findall(r"\S+", t))


def check(e, name):
    bad = []
    need = lambda ok, msg: ok or bad.append(msg)
    url = lambda u: isinstance(u, str) and u.startswith("https://")
    for k in ("date", "dateLabel", "news", "moved", "asOf", "markets", "agenda", "quiz", "number", "word"):
        need(e.get(k), f"missing '{k}'")
    if bad:
        return bad
    need(e["date"] == name, "date does not match the file name")
    need(date.fromisoformat(e["date"]).weekday() < 5, "date is a weekend")
    ws = [n for n in e["news"] if n.get("id") == "wall-street"]   # the fixed Wall Street dot, always last
    need(5 <= len(e["news"]) - len(ws) <= 7, "need 5 to 7 stories besides wall-street")
    if e["date"] >= "2026-12-31":
        need(len(ws) == 1 and e["news"][-1] is ws[0] and ws[0].get("pin") == "Wall Street", "the last story must be the fixed one: id wall-street, pin Wall Street")
    ids = [n.get("id") for n in e["news"]]
    need(len(set(ids)) == len(ids), "story ids repeat")
    for n in e["news"]:
        t = n.get("id", "?")
        need(all(n.get(k) for k in ("id", "pin", "title", "short", "body", "sources")), f"{t}: missing field")
        need(len(n.get("pin", "")) <= 14, f"{t}: pin label over 14 characters")
        need(words(n.get("short", "")) <= 24, f"{t}: short over 24 words")
        la, lo = n.get("lat"), n.get("lon")
        need(isinstance(la, (int, float)) and isinstance(lo, (int, float)) and abs(la) <= 90 and abs(lo) <= 180, f"{t}: bad coordinates")
        need(re.fullmatch(r"\d{3}", str(n.get("country", ""))), f"{t}: country must be a 3-digit ISO code")
        w = words(" ".join(n.get("body", [])))
        need(60 <= w <= 140, f"{t}: {w} words, aim for about 100")
        need(all(s.get("l") and url(s.get("u")) for s in n.get("sources", [])), f"{t}: bad source link")
        v = n.get("video")
        if v:
            need(re.fullmatch(r"[\w-]{11}", v.get("id", "")) and v.get("title") and v.get("channel") and re.fullmatch(r"\d+:\d\d|", v.get("len", "")), f"{t}: bad video")
    items = [m for g in e["markets"] for m in g["items"]]
    need(items, "no market items")
    for m in items:
        need(m.get("value") and not re.search(r"n/?a", str(m["value"]), re.I), f"{m.get('name')}: no price, leave the asset out")
        need(m.get("note") and words(m["note"]) <= 14, f"{m.get('name')}: note missing or over 14 words")
    pr = load(ROOT / "prices.json")
    if pr.get("generatedAt", "")[:10] == e["date"]:
        real = {a["name"]: a["value"] for a in pr["assets"]}
        for m in items:
            need(real.get(m["name"]) == m["value"], f"{m['name']}: {m['value']} is not the price in prices.json ({real.get(m['name'])})")
    need(len(e["quiz"]) == 2, "need exactly 2 questions")
    for q in e["quiz"]:
        need(len(q["o"]) == 4 and len(set(q["o"])) == 4 and q["a"] in range(4) and q.get("why"), "bad quiz question")
        n = [len(o) for o in q["o"]]
        need(max(n) <= 1.7 * min(n), "quiz options differ too much in length")
    need(all(a["date"] >= e["date"] and a.get("what") for a in e["agenda"]), "agenda has a past or empty event")
    c = e.get("call")
    need(not c or (c.get("id") and len(c.get("options", [])) == 2), "bad call")
    return bad


files = sorted(ED.glob("????-??-??.json"), reverse=True)
if not files:
    sys.exit("no editions")
eds = {f.stem: load(f) for f in files}
problems = check(eds[files[0].stem], files[0].stem)
if problems:
    print("NOT READY"); [print(" -", p) for p in problems]; sys.exit(1)
old = [d for d in load(ROOT / "days.json") if d["date"] not in eds]
resolved = {r["id"]: r["answer"] for d in [*old, *eds.values()] for r in d.get("resolutions") or []}
out = {"editions": [{"date": k, "label": v["dateLabel"]} for k, v in eds.items()],
       "classic": [{"date": d["date"], "label": d["dateLabel"]} for d in old], "resolved": resolved}
(ROOT / "index.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"OK {files[0].stem}: {sum(words(' '.join(n['body'])) for n in eds[files[0].stem]['news'])} words in stories, {len(eds)} new and {len(old)} classic editions")
