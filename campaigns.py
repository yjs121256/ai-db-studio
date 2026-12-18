"""Campaign data adapters. Only enable server-side publication with permission."""
import csv
import re
from datetime import datetime, timezone, timedelta
from io import StringIO
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen
from http.client import HTTPSConnection

from bs4 import BeautifulSoup

KST = timezone(timedelta(hours=9))
DB = "디비센스"
TEN = "텐핑"
SITES = {DB: "https://dbsense.kr/m/sub/camp/camp_cpa.html", TEN: "https://tenping.kr/"}
DB_LIST = "https://dbsense.kr/pc/camp/camp_cpa.html"
TOPICS = {"home": "인테리어", "dental": "임플란트", "car": "장기렌[트터]",
          "water": "정수기", "law": "개인회생"}


def private_rates(endpoint, token):
    if not re.fullmatch(r"https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev/rates", endpoint):
        raise ValueError("Unexpected endpoint")
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ValueError("Invalid token")
    conn = HTTPSConnection(urlsplit(endpoint).hostname, timeout=6)
    try:
        conn.request("GET", "/rates", headers={"Authorization": "Bearer " + token})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Unavailable")
        stamp = datetime.fromisoformat(response.getheader("X-Synced-At").replace("Z", "+00:00"))
        raw = response.read(500001)
        now = datetime.now(KST)
        if len(raw) > 500000 or not timedelta() <= now - stamp < timedelta(minutes=10):
            raise ValueError("Stale")
        return parse_feed(raw.decode("utf-8-sig"), now), stamp.astimezone(KST)
    finally:
        conn.close()


def read_source(url):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS required")
    with urlopen(url, timeout=6) as response:
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000 or urlsplit(response.url).scheme != "https":
            raise ValueError("Invalid response")
        return raw.decode("utf-8-sig")


def parse_db(html):
    items = {}
    for card in BeautifulSoup(html, "html.parser").select("article.ad_cpa"):
        anchor, title, price = (card.select_one(s) for s in ("a[href]", ".info h4", ".info .cost"))
        if not (anchor and title and price):
            continue
        code = parse_qs(urlsplit(anchor["href"]).query).get("sid", [""])[0]
        amount = re.match(r"^CPA\s*([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*)\s*원", price.get_text(" ", strip=True))
        if not amount or not re.fullmatch(r"[\w-]+", code):
            continue
        name = title.get_text(" ", strip=True)
        topic = next((k for k, pattern in TOPICS.items() if re.search(pattern, re.sub(r"\s", "", name))), "")
        remaining = re.search(r"오늘잔여\s*([\d,]+)", card.get_text(" ", strip=True))
        items[code] = dict(code=code, name=name, topic=topic, price=int(amount[1].replace(",", "")),
                           remaining=remaining[1] if remaining else "미표시", change=None)
    if not items:
        raise ValueError("No CPA cards")
    return list(items.values())


def parse_feed(text, now):
    rows = {}
    for row in csv.DictReader(StringIO(text)):
        code = row["campaign_id"].strip()
        name = row["name"].strip()
        topic = row["id"].strip()
        stamp = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
        if not stamp.tzinfo or not timedelta(0) <= now - stamp <= timedelta(minutes=10):
            continue
        change = int(row["change"]) if row.get("change") else None
        amount = int(row["price"])
        if (not code or not name or code in rows or not 0 < amount <= 10_000_000
                or (topic and topic not in TOPICS)):
            raise ValueError("Invalid campaign")
        rows[code] = dict(code=code, name=name, topic=topic, price=amount, change=change,
                          remaining=row.get("remaining") or "미표시", updated=stamp.astimezone(KST))
    if not rows:
        raise ValueError("No current prices")
    return list(rows.values())
