#!/usr/bin/env python3
"""Rebuild site/places.json and site/ratings.json from the "Matt - Vacations & Trips" Google Sheet.

places.json (the map) comes from Map Points, Travel History and Travel Backlog.
ratings.json (the travel history page) comes from My travel history and Rating Guide.
The sheet must be viewable by anyone with the link (or published to the web).

Usage:
  python scripts/build_places.py               # fetch from Google
  python scripts/build_places.py --local DIR   # read DIR/<tab name>.csv instead
"""
import csv, io, json, os, re, sys, urllib.parse, urllib.request

SHEET_ID = os.environ.get("SHEET_ID", "1_hInQVdeuf4L27VEYTx7Cj_JPHW4yDZOSemC85sR7rc")
OUT = os.path.join(os.path.dirname(__file__), "..", "site", "places.json")
RATINGS_OUT = os.path.join(os.path.dirname(__file__), "..", "site", "ratings.json")
# The map shapes name a few countries differently from the sheet.
COUNTRY_NAMES = {"United States": "United States of America", "Dominican Republic": "Dominican Rep."}
TAB_GIDS = {"Map Points": 300, "Travel History": 1992344951, "Travel Backlog": 2071932707,
            "My travel history": 400, "Rating Guide": 401}
PHOTO_DIR = os.path.join(os.path.dirname(__file__), "..", "site", "photos")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def month_list(text):
    """'Oct, Nov' or 'Dec–Apr' or 'Mar, Apr, Sep–Nov' -> list of 3-letter months."""
    out = []
    for part in text.split(","):
        ends = [m.strip()[:3].title() for m in re.split(r"\s*[-–—]\s*|\s+to\s+", part.strip()) if m.strip()]
        ends = [m for m in ends if m in MONTHS]
        if len(ends) == 2:
            i, j = MONTHS.index(ends[0]), MONTHS.index(ends[1])
            while True:
                out.append(MONTHS[i])
                if i == j:
                    break
                i = (i + 1) % 12
        elif ends:
            out.append(ends[0])
    return list(dict.fromkeys(out))


def photo_for(trip, url):
    """A photo in site/photos/<trip-slug>.jpg wins; otherwise a direct https image URL from the sheet."""
    for ext in (".jpg", ".jpeg", ".webp", ".png"):
        if os.path.exists(os.path.join(PHOTO_DIR, slug(trip) + ext)):
            return "photos/" + slug(trip) + ext
    return url if url.startswith("https://") else ""


def read_text(name, local_dir=None):
    if local_dir:
        with open(os.path.join(local_dir, name + ".csv"), encoding="utf-8") as f:
            text = f.read()
    else:
        # The export endpoint reflects edits right away; the gviz endpoint can serve a stale copy for days.
        urls = [f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={TAB_GIDS[name]}"] if name in TAB_GIDS else []
        urls.append(f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&headers=1&sheet=" + urllib.parse.quote(name))
        for i, url in enumerate(urls):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    text = r.read().decode("utf-8")
                if not text.lstrip().startswith("<"):
                    break
            except Exception as e:
                if i == len(urls) - 1:
                    raise
                print(f"warning: {name}: export failed ({e}); trying gviz", file=sys.stderr)
        if text.lstrip().startswith("<"):
            raise RuntimeError(f"Google returned a web page for '{name}'. Is the sheet shared as 'Anyone with the link can view'?")
    return text


def read_tab(name, local_dir=None):
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(io.StringIO(read_text(name, local_dir)))]


def num(s):
    s = s.replace("$", "").replace(",", "").strip()
    try:
        return float(s) if "." in s else int(s)
    except ValueError:
        return None


def guide_table(rows, first_header):
    """The rows under the header row that starts with first_header, up to the next blank row."""
    start = next(i for i, r in enumerate(rows) if r and r[0].strip() == first_header)
    out = []
    for r in rows[start + 1:]:
        if not r or not r[0].strip():
            break
        out.append(dict(zip([h.strip() for h in rows[start]], [c.strip() for c in r])))
    return out


def month_key(text):
    """'Sep 2026' -> '2026-09', for sorting."""
    m = re.match(r"([A-Za-z]{3})[a-z]* (\d{4})$", text)
    return f"{m[2]}-{MONTHS.index(m[1].title()) + 1:02d}" if m and m[1].title() in MONTHS else ""


def build_ratings(local=None):
    guide = list(csv.reader(io.StringIO(read_text("Rating Guide", local))))
    criteria = [{"name": r["Criterion"], "weight": num(r.get("Weight", "")), "covers": r.get("What it covers", "")}
                for r in guide_table(guide, "Criterion")]
    scale = [{"grade": r["Grade"], "meaning": r.get("Meaning", "")} for r in guide_table(guide, "Grade")]
    letters = {s["grade"] for s in scale}

    trips = []
    for r in read_tab("My travel history", local):
        if not r.get("Trip"):
            continue
        overall = r.get("Overall grade", "")
        trips.append({
            "trip": r["Trip"], "when": r.get("Start", ""), "sort": month_key(r.get("Start", "")),
            "where": r.get("Where", ""), "purpose": r.get("Purpose", ""),
            "overall": overall if overall in letters else "", "score": num(r.get("Score (0-4)", "")),
            "grades": {c["name"]: r[c["name"]] for c in criteria if r.get(c["name"]) in letters},
            "again": r.get("Go again?", ""), "did": r.get("What I did", ""), "summary": r.get("Trip summary", "")})
    if not trips or not criteria:
        raise RuntimeError("no trips or criteria found")
    trips.sort(key=lambda t: t["sort"], reverse=True)
    with open(RATINGS_OUT, "w", encoding="utf-8") as f:
        json.dump({"criteria": criteria, "scale": scale, "trips": trips}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Wrote {len(trips)} trips to {os.path.normpath(RATINGS_OUT)}")


def main():
    local = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--local" else None
    pins = read_tab("Map Points", local)
    hist = read_tab("Travel History", local)
    back = read_tab("Travel Backlog", local)

    trips = {}
    for r in hist:
        t = r.get("Trip")
        if not t:
            continue
        d = trips.setdefault(t, {"months": [], "purpose": [], "highlights": [], "album": "", "memory": "", "photo": ""})
        for key, col in (("months", "Month"), ("purpose", "Purpose"), ("highlights", "Highlights")):
            v = r.get(col, "")
            if v and v not in d[key]:
                d[key].append(v)
        d["album"] = d["album"] or r.get("Photo Album Link", "")
        d["memory"] = d["memory"] or r.get("Memory (shown on site)", "")
        d["photo"] = d["photo"] or r.get("Cover Photo URL", "")

    dests = {r["Destination"]: r for r in back if r.get("Destination")}

    out = []
    for p in pins:
        lat, lng = num(p.get("Latitude", "")), num(p.get("Longitude", ""))
        if not p.get("Place") or lat is None or lng is None:
            continue
        status = p.get("Map Status") or {"History": "Visited", "Backlog": "Backlog", "Home": "Home", "Lived": "Lived"}.get(p.get("Source"), "Backlog")
        link = p.get("Linked Trip / Destination", "")
        d = {"place": p["Place"], "lat": lat, "lng": lng, "status": status, "trip": link,
             "country": COUNTRY_NAMES.get(p.get("Country", ""), p.get("Country", "")), "state": p.get("US State", ""),
             "note": p.get("Stop Notes", ""), "year": num(p.get("Year", ""))}
        if link in trips:
            t = trips[link]
            m = t["months"]
            d.update(when=m[0] if len(m) == 1 else f"{m[-1]} to {m[0]}", purpose=" and ".join(t["purpose"]),
                     highlights="; ".join(t["highlights"]), album=t["album"],
                     memory=t["memory"], photo=photo_for(link, t["photo"]))
        if link in dests:
            b = dests[link]
            d.update(tier=b.get("Tier", ""), style=b.get("Trip Style", ""), todo=b.get("Top Things to Do", ""),
                     best=b.get("Best Time to Go", ""), days=num(b.get("Ideal Days", "")),
                     cost=num(b.get("Est. Cost per Person (USD)", "")), plan=b.get("Status", ""),
                     target=num(b.get("Target Year", "")), months=month_list(b.get("Best Months", "")))
        out.append(d)

    if not out:
        raise RuntimeError("No map points found; leaving places.json unchanged.")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Wrote {len(out)} places to {os.path.normpath(OUT)}")

    # A problem in the ratings tabs shouldn't hold back the map: keep the last saved ratings.json.
    try:
        build_ratings(local)
    except Exception as e:
        print(f"::warning::Ratings not updated, keeping the last saved ones: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
