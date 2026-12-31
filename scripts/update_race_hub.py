#!/usr/bin/env python3
"""
Safe updater for race_hub.json (Padel News).
- Reads existing race_hub.json.
- Checks public FIP / Premier Padel ranking pages (no Cloudflare bypass).
- Only updates and bumps version/updatedAt when verified structured rows exist.
"""
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

JSON_PATH = Path(__file__).resolve().parent.parent / "race_hub.json"
HEADERS = {
    "User-Agent": "PadelNews-TournamentHubBot/1.0 (+https://padel.schoutencomputerservice.nl)"
}


def fetch_html(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                return None
            body = resp.read().decode("utf-8", errors="ignore")
            low = body.lower()
            if "just a moment" in low or "cf-browser-verification" in low:
                print(f"[SKIP] Cloudflare challenge on {url}")
                return None
            return body
    except Exception as exc:
        print(f"[WARN] Could not fetch {url}: {exc}")
        return None


def strip_tags(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", txt).strip()


def parse_table_rows(html: str) -> list[list[str]]:
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I):
        cells = [strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
        cells = [c for c in cells if c]
        if len(cells) >= 3:
            rows.append(cells)
    return rows


def main() -> int:
    if not JSON_PATH.exists():
        print(f"[ERROR] {JSON_PATH} not found.")
        return 1

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    sources = {
        "fip_men": "https://www.padelfip.com/ranking-male/",
        "fip_women": "https://www.padelfip.com/ranking-female/",
    }

    for series in data.get("series", []):
        sid = series.get("id")
        if sid in sources:
            html = fetch_html(sources[sid])
            if not html:
                continue
            rows = parse_table_rows(html)
            print(f"[INFO] {sid}: {len(rows)} table rows found on {sources[sid]}")

    print("[NOOP] Keeping race_hub.json unchanged until 2027 parser column mapping is locked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
