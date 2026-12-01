#!/usr/bin/env python3
"""
update_publications.py — refresh assets/js/publications.js from Google Scholar and OpenAlex.

Runs weekly in GitHub Actions (.github/workflows/update-publications.yml); can also be run
locally:  python tools/update_publications.py
Settings: tools/publications.config.json  (Scholar user id, OpenAlex author ids, output path)

* Google Scholar has no API and often blocks automated requests. When it does, the last
  successfully fetched Scholar data (kept inside publications.js) is reused.
* OpenAlex (https://openalex.org) is an open, free API with DOIs, venues and citation counts.
* The output file is rewritten only when the data actually changed.
Standard library only — no pip install needed.
"""
import argparse, datetime as dt, html, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def log(*a):
    print(*a, file=sys.stderr)


def http_get(url, timeout=30, accept="text/html"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept,
                                               "Accept-Language": "en-US,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


# ------------------------------------------------------------------ titles
def norm_title(s):
    s = html.unescape(str(s or "")).lower()
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^0-9a-zÀ-ɏ]+", " ", s).strip()


def same_title(a, b):
    a, b = norm_title(a), norm_title(b)
    if not a or not b:
        return False
    if a == b or (min(len(a), len(b)) >= 40 and (a.startswith(b) or b.startswith(a))):
        return True
    ta, tb = set(a.split()), set(b.split())
    return len(ta & tb) / max(1, len(ta | tb)) >= 0.85


# ------------------------------------------------------------------ Google Scholar
class ScholarParser(HTMLParser):
    """Parses a Scholar profile page (citations?user=...)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.stats, self.name = [], [], ""
        self.row = None
        self.cap = None          # (key, tag, depth)
        self.buf = []

    def _start_cap(self, key, tag):
        self.cap, self.buf = [key, tag, 1], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "") or ""
        if self.cap:
            if tag == self.cap[1]:
                self.cap[2] += 1
            return
        if tag == "div" and a.get("id") == "gsc_prf_in":
            self._start_cap("name", "div")
        elif tag == "td" and "gsc_rsb_std" in cls:
            self._start_cap("stat", "td")
        elif tag == "tr" and "gsc_a_tr" in cls:
            self.row = {"grays": []}
        elif self.row is not None:
            if tag == "a" and "gsc_a_at" in cls:
                self.row["href"] = a.get("href", "")
                self._start_cap("title", "a")
            elif tag == "div" and "gs_gray" in cls:
                self._start_cap("gray", "div")
            elif tag == "a" and "gsc_a_ac" in cls:
                self.row["cites_href"] = a.get("href", "")
                self._start_cap("cites", "a")
            elif tag == "span" and "gsc_a_h" in cls:
                self._start_cap("year", "span")

    def handle_endtag(self, tag):
        if self.cap and tag == self.cap[1]:
            self.cap[2] -= 1
            if self.cap[2] == 0:
                key, text = self.cap[0], re.sub(r"\s+", " ", "".join(self.buf)).strip()
                self.cap = None
                if key == "name":
                    self.name = text
                elif key == "stat":
                    self.stats.append(text)
                elif key == "gray":
                    self.row["grays"].append(text)
                elif self.row is not None:
                    self.row[key] = text
            return
        if tag == "tr" and self.row is not None and not self.cap:
            if self.row.get("title"):
                self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cap:
            self.buf.append(data)


def parse_scholar(page_html):
    p = ScholarParser()
    p.feed(page_html)
    items = []
    for r in p.rows:
        grays = r.get("grays", [])
        year = re.sub(r"\D", "", r.get("year", ""))[:4]
        venue = grays[1] if len(grays) > 1 else ""
        if year:
            venue = re.sub(r",\s*%s\s*$" % year, "", venue).strip()
        cites = re.sub(r"\D", "", r.get("cites", ""))
        items.append({
            "title": r.get("title", ""),
            "authors": [x.strip() for x in grays[0].split(",") if x.strip() and x.strip() != "..."] if grays else [],
            "venue": venue,
            "year": int(year) if year else None,
            "citations": int(cites) if cites else 0,
            "scholar_url": urllib.parse.urljoin("https://scholar.google.com", html.unescape(r.get("href", ""))) if r.get("href") else "",
            "cites_url": html.unescape(r.get("cites_href", "")) if cites else "",
        })
    nums = [int(re.sub(r"\D", "", s) or 0) for s in p.stats]
    stats = {}
    if len(nums) >= 6:
        stats = {"citations": nums[0], "citations_recent": nums[1], "h_index": nums[2],
                 "h_index_recent": nums[3], "i10_index": nums[4], "i10_index_recent": nums[5]}
    return p.name, stats, items


def fetch_scholar(user):
    items, stats, name = [], {}, ""
    for start in range(0, 1000, 100):
        url = ("https://scholar.google.com/citations?" +
               urllib.parse.urlencode({"user": user, "hl": "en", "cstart": start, "pagesize": 100}))
        status, page = http_get(url)
        if status != 200 or "gsc_a_b" not in page or re.search(r"gs_captcha|unusual traffic|recaptcha", page, re.I):
            raise RuntimeError("Scholar returned a block/captcha page (status %s)" % status)
        n, s, rows = parse_scholar(page)
        name = name or n
        stats = stats or s
        items += rows
        if len(rows) < 100:
            break
        time.sleep(3)
    if not items and not stats:
        raise RuntimeError("no publications found on the Scholar page")
    return {"name": name, "stats": stats, "items": items}


# ------------------------------------------------------------------ OpenAlex
OA_TYPES = {"dissertation": "thesis", "book": "book", "book-chapter": "book", "preprint": "preprint",
            "dataset": "software", "software": "software"}


def oa_type(w):
    t = (w.get("type") or "").lower()
    src = ((w.get("primary_location") or {}).get("source") or {})
    st, sname = (src.get("type") or "").lower(), (src.get("display_name") or "").lower()
    if t in OA_TYPES:
        return OA_TYPES[t]
    if st == "conference" or re.search(r"proceeding|prosiding|conference|seminar|symposium", sname):
        return "conference"
    if "zenodo" in sname or "figshare" in sname:
        return "software"
    if st == "repository" and re.search(r"arxiv|preprint", sname):
        return "preprint"
    if t in ("article", "review", "letter") or st == "journal":
        return "journal"
    return "other"


def oa_venue(w):
    src = ((w.get("primary_location") or {}).get("source") or {})
    name = src.get("display_name") or ""
    b = w.get("biblio") or {}
    v = name
    if b.get("volume"):
        v += (", " if v else "") + str(b["volume"]) + ("(%s)" % b["issue"] if b.get("issue") else "")
    if b.get("first_page"):
        v += (", " if v else "") + str(b["first_page"]) + ("–%s" % b["last_page"] if b.get("last_page") and b["last_page"] != b["first_page"] else "")
    return v


def parse_openalex(data):
    items = []
    for w in data.get("results", []):
        doi = (w.get("doi") or "").replace("https://doi.org/", "")
        loc = w.get("primary_location") or {}
        items.append({
            "title": html.unescape(w.get("display_name") or w.get("title") or ""),
            "authors": [((a.get("author") or {}).get("display_name") or "").strip() for a in w.get("authorships", []) if (a.get("author") or {}).get("display_name")],
            "venue": oa_venue(w),
            "year": w.get("publication_year"),
            "date": w.get("publication_date"),
            "type": oa_type(w),
            "doi": doi,
            "url": loc.get("landing_page_url") or ("https://doi.org/" + doi if doi else w.get("id", "")),
            "pdf": (w.get("open_access") or {}).get("oa_url") or "",
            "citations": int(w.get("cited_by_count") or 0),
            "openalex": w.get("id", ""),
        })
    return items


def fetch_openalex(authors, mailto=""):
    if not authors:
        return []
    params = {"filter": "author.id:" + "|".join(authors), "per-page": 200, "sort": "publication_date:desc"}
    if mailto:
        params["mailto"] = mailto
    status, body = http_get("https://api.openalex.org/works?" + urllib.parse.urlencode(params), accept="application/json")
    if status != 200:
        raise RuntimeError("OpenAlex status %s" % status)
    return parse_openalex(json.loads(body))


# ------------------------------------------------------------------ merge
def h_index(cites):
    cites = sorted(cites, reverse=True)
    return sum(1 for i, c in enumerate(cites, 1) if c >= i)


def merge(oa_items, scholar_items):
    out = [dict(x, sources=["openalex"]) for x in oa_items]
    for s in scholar_items:
        match = next((o for o in out if same_title(o["title"], s["title"])), None)
        if match:
            match["citations"] = max(match.get("citations", 0), s.get("citations", 0))
            match["scholar_url"] = s.get("scholar_url", "")
            if s.get("cites_url"):
                match["cites_url"] = s["cites_url"]
            match["sources"].append("scholar")
        else:
            v = (s.get("venue") or "").lower()
            if re.search(r"thesis|tesis|skripsi|dissertation", v):
                t = "thesis"
            elif re.search(r"proceeding|prosiding|conference|seminar|symposium", v):
                t = "conference"
            elif "arxiv" in v or "preprint" in v:
                t = "preprint"
            elif v:
                t = "journal"
            else:
                t = "other"
            out.append(dict(s, type=t, sources=["scholar"]))
    out.sort(key=lambda x: (-(x.get("year") or 0), x.get("title", "").lower()))
    return out


# ------------------------------------------------------------------ io
PREFIX = "/* Generated by tools/update_publications.py — do not edit by hand.\n   Add or correct entries in assets/js/research.js instead. */\nwindow.PUBLICATIONS = "


def read_previous(path):
    try:
        txt = path.read_text(encoding="utf-8")
        return json.loads(txt[txt.index("{"): txt.rstrip().rstrip(";").rindex("}") + 1])
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "tools" / "publications.config.json"))
    ap.add_argument("--scholar-html", help="parse a saved Scholar page instead of fetching (testing)")
    ap.add_argument("--openalex-json", help="parse a saved OpenAlex response instead of fetching (testing)")
    ap.add_argument("--no-scholar", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    out_path = ROOT / cfg.get("output", "assets/js/publications.js")
    prev = read_previous(out_path)
    status = {}

    # Scholar (reuse cached data when blocked)
    scholar = prev.get("scholar_cache") or {}
    if a.scholar_html:
        name, stats, items = parse_scholar(Path(a.scholar_html).read_text(encoding="utf-8"))
        scholar = {"name": name, "stats": stats, "items": items, "fetched": dt.date.today().isoformat()}
        status["scholar"] = "ok (file)"
    elif cfg.get("scholar_user") and not a.no_scholar:
        try:
            scholar = dict(fetch_scholar(cfg["scholar_user"]), fetched=dt.date.today().isoformat())
            status["scholar"] = "ok"
        except (urllib.error.URLError, RuntimeError, TimeoutError, OSError) as e:
            status["scholar"] = "blocked — using data from %s" % scholar.get("fetched", "never")
            log("Scholar:", e)
    log("Scholar:", status.get("scholar", "skipped"), "|", len(scholar.get("items", [])), "items")

    # OpenAlex
    try:
        if a.openalex_json:
            oa = parse_openalex(json.loads(Path(a.openalex_json).read_text(encoding="utf-8")))
        else:
            oa = fetch_openalex(cfg.get("openalex_authors", []), cfg.get("mailto", ""))
        status["openalex"] = "ok"
    except Exception as e:
        oa = [x for x in prev.get("items", []) if "openalex" in x.get("sources", [])]
        status["openalex"] = "error — kept previous data"
        log("OpenAlex:", e)
    log("OpenAlex:", status["openalex"], "|", len(oa), "items")

    items = merge(oa, scholar.get("items", []))
    if not items:
        log("Nothing fetched and nothing cached — leaving the file unchanged.")
        return 0

    st = scholar.get("stats") or {}
    profile = {
        "scholar": "https://scholar.google.com/citations?user=%s" % cfg["scholar_user"] if cfg.get("scholar_user") else "",
        "openalex": ["https://openalex.org/%s" % x for x in cfg.get("openalex_authors", [])],
        "citations": st.get("citations", sum(x.get("citations", 0) for x in items)),
        "h_index": st.get("h_index", h_index([x.get("citations", 0) for x in items])),
        "i10_index": st.get("i10_index", sum(1 for x in items if x.get("citations", 0) >= 10)),
        "stats_source": "Google Scholar" if st else "OpenAlex",
    }
    data = {"profile": profile, "items": items, "scholar_cache": scholar}

    def comparable(d):
        d = json.loads(json.dumps(d))
        (d.get("scholar_cache") or {}).pop("fetched", None)
        return json.dumps(d, sort_keys=True)

    old = {k: prev.get(k) for k in ("profile", "items", "scholar_cache")}
    if comparable(old) == comparable(data):
        log("No changes.")
        return 0
    data = {"updated": dt.date.today().isoformat(), "status": status, **data}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(PREFIX + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    log("Wrote", out_path, "with", len(items), "publications")
    return 0


if __name__ == "__main__":
    sys.exit(main())
