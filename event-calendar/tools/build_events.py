"""Build site/data/events.json from the source calendar (markdown) and the
detailed Art Basel schedule.

Run from the event-calendar folder:  python3 tools/build_events.py
"""
import json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from locations import L, ISO

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "sources" / "2027_billionaire_social_calendar.md"
ART = ROOT / "sources" / "art-basel-schedule.json"
OUT = ROOT / "site" / "data" / "events.json"

MON = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
SEASON = {"spring": [3, 4, 5], "summer": [6, 7, 8], "fall": [9, 10, 11], "autumn": [9, 10, 11],
          "winter": [12, 1, 2, 3]}
CATS = {"Motorsport": "Motorsport", "Sports": "Sports", "Art": "Art",
        "Equestrian and sailing": "Equestrian & sailing", "Film and fashion": "Film & fashion",
        "Business": "Business", "Seasonal destinations (not ticketed events)": "Destinations"}


def mon(tok):
    return MON[tok.strip().lower()[:3]]


def iso(y, m, d):
    return f"{y:04d}-{m:02d}-{d:02d}"


def month_span(a, b):
    out, m = [], a
    while True:
        out.append(m)
        if m == b:
            return out
        m = m % 12 + 1


def parse_date(text):
    """Return dict with start/end (exact) or months (list of 'YYYY-MM'), plus year note."""
    t = text.replace("–", "-").strip()
    year = 2027
    m = re.search(r"\b(20\d\d)\b", t)
    if m:
        year = int(m.group(1))
    core = t.split(";")[0].split("(")[0].strip()
    core = re.sub(r",?\s*20\d\d$", "", core).strip()
    low = core.lower()
    if "no 2027 edition" in t.lower() and not re.search(r"[a-z]{3} \d", low):
        return {"later": year}
    if low in ("tbd", "") or low.startswith("20"):
        return {}
    # exact ranges: "Apr 30-May 2", "Jun 4-6", "Aug 15", "May 8 onward"
    r = re.fullmatch(r"([A-Za-z]{3,})\s+(\d{1,2})(?:\s*-\s*(?:([A-Za-z]{3,})\s+)?(\d{1,2}))?(\s+onward)?", core)
    if r:
        m1, d1 = mon(r.group(1)), int(r.group(2))
        m2 = mon(r.group(3)) if r.group(3) else m1
        d2 = int(r.group(4)) if r.group(4) else d1
        out = {"start": iso(year, m1, d1), "end": iso(year, m2, d2)}
        if r.group(5):
            out["onward"] = True
        return out
    r = re.fullmatch(r"late ([A-Za-z]{3,})\s*-\s*([A-Za-z]{3,})\s+(\d{1,2})", low)
    if r:  # "Late Aug-Sep 12": start not fixed
        m1, m2 = mon(r.group(1)), mon(r.group(2))
        return {"months": [f"{year}-{x:02d}" for x in month_span(m1, m2)], "endsOn": iso(year, m2, int(r.group(3)))}
    months = []
    for part in re.split(r"\s*/\s*", low):
        part = part.replace(", if scheduled", "").strip()
        if part in SEASON:
            months += SEASON[part]
        elif "-" in part:
            a, b = [p.strip() for p in part.split("-")]
            months += month_span(mon(a), mon(b))
        elif part[:3] in MON:
            months.append(mon(part))
        elif part in ("winter / summer",):
            months += SEASON["winter"] + SEASON["summer"]
    seen = []
    for x in months:
        if x not in seen:
            seen.append(x)
    return {"months": [f"{year}-{x:02d}" for x in sorted(seen)]} if seen else {}


def status(notes, d):
    n = notes.lower()
    if "official date" in n:
        return "official"
    if "reported" in n:
        return "reported"
    return "reported" if d else "month"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def cell_link(c):
    m = re.search(r"\((https?://[^)]+)\)", c)
    return m.group(1) if m else ""


def rows():
    cat = None
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            cat = CATS.get(line[3:].strip())
            continue
        if not cat or not line.startswith("|") or line.startswith("|---") or line.startswith("| Event") or line.startswith("| Destination"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        yield cat, cells


def build():
    out, sx = [], None
    for cat, c in rows():
        if cat == "Destinations":
            name, season, addr, trip, url = c
            d = parse_date({"Winter / summer": "Winter / Summer"}.get(season, season))
            if season.lower() == "winter / summer":
                d = {"months": [f"2027-{x:02d}" for x in sorted(set(SEASON["winter"] + SEASON["summer"]))]}
            ev = dict(name=name, cats=[cat], dateText=season, address=addr, admission="", trip=trip,
                      notes="Travel season, not a ticketed event", url=cell_link(url), kind="season", **d)
        else:
            name, date, addr, adm, trip, notes, url = c
            d = parse_date(date)
            ev = dict(name=name, cats=[cat], dateText=date, address=addr, admission=adm, trip=trip,
                      notes=notes, url=cell_link(url), kind="event", **d)
        if name == "SXSW":  # same festival as "SXSW Film & Music": merge
            sx["cats"].append(cat)
            sx["notes"] += "; also listed under Business"
            continue
        if name.startswith("Art Basel"):
            continue  # replaced by the detailed schedule below
        city, country, lat, lon = L[name]
        ev.update(city=city, country=country, mapId=ISO.get(country), coords=[lon, lat] if lat is not None else None)
        ev["status"] = status(ev["notes"], ev.get("start")) if ev.get("start") or ev.get("months") else "tbd"
        ev["id"] = slug(name)
        if name == "SXSW Film & Music":
            ev["name"], sx = "SXSW", ev
        out.append(ev)
    # Art Basel: keep the day-by-day schedule; costs from the source table
    costs = {}
    for cat, c in rows():
        if c[0].startswith("Art Basel"):
            costs[c[0].replace(" Switzerland", "")] = (c[3], c[4])
    for f in json.loads(ART.read_text(encoding="utf-8")):
        adm, trip = costs.get(f["name"], ("", ""))
        days = f["days"]
        pub = [d for d in days if d["type"] == "public"]
        out.append(dict(
            id=f["id"], name=f["name"], cats=["Art"], kind="event", city=f["city"], country=f["country"],
            mapId=f["mapId"], alsoIn=f.get("alsoIn"), focus=f.get("focus"), coords=f["coords"],
            venue=f["venue"], address=f["address"], tz=f["tz"], url=f["url"],
            start=days[0]["date"], end=days[-1]["date"], publicFrom=pub[0]["date"] if pub else None,
            admission=adm if f["id"].endswith("2027") else "", trip=trip if f["id"].endswith("2027") else "",
            notes="Preview days are invitation only", days=days,
            status="reported" if "paris" in f["id"] else "official",
            dateText=""))
    out = [{k: v for k, v in e.items() if v not in (None, "", [])} for e in out]
    # editorial extras: a short description and a credited photo per event
    desc = json.loads((ROOT / "sources" / "event-descriptions.json").read_text(encoding="utf-8"))
    pf = ROOT / "sources" / "event-photos.json"
    photos = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {}
    for e in out:
        if e["id"] in desc: e["desc"] = desc[e["id"]]
        if e["id"] in photos: e["photo"] = photos[e["id"]]
    OUT.write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in out) + "\n]\n", encoding="utf-8")
    print(len(out), "entries ->", OUT)
    for e in out:
        if not (e.get("start") or e.get("months")):
            print("  no 2027 date:", e["name"], "|", e.get("dateText"), "|", e.get("later", ""))


if __name__ == "__main__":
    build()
