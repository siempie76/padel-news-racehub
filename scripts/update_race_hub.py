#!/usr/bin/env python3
"""
Live weekly updater for race_hub.json (Padel News).
- Fetches official FIP Top 20 Men & Women rankings from https://www.padelfip.com/fip-rankings/
  (Card[0..9] + male table #11-#20, Card[10..19] + female table #11-#20; no Cloudflare bypass).
- Preserves existing 2027 calendar rounds, results, pastRaces, and known pair team labels.
- Only bumps version + updatedAt when verified ranking entries actually change.
"""
import html as html_lib
import json
import re
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

JSON_PATH = Path(__file__).resolve().parent.parent / "race_hub.json"
FIP_RANKINGS_URL = "https://www.padelfip.com/fip-rankings/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

COUNTRY_FLAGS = {
    "ESP": "🇪🇸",
    "ARG": "🇦🇷",
    "POR": "🇵🇹",
    "BRA": "🇧🇷",
    "ITA": "🇮🇹",
    "FRA": "🇫🇷",
    "SWE": "🇸🇪",
    "BEL": "🇧🇪",
    "NED": "🇳🇱",
    "GBR": "🇬🇧",
    "MEX": "🇲🇽",
    "CHI": "🇨🇱",
    "PAR": "🇵🇾",
    "URU": "🇺🇾",
    "GER": "🇩🇪",
    "AUT": "🇦🇹",
    "SUI": "🇨🇭",
    "UAE": "🇦🇪",
    "QAT": "🇶🇦",
    "USA": "🇺🇸",
    "JPN": "🇯🇵",
    "EGY": "🇪🇬",
    "RSA": "🇿🇦",
    "RUS": "🇷🇺",
    "POL": "🇵🇱",
    "DEN": "🇩🇰",
    "NOR": "🇳🇴",
    "FIN": "🇫🇮",
    "CRO": "🇭🇷",
    "CZE": "🇨🇿",
    "COL": "🇨🇴",
    "VEN": "🇻🇪",
    "PER": "🇵🇪",
    "ECU": "🇪🇨",
    "BOL": "🇧🇴",
    "MAR": "🇲🇦",
    "TUN": "🇹🇳",
    "KSA": "🇸🇦",
    "KUW": "🇰🇼",
    "HUN": "🇭🇺",
    "ROU": "🇷🇴",
    "SVK": "🇸🇰",
    "SLO": "🇸🇮",
    "EST": "🇪🇪",
    "LAT": "🇱🇻",
    "LTU": "🇱🇹",
    "UKR": "🇺🇦",
    "GRE": "🇬🇷",
    "TUR": "🇹🇷",
    "ISR": "🇮🇱",
    "AUS": "🇦🇺",
    "NZL": "🇳🇿",
    "CAN": "🇨🇦",
}

CARD_RE = re.compile(
    r'<div\s+class="ranking__player\s+player__card">(.*?)(?=<div\s+class="ranking__player\s+player__card">|</section>|</body>)',
    re.S | re.I,
)
RANK_RE = re.compile(r'class="player__rank"[^>]*>(.*?)</p>', re.S | re.I)
NAME_RE = re.compile(r'class="player__name"[^>]*>(.*?)</a>', re.S | re.I)
COUNTRY_RE = re.compile(r'class="player__country"[^>]*>(.*?)</p>', re.S | re.I)
POINTS_RE = re.compile(r'class="player__pointTNumber"[^>]*>(.*?)</span>', re.S | re.I)

TABLE_SECTION_RE = {
    "fip_men": re.compile(r'<div\s+class="table__col\s+table__male\s+next__20"[^>]*>(.*?)</table>', re.S | re.I),
    "fip_women": re.compile(r'<div\s+class="table__col\s+table__female\s+next__20"[^>]*>(.*?)</table>', re.S | re.I),
}
ROW_RE = re.compile(r'<tr\s+class="table__row">(.*?)</tr>', re.S | re.I)
ROW_RANK_RE = re.compile(r'class="table__cell\s+cell__rank"[^>]*>(.*?)</td>', re.S | re.I)
ROW_NAME_RE = re.compile(r'class="name"[^>]*>(.*?)</a>', re.S | re.I)
ROW_POINTS_RE = re.compile(r'class="table__cell\s+cell__points"[^>]*>(.*?)</td>', re.S | re.I)


def fetch_html(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                print(f"[WARN] HTTP {resp.status} for {url}")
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


def clean_text(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    txt = html_lib.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def norm_name(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name)
    ascii_only = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", ascii_only).strip().lower()


def lookup_team(rider: str, exact_teams: dict[str, str], token_teams: list[tuple[str, str]]) -> str:
    norm = norm_name(rider)
    if norm in exact_teams:
        return exact_teams[norm]
    for existing_norm, team in token_teams:
        if existing_norm in norm or norm in existing_norm:
            return team
    return "FIP Tour"


def parse_card_block(block: str) -> tuple[int, str, str, int] | None:
    rank_m = RANK_RE.search(block)
    name_m = NAME_RE.search(block)
    country_m = COUNTRY_RE.search(block)
    points_m = POINTS_RE.search(block)
    if not (rank_m and name_m and country_m and points_m):
        return None

    rank_digits = re.sub(r"\D", "", clean_text(rank_m.group(1)))
    pts_digits = re.sub(r"\D", "", clean_text(points_m.group(1)))
    if not rank_digits or not pts_digits:
        return None

    rider = clean_text(name_m.group(1))
    country_code = clean_text(country_m.group(1)).upper()[:3]
    if not rider or not country_code:
        return None

    return int(rank_digits), rider, country_code, int(pts_digits)


def parse_table_rows(section_html: str, limit: int = 10) -> list[tuple[int, str, str, int]]:
    rows = []
    for row_html in ROW_RE.findall(section_html):
        rank_m = ROW_RANK_RE.search(row_html)
        name_m = ROW_NAME_RE.search(row_html)
        country_m = COUNTRY_RE.search(row_html)
        points_m = ROW_POINTS_RE.search(row_html)
        if not (rank_m and name_m and country_m and points_m):
            continue

        rank_digits = re.sub(r"\D", "", clean_text(rank_m.group(1)))
        pts_digits = re.sub(r"\D", "", clean_text(points_m.group(1)))
        if not rank_digits or not pts_digits:
            continue

        rider = clean_text(name_m.group(1))
        country_code = clean_text(country_m.group(1)).upper()[:3]
        if not rider or not country_code:
            continue

        rows.append((int(rank_digits), rider, country_code, int(pts_digits)))
        if len(rows) >= limit:
            break
    return rows


def build_standings(
    raw_entries: list[tuple[int, str, str, int]],
    series_id: str,
    existing_standings: list[dict],
) -> list[dict]:
    if len(raw_entries) < 10 or raw_entries[0][0] != 1 or raw_entries[0][3] <= 0:
        print(f"[SKIP] {series_id}: validation failed (count={len(raw_entries)})")
        return []

    exact_teams = {
        norm_name(e.get("rider", "")): e["team"]
        for e in existing_standings
        if e.get("rider") and e.get("team") and e["team"] != "FIP Tour"
    }
    token_teams = list(exact_teams.items())

    leader_points = raw_entries[0][3]
    result = []
    for pos, rider, country_code, points in raw_entries[:20]:
        result.append({
            "position": pos,
            "rider": rider,
            "countryFlag": COUNTRY_FLAGS.get(country_code, "🌍"),
            "countryCode": country_code,
            "team": lookup_team(rider, exact_teams, token_teams),
            "points": points,
            "gapToLeader": points - leader_points,
            "seriesId": series_id,
        })
    return result


def main() -> int:
    if not JSON_PATH.exists():
        print(f"[ERROR] {JSON_PATH} not found.")
        return 1

    html = fetch_html(FIP_RANKINGS_URL)
    if not html:
        print("[NOOP] Could not fetch FIP rankings page; keeping race_hub.json unchanged.")
        return 0

    cards = CARD_RE.findall(html)
    if len(cards) < 20:
        print(f"[SKIP] Expected 20 top player cards (10 men + 10 women), found {len(cards)}.")
        return 0

    male_raw = [p for b in cards[:10] if (p := parse_card_block(b)) is not None]
    female_raw = [p for b in cards[10:20] if (p := parse_card_block(b)) is not None]

    male_table_m = TABLE_SECTION_RE["fip_men"].search(html)
    if male_table_m:
        male_raw.extend(parse_table_rows(male_table_m.group(1), limit=10))
    female_table_m = TABLE_SECTION_RE["fip_women"].search(html)
    if female_table_m:
        female_raw.extend(parse_table_rows(female_table_m.group(1), limit=10))

    parsed_by_series = {
        "fip_men": male_raw,
        "fip_women": female_raw,
    }

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    old_series_dump = json.dumps(data.get("series", []), sort_keys=True, ensure_ascii=False)

    for series in data.get("series", []):
        sid = series.get("id")
        if sid not in parsed_by_series:
            continue
        entries = build_standings(parsed_by_series[sid], sid, series.get("standings", []))
        if not entries:
            continue
        series["standings"] = entries
        series["standingsSeason"] = 2027
        series["standingsSubtitle"] = f"Official Top {len(entries)} • Updated Weekly via FIP"
        top3 = ", ".join(f"#{e['position']} {e['rider']} ({e['points']})" for e in entries[:3])
        print(f"[OK] {sid}: parsed {len(entries)} entries | Top 3: {top3}")

    new_series_dump = json.dumps(data.get("series", []), sort_keys=True, ensure_ascii=False)
    if new_series_dump != old_series_dump:
        data["version"] = max(int(data.get("version", 0)), 3) + 1
        data["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        JSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[UPDATED] race_hub.json -> version {data['version']} ({data['updatedAt']})")
    else:
        print("[NOOP] race_hub.json is already up to date.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
