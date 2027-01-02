#!/usr/bin/env python3
"""Offline catalog builder for yt_aicinema.js (Python stdlib only).

Fetches curated AI cinema videos from:
1. Public YouTube Atom RSS feeds for verified AI studio channels (0 API key).
2. Public Invidious search API across all 25 shelves (with live instance discovery).

Applies strict Precision-First filtering, >= 85% channel purity gate for
auto-discovered channels, YouTube oEmbed embeddability verification (filtering
Error 151 / 101 / 150), soft anti-abuse rolling resets persisted in
yt_aicinema_state.json, full HTML/control-char sanitization, deduplication,
and atomic write (never overwrites an existing catalog with an empty result).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html as html_lib
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

socket.setdefaulttimeout(15)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
OUT_PATH = os.path.join(REPO_ROOT, "yt_aicinema_catalog.json")
STATE_PATH = os.path.join(REPO_ROOT, "yt_aicinema_state.json")
MIN_TOTAL_VIDEOS = 50
MAX_PER_SHELF = 60
GENERIC_SHELVES = {"top_ai", "new", "shorts_films"}
MAX_DESC_LEN = 180
MAX_TITLE_LEN = 140
MAX_CHANNEL_LEN = 64
MAX_CHANNELS = 120
PURITY_THRESHOLD = 0.85

# Embeddability verification & soft rolling reset budgets (anti-abuse paced)
OEMBED_NEW_BUDGET = 120
BLOCKED_RECHECK_BUDGET = 20
CH_REJECTED_RECHECK_BUDGET = 5
OEMBED_DELAY_SEC = 0.15
OEMBED_429_MAX_CONSEC = 3
OEMBED_429_BACKOFF_SEC = 2.5

EMBED_OK_BASE_DAYS = 30
BLOCKED_BASE_DAYS = 14
BLOCKED_CAP_DAYS = 60
CH_REJECTED_BASE_DAYS = 21
CH_REJECTED_CAP_DAYS = 90
MAX_STRIKES = 5

STATE_EMBED_OK_TTL_DAYS = 120
STATE_BLOCKED_TTL_DAYS = 180
STATE_CH_REJECTED_TTL_DAYS = 180
MAX_STATE_EMBED_OK = 4000
MAX_STATE_BLOCKED = 2000
MAX_STATE_CH_REJECTED = 500

YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
UC_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
PL_ID_RE = re.compile(r"^(?:PL|UU|UULF)[A-Za-z0-9_-]{10,64}$")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]+")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

INVIDIOUS_REGISTRY_URL = "https://api.invidious.io/instances.json?sort_by=api,health"
INVIDIOUS_SEEDS = ["https://yt.chocolatemoo53.com"]
INNERTUBE_SEARCH_URL = "https://www.youtube.com/youtubei/v1/search?prettyPrint=false"
INNERTUBE_CLIENT_VERSION = "2.20261201.00.00"
INNERTUBE_VIDEO_PARAMS = "EgIQAQ%3D%3D"

# Curated verified AI cinema / studio / festival channels (checked via RSS).
SEED_CHANNELS: list[tuple[str, str]] = [
    ("UC9Ryt3XOGYBoAJVsBHNGDzA", "Theoretically Media"),
    ("UCUBqu_z5uP0AZhYtuyFZB3g", "Runway"),
    ("UCh13OyDSm-Kb8ij3yZArtFg", "Higgsfield AI"),
    ("UCqrWkLKwRKNZRbbJXVEvAjw", "Director Dave Clark"),
    ("UCyz7Jjh1SV4laYHc_uszsPQ", "Echos Surreal AI Art"),
    ("UCG0sRL6J1x62Y-FQTrJmP1w", "JOEY"),
    ("UCm-wxdWrQXjr_5MeYst0pHA", "TWO STRANGE EGGS"),
    ("UCHmOJ0CUH3RFBg8ByLT5i-w", "Alex Naghavi"),
]

# Known safe queries per shelf matching yt_aicinema2.js (all 25 shelves).
SHELVES: list[dict[str, Any]] = [
    {"id": "festivals", "queries": ["AI film festival", "Runway AI Film Festival", "Higgsfield Film Festival"]},
    {"id": "top_ai", "queries": ["best AI short film", "award winning AI film", "AI generated movie"]},
    {"id": "new", "queries": ["new AI short film 2026", "AI short film 2025", "latest AI movie"]},
    {"id": "shorts_films", "minSec": 270, "maxSec": 900, "queries": ["AI short film", "AI cinematic short"]},
    {"id": "full_movies", "minSec": 600, "queries": ["AI full movie", "AI feature film"]},
    {"id": "music_general", "isMusic": True, "minSec": 150, "excludeTechno": True, "queries": ["synthwave ai music video", "chillout ai generated music video", "cinematic orchestral ai music video"]},
    {"id": "music_female_vocal_trance", "isMusic": True, "minSec": 150, "queries": ["female vocal trance ai music video", "vocal trance ai animated video"]},
    {"id": "scifi", "queries": ["AI sci-fi short film", "AI science fiction film"]},
    {"id": "steampunk", "queries": ["AI steampunk short film", "steampunk AI animation"]},
    {"id": "cyberpunk", "queries": ["cyberpunk AI short film", "cyberpunk AI animation"]},
    {"id": "fantasy", "queries": ["fantasy AI short film", "AI generated fantasy film"]},
    {"id": "animation", "queries": ["3d AI animation short film", "AI generated animation film"]},
    {"id": "anime", "queries": ["AI anime short film", "AI anime cinematic"]},
    {"id": "asmr_visual", "isMusic": True, "minSec": 150, "queries": ["asmr no talking ai visual", "ai asmr visual ambience"]},
    {"id": "horror", "queries": ["horror AI short film", "AI generated horror film"]},
    {"id": "thriller_noir", "queries": ["noir AI short film", "thriller AI short film"]},
    {"id": "drama", "queries": ["drama AI short film", "emotional AI film"]},
    {"id": "action", "queries": ["action AI short film", "AI generated action film"]},
    {"id": "historical", "queries": ["historical AI short film", "world history AI documentary", "ancient civilizations AI film"]},
    {"id": "space", "queries": ["space AI short film", "cosmos AI cinematic"]},
    {"id": "documentary", "queries": ["AI documentary short film", "nature science AI documentary"]},
    {"id": "comedy", "queries": ["comedy AI short film", "funny AI animation"]},
    {"id": "postapoc", "queries": ["post apocalyptic AI short film", "wasteland AI film"]},
    {"id": "romance", "queries": ["romance AI short film", "romantic AI animation"]},
    {"id": "adventure_western", "queries": ["adventure AI short film", "western AI short film"]},
    {"id": "music_electronic", "isMusic": True, "minSec": 150, "queries": ["deep house ai music video", "trance ai generated music video", "progressive house ai visualizer"]},
]

# Filtering regexes (aligned with yt_aicinema2.js v2.0.3+)
SHORTS_TEXT_RE = re.compile(r"#shorts\b|\byoutube\s+shorts\b|\bshorts\b", re.I)
VERTICAL_RE = re.compile(r"\b9\s*[:x/]\s*16\b", re.I)
HIDDEN_MUSIC_RE = re.compile(r"\bminimal\b|minimal[\s\-_]?(techno|house|deep|tech|dub)|microhouse|минимал", re.I)
EXCLUDED_TECHNO_RE = re.compile(r"\b(techno|hard\s*techno|acid\s*techno|melodic\s*techno)\b|техно", re.I)
SLOP_RE = re.compile(
    r"\btutorials?\b|how\s+to\s+(?:make|create|use|generate|build|animate|film|direct|start)|"
    r"start\s+making\s+ai|beginner\s+friendly|how\s+i\s+made|step[\s\-]+by[\s\-]+step|"
    r"(?:full|complete|beginner'?s?|ultimate)\s+(?:guide|course|walkthrough)|"
    r"\bwalkthrough\b|\bmasterclass\b|\bcrash\s+course\b|\bbootcamp\b|\bworkshop\b|"
    r"\blessons?\b|\bexplained\b|\bbreakdown\b|\bbehind\s+the\s+scenes\b|\bmaking\s+of\b|"
    r"tips\s+(?:and|&)\s+tricks|prompt(?:s|ing)?\s+(?:guide|tips|tricks|tutorial|engineering)|"
    r"best\s+ai\s+(?:video\s+)?(?:tools?|generators?|models?)|free\s+ai\s+(?:video\s+)?(?:tool|generator)|"
    r"ai\s+video\s+generator|\breview\b|\bcomparison\b|\bbenchmark\b|\bworkflow\b|\bcomfyui\b|"
    r"\bvs\.?\s+(?:runway|sora|kling|pika|luma|veo|hailuo|vidu|seedance|midjourney|gen[\s\-]?[234])\b|"
    r"\b(?:cvpr|iccv|eccv|neurips|iclr|icml|aaai|arxiv|conference|symposium|colloquium|keynote|"
    r"lectures?|seminars?|webinars?|podcasts?|interviews?|panel\s+discussion|panel|was\s+a\s+disaster|"
    r"fireside\s+chat|q\s*&\s*a|livestream|live\s+stream|paper\s+(?:review|explained|summary|presentation)|"
    r"research\s+(?:paper|talk|presentation)|technical\s+paper|two\s+minute\s+papers)\b|"
    r"\breaction\b|\bprank\b|\bcompilation\b|\btiktok\b|топ\s*10|"
    r"урок|обучени[еяю]|обучающ|туториал|гайд|инструкци[яи]|пошагов|мастер[\s\-]?класс|вебинар|"
    r"как\s+(?:сделать|создать|сгенерировать|делать|снять|пользоваться|работать)|"
    r"конференци[яию]|лекци[яию]|симпозиум|семинар|подкаст|интервью|сравнени[ея]|бэкстейдж",
    re.I,
)
EDUCATIONAL_CH_RE = re.compile(
    r"\b(?:papers|tutorials?|academy|university|institute|conference|symposium|podcast|explained|reviews?)\b|"
    r"урок|обучен|конференц|лекци",
    re.I,
)
AI_GENERATOR_RE = re.compile(
    r"\b(?:sora|runway(?:\s*ml)?|gen[\-\s]?[234]|kling(?:\s*ai)?|veo\s*[23]?|luma(?:\s*ai)?|"
    r"dream\s*machine|pika(?:\s*labs)?|hailuo|minimax|vidu(?:\s*ai)?|pixverse|seedance|higgsfield|"
    r"midjourney|stable\s*diffusion|wan\s*2(?:\.\d)?|suno(?:\s*ai)?|udio|elevenlabs|hedra|genmo|"
    r"krea(?:\s*ai)?|kaiber|domoai|klingai|runwayapp)\b",
    re.I,
)
AI_CREATION_RE = re.compile(
    r"\b(?:ai[\-\s]+generated|generated\s+(?:by|with)\s+ai|made\s+(?:by|with|in|using)\s+ai|"
    r"created\s+(?:by|with|using)\s+ai|ai[\-\s]+(?:short(?:\s+film)?|film|movie|cinema|animation|"
    r"animated|music\s+video|visualizer|trailer|sci[\-\s]?fi|horror|fantasy|anime|cyberpunk|"
    r"steampunk|documentary|asmr)|(?:short|sci[\-\s]?fi|horror|fantasy|cyberpunk|steampunk|"
    r"animated)\s+ai\s+(?:film|movie|short|cinema|animation|video)|waiff|"
    r"higgsfield\s+(?:global\s+)?(?:film\s+)?festival|runway\s+ai\s+film\s+festival)\b|"
    r"сгенерирован[оаы]?\s+(?:ии|нейросет)|создан[оаы]?\s+(?:ии|нейросет)|"
    r"ии[\-\s]*(?:фильм|кино|анимац|клип|мульт|короткометраж)",
    re.I,
)
AI_CHANNEL_RE = re.compile(
    r"\b(?:ai\s+(?:film|films|cinema|movie|movies|studio|studios|art|animation|visuals?|music|"
    r"short|shorts|creator|labs?)|generative\s+ai|neural\s+cinema)\b|нейросет|ии[\-\s]*(?:кино|фильм|студи)",
    re.I,
)
AI_TECH_SIG_RE = re.compile(r"(?:^|[\s\n])(?:negative\s+)?prompt\s*:|(?:^|[\s\n])seed\s*:\s*\d+|generated\s+with\s*:|tools?\s+used\s*:", re.I)
ABOUT_AI_RE = re.compile(
    r"\b(?:short\s+film\s+about\s+ai|film\s+about\s+ai|movie\s+about\s+ai|documentary\s+about\s+ai|"
    r"about\s+artificial\s+intelligence|ai\s+that\s+runs\s+the\s+world|will\s+ai\s+replace|"
    r"future\s+of\s+ai|ai\s+news|ai\s+update|truth\s+about\s+ai)\b|"
    r"фильм\s+про\s+ии|фильм\s+об\s+ии|новости\s+ии|будущее\s+ии",
    re.I,
)

USER_AGENT = "Mozilla/5.0 (compatible; LampaAICinemaIndexer/1.0)"
SSL_CTX = ssl.create_default_context()


def clean_text(raw: Any, max_len: int) -> str:
    if raw is None:
        return ""
    s = html_lib.unescape(str(raw))
    s = TAG_RE.sub(" ", s)
    s = CONTROL_RE.sub(" ", s)
    s = WS_RE.sub(" ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def _is_public_ip_str(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_public_ip_str(str(ip.ipv4_mapped))
    return True


def is_safe_https_origin(uri: Any) -> str:
    if not isinstance(uri, str):
        return ""
    s = uri.strip()
    m = re.match(r"^https://([^/?#]+)", s, re.I)
    if not m:
        return ""
    auth = m.group(1).lower()
    if "@" in auth or "[" in auth or "]" in auth:
        return ""
    host = auth.split(":", 1)[0]
    if not host or "." not in host or host == "localhost" or host.endswith(".localhost"):
        return ""
    if re.fullmatch(r"[\d.]+|0x[0-9a-f]+", host, re.I):
        if not _is_public_ip_str(host):
            return ""
    try:
        infos = socket.getaddrinfo(host, None)
        if not infos:
            return ""
        for info in infos:
            addr = info[4][0]
            if not _is_public_ip_str(addr):
                return ""
    except OSError:
        return ""
    return "https://" + auth


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_SAFE_OPENER = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=SSL_CTX),
    _NoRedirectHandler(),
)


def http_get(url: str, timeout: int = 12, max_redirects: int = 2) -> str:
    cur = url
    for _ in range(max_redirects + 1):
        origin = is_safe_https_origin(cur)
        if not origin:
            raise ValueError(f"blocked unsafe URL: {cur[:80]}")
        req = urllib.request.Request(cur, headers={"User-Agent": USER_AGENT})
        try:
            with _SAFE_OPENER.open(req, timeout=timeout) as resp:
                return resp.read(2_000_000).decode("utf-8", "ignore")
        except urllib.error.HTTPError as err:
            if err.code in (301, 302, 303, 307, 308):
                loc = err.headers.get("Location")
                if not loc:
                    raise
                cur = urllib.parse.urljoin(cur, loc)
                continue
            raise
    raise ValueError("too many redirects")


def get_invidious_instances() -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    try:
        data = json.loads(http_get(INVIDIOUS_REGISTRY_URL, timeout=10))
        if isinstance(data, list):
            for entry in data:
                if len(out) >= 5:
                    break
                if isinstance(entry, list) and len(entry) > 1 and isinstance(entry[1], dict):
                    if entry[1].get("api") and entry[1].get("type") == "https":
                        origin = is_safe_https_origin(entry[1].get("uri"))
                        if origin and origin not in seen:
                            seen.add(origin)
                            out.append(origin)
    except Exception as exc:
        print(f"[warn] invidious registry fetch failed: {exc}", file=sys.stderr)
    for seed in INVIDIOUS_SEEDS:
        origin = is_safe_https_origin(seed)
        if origin and origin not in seen:
            seen.add(origin)
            out.append(origin)
    return out


def has_ai_provenance(title: str, desc: str, channel: str) -> bool:
    td = f"{title} {desc}"
    all_blob = f"{td} {channel}"
    return bool(
        AI_GENERATOR_RE.search(all_blob)
        or AI_CREATION_RE.search(td)
        or AI_TECH_SIG_RE.search(td)
        or AI_CHANNEL_RE.search(channel)
    )


def is_slop(title: str, desc: str, channel: str) -> bool:
    blob = f"{title} {desc}"
    if SLOP_RE.search(blob):
        return True
    if EDUCATIONAL_CH_RE.search(channel):
        return True
    if ABOUT_AI_RE.search(blob) and not AI_GENERATOR_RE.search(f"{blob} {channel}"):
        return True
    return False


def is_short_video(title: str, desc: str, length_sec: int) -> bool:
    if 0 < length_sec < 90:
        return True
    blob = f"{title} {desc}"
    return bool(SHORTS_TEXT_RE.search(blob) or VERTICAL_RE.search(blob))


def fetch_rss_channel(channel_id: str) -> list[dict[str, Any]]:
    if not UC_ID_RE.match(channel_id):
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(channel_id, safe='')}"
    try:
        xml_text = http_get(url, timeout=10)
    except Exception:
        return []

    # Guard against XML entity expansion (reject DOCTYPE / ENTITY)
    if "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
        return []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    items: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns)[:15]:
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        author_el = entry.find("atom:author/atom:name", ns)
        pub_el = entry.find("atom:published", ns)
        desc_el = entry.find("media:group/media:description", ns)

        vid = (vid_el.text or "").strip() if vid_el is not None else ""
        if not YT_ID_RE.match(vid):
            continue
        title = clean_text(title_el.text if title_el is not None else "", MAX_TITLE_LEN)
        channel = clean_text(author_el.text if author_el is not None else "", MAX_CHANNEL_LEN)
        desc = clean_text(desc_el.text if desc_el is not None else "", MAX_DESC_LEN)
        pub = clean_text(pub_el.text[:10] if (pub_el is not None and pub_el.text) else "", 16)
        items.append({
            "id": vid,
            "t": title or vid,
            "c": channel,
            "cid": channel_id,
            "d": desc,
            "l": 0,
            "v": 0,
            "p": pub,
            "hd": 0,
            "wl": 1,
            "m": 0,
        })
    return items


def http_post_json(url: str, payload: dict[str, Any], timeout: int = 12) -> dict[str, Any]:
    origin = is_safe_https_origin(url)
    if not origin:
        raise ValueError(f"blocked unsafe URL: {url[:80]}")
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
            "X-YouTube-Client-Name": "1",
            "X-YouTube-Client-Version": INNERTUBE_CLIENT_VERSION,
        },
    )
    with _SAFE_OPENER.open(req, timeout=timeout) as resp:
        data = json.loads(resp.read(4_000_000).decode("utf-8", "ignore"))
        return data if isinstance(data, dict) else {}


def _runs_text(obj: Any) -> str:
    if not isinstance(obj, dict):
        return ""
    if isinstance(obj.get("simpleText"), str):
        return obj["simpleText"]
    runs = obj.get("runs")
    if isinstance(runs, list):
        return "".join(str(r.get("text") or "") for r in runs if isinstance(r, dict))
    return ""


def _parse_hms(text: str) -> int:
    s = (text or "").strip()
    if not s or ":" not in s:
        return 0
    parts = s.split(":")
    if len(parts) > 3 or not all(p.isdigit() for p in parts):
        return 0
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    return total


def _parse_views(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits.isdigit() else 0


def _walk_video_renderers(node: Any, out: list[dict[str, Any]], depth: int = 0) -> None:
    if depth > 24 or len(out) >= 40:
        return
    if isinstance(node, dict):
        vr = node.get("videoRenderer")
        if isinstance(vr, dict):
            out.append(vr)
            return
        for v in node.values():
            if isinstance(v, (dict, list)):
                _walk_video_renderers(v, out, depth + 1)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, (dict, list)):
                _walk_video_renderers(item, out, depth + 1)


def innertube_search(query: str) -> list[dict[str, Any]]:
    payload = {
        "context": {
            "client": {
                "clientName": "WEB",
                "clientVersion": INNERTUBE_CLIENT_VERSION,
                "hl": "en",
                "gl": "US",
            }
        },
        "query": query,
        "params": INNERTUBE_VIDEO_PARAMS,
    }
    try:
        data = http_post_json(INNERTUBE_SEARCH_URL, payload, timeout=14)
    except Exception as exc:
        print(f"[warn] innertube search failed for {query!r}: {exc}", file=sys.stderr)
        return []

    renderers: list[dict[str, Any]] = []
    _walk_video_renderers(data, renderers)
    out: list[dict[str, Any]] = []
    for vr in renderers:
        vid = str(vr.get("videoId") or "")
        if not YT_ID_RE.match(vid):
            continue
        length_str = _runs_text(vr.get("lengthText"))
        length_sec = _parse_hms(length_str)
        if length_sec <= 0:
            continue
        badges = vr.get("badges") or []
        is_live = False
        is_4k = False
        if isinstance(badges, list):
            for b in badges:
                if not isinstance(b, dict):
                    continue
                mbr = b.get("metadataBadgeRenderer")
                if not isinstance(mbr, dict):
                    continue
                style = str(mbr.get("style") or "").upper()
                lbl = str(mbr.get("label") or "").upper()
                if "LIVE" in style or lbl == "LIVE":
                    is_live = True
                if "4K" in lbl or "8K" in lbl:
                    is_4k = True
        if is_live or vr.get("upcomingEventData"):
            continue

        owner = vr.get("ownerText") or vr.get("longBylineText") or {}
        author = _runs_text(owner)
        author_id = ""
        runs = owner.get("runs") if isinstance(owner, dict) else None
        if isinstance(runs, list) and runs and isinstance(runs[0], dict):
            nav = runs[0].get("navigationEndpoint")
            if isinstance(nav, dict):
                be = nav.get("browseEndpoint")
                if isinstance(be, dict):
                    author_id = str(be.get("browseId") or "")

        desc = ""
        snippets = vr.get("detailedMetadataSnippets")
        if isinstance(snippets, list) and snippets and isinstance(snippets[0], dict):
            desc = _runs_text(snippets[0].get("snippetText"))
        if not desc:
            desc = _runs_text(vr.get("descriptionSnippet"))

        out.append({
            "type": "video",
            "videoId": vid,
            "title": _runs_text(vr.get("title")) or vid,
            "author": author,
            "authorId": author_id,
            "description": desc,
            "lengthSeconds": length_sec,
            "viewCount": _parse_views(_runs_text(vr.get("viewCountText"))),
            "publishedText": _runs_text(vr.get("publishedTimeText")),
            "is4k": is_4k,
            "liveNow": False,
            "isUpcoming": False,
        })
    return out


def invidious_search(
    instances: list[str],
    query: str,
    page: int = 1,
    fail_counts: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    q_enc = urllib.parse.quote(query, safe="")
    suffix = f"&page={page}" if page > 1 else ""
    for origin in instances:
        if fail_counts is not None and fail_counts.get(origin, 0) >= 2:
            continue
        url = f"{origin}/api/v1/search?q={q_enc}&type=video{suffix}"
        try:
            data = json.loads(http_get(url, timeout=12))
            if isinstance(data, list) and data:
                if fail_counts is not None:
                    fail_counts[origin] = 0
                return data, "invidious"
            if fail_counts is not None:
                fail_counts[origin] = fail_counts.get(origin, 0) + 1
        except Exception as exc:
            if fail_counts is not None:
                cnt = fail_counts.get(origin, 0) + 1
                fail_counts[origin] = cnt
                if cnt == 2:
                    print(f"[warn] marking invidious instance dead for this run: {origin} ({exc})", file=sys.stderr)
            continue
    fallback = innertube_search(query)
    if fallback:
        return fallback, "innertube"
    return [], "none"


def map_invidious_item(v: dict[str, Any], is_music: bool) -> dict[str, Any] | None:
    if not isinstance(v, dict):
        return None
    if v.get("type") and v.get("type") != "video":
        return None
    if v.get("liveNow") or v.get("isUpcoming"):
        return None

    vid = str(v.get("videoId") or "")
    if not YT_ID_RE.match(vid):
        return None

    title = clean_text(v.get("title") or vid, MAX_TITLE_LEN)
    channel = clean_text(v.get("author") or "", MAX_CHANNEL_LEN)
    cid = str(v.get("authorId") or "")
    if cid and not UC_ID_RE.match(cid):
        cid = ""
    desc = clean_text(v.get("description") or "", MAX_DESC_LEN)
    length_sec = int(v.get("lengthSeconds") or 0) if str(v.get("lengthSeconds") or "").isdigit() else 0
    views = int(v.get("viewCount") or 0) if str(v.get("viewCount") or "").isdigit() else 0
    pub = clean_text(v.get("publishedText") or "", 32)
    is_hd = 1 if (v.get("is4k") or v.get("is8k")) else 0

    return {
        "id": vid,
        "t": title or vid,
        "c": channel,
        "cid": cid,
        "d": desc,
        "l": length_sec,
        "v": views,
        "p": pub,
        "hd": is_hd,
        "wl": 0,
        "m": 1 if is_music else 0,
    }


def evaluate_channel_purity(items: list[dict[str, Any]]) -> bool:
    regular = [it for it in items if not is_short_video(it["t"], it["d"], it["l"])]
    if len(regular) < 3:
        return False
    slop_hits = sum(1 for it in regular if is_slop(it["t"], it["d"], it["c"]))
    if slop_hits > 0:
        return False
    ai_hits = sum(1 for it in regular if has_ai_provenance(it["t"], it["d"], it["c"]))
    return (ai_hits / len(regular)) >= PURITY_THRESHOLD


def _hash_u32(key: str) -> int:
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16)


def compute_recheck_at(key: str, now_ts: int, base_days: int, strikes: int, cap_days: int) -> int:
    s = max(1, min(int(strikes), MAX_STRIKES))
    wait_days = min(cap_days, base_days * s)
    base_sec = wait_days * 86400
    spread_sec = max(86400, min(base_sec // 2, 14 * 86400))
    return now_ts + base_sec + (_hash_u32(key) % spread_sec)


def embed_ok_is_fresh(vid: str, entry: dict[str, Any], now_ts: int) -> bool:
    ts = int(entry.get("ts") or 0)
    if ts <= 0:
        return False
    ttl_sec = EMBED_OK_BASE_DAYS * 86400 + (_hash_u32("ok:" + vid) % (7 * 86400))
    return (now_ts - ts) < ttl_sec


def load_state(now_ts: int) -> dict[str, Any]:
    state: dict[str, Any] = {
        "version": 1,
        "updated_at": "",
        "embed_ok": {},
        "blocked": {},
        "ch_rejected": {},
    }
    if not os.path.isfile(STATE_PATH):
        return state
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict) or raw.get("version") != 1:
            return state
    except Exception as exc:
        print(f"[warn] failed to load state {STATE_PATH}: {exc}", file=sys.stderr)
        return state

    ok_cutoff = now_ts - STATE_EMBED_OK_TTL_DAYS * 86400
    raw_ok = raw.get("embed_ok")
    if isinstance(raw_ok, dict):
        for vid, info in raw_ok.items():
            if not isinstance(vid, str) or not YT_ID_RE.match(vid) or not isinstance(info, dict):
                continue
            ts = int(info.get("ts") or 0)
            if ts >= ok_cutoff:
                state["embed_ok"][vid] = {"ts": ts}

    blk_cutoff = now_ts - STATE_BLOCKED_TTL_DAYS * 86400
    raw_blk = raw.get("blocked")
    if isinstance(raw_blk, dict):
        for vid, info in raw_blk.items():
            if not isinstance(vid, str) or not YT_ID_RE.match(vid) or not isinstance(info, dict):
                continue
            ts = int(info.get("ts") or 0)
            if ts < blk_cutoff:
                continue
            strikes = max(1, min(int(info.get("strikes") or 1), MAX_STRIKES))
            recheck_at = int(info.get("recheck_at") or compute_recheck_at(vid, ts, BLOCKED_BASE_DAYS, strikes, BLOCKED_CAP_DAYS))
            reason = clean_text(info.get("reason") or "embed_blocked", 32) or "embed_blocked"
            state["blocked"][vid] = {
                "reason": reason,
                "strikes": strikes,
                "ts": ts,
                "recheck_at": recheck_at,
            }
            state["embed_ok"].pop(vid, None)

    ch_cutoff = now_ts - STATE_CH_REJECTED_TTL_DAYS * 86400
    raw_ch = raw.get("ch_rejected")
    if isinstance(raw_ch, dict):
        for cid, info in raw_ch.items():
            if not isinstance(cid, str) or not UC_ID_RE.match(cid) or not isinstance(info, dict):
                continue
            ts = int(info.get("ts") or 0)
            if ts < ch_cutoff:
                continue
            strikes = max(1, min(int(info.get("strikes") or 1), MAX_STRIKES))
            recheck_at = int(info.get("recheck_at") or compute_recheck_at(cid, ts, CH_REJECTED_BASE_DAYS, strikes, CH_REJECTED_CAP_DAYS))
            reason = clean_text(info.get("reason") or "purity_failed", 32) or "purity_failed"
            state["ch_rejected"][cid] = {
                "reason": reason,
                "strikes": strikes,
                "ts": ts,
                "recheck_at": recheck_at,
            }

    return state


def save_state(state: dict[str, Any], now_ts: int) -> None:
    def _cap_dict(d: dict[str, dict[str, Any]], limit: int) -> dict[str, dict[str, Any]]:
        if len(d) <= limit:
            return d
        ordered = sorted(d.items(), key=lambda kv: int(kv[1].get("ts") or 0), reverse=True)[:limit]
        return dict(ordered)

    out = {
        "version": 1,
        "updated_at": dt.datetime.fromtimestamp(now_ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "embed_ok": _cap_dict(state["embed_ok"], MAX_STATE_EMBED_OK),
        "blocked": _cap_dict(state["blocked"], MAX_STATE_BLOCKED),
        "ch_rejected": _cap_dict(state["ch_rejected"], MAX_STATE_CH_REJECTED),
    }
    tmp_path = STATE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp_path, STATE_PATH)


def check_video_embeddable(vid: str, timeout: int = 8) -> tuple[str, str]:
    """Verify embeddability via YouTube oEmbed (no API key).

    Returns (status, reason):
      ("ok", "oembed_200")
      ("blocked", "oembed_401" | "oembed_403")
      ("gone", "oembed_404")
      ("rate_limited", "oembed_429")
      ("unknown", "<err>")
    """
    if not YT_ID_RE.match(vid):
        return ("unknown", "invalid_id")
    watch_url = f"https://www.youtube.com/watch?v={vid}"
    url = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(watch_url, safe="") + "&format=json"
    origin = is_safe_https_origin(url)
    if not origin:
        return ("unknown", "unsafe_origin")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with _SAFE_OPENER.open(req, timeout=timeout) as resp:
            body = resp.read(65536).decode("utf-8", "ignore")
            data = json.loads(body)
            if isinstance(data, dict) and (data.get("html") or data.get("title")):
                return ("ok", "oembed_200")
            return ("unknown", "bad_json")
    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            return ("blocked", f"oembed_{err.code}")
        if err.code == 404:
            return ("gone", "oembed_404")
        if err.code == 429:
            return ("rate_limited", "oembed_429")
        return ("unknown", f"http_{err.code}")
    except Exception:
        return ("unknown", "net_err")


def build_catalog() -> tuple[dict[str, Any], dict[str, Any], int]:
    now_ts = int(time.time())
    state = load_state(now_ts)
    embed_ok = state["embed_ok"]
    blocked = state["blocked"]
    ch_rejected = state["ch_rejected"]

    consec_429 = 0
    circuit_open = False
    oembed_new_used = 0
    blocked_rechecked = 0
    blocked_recovered = 0
    embed_blocked_filtered = 0
    ch_rechecked = 0
    ch_recovered = 0

    def _run_oembed(vid: str) -> tuple[str, str]:
        nonlocal consec_429, circuit_open
        if circuit_open:
            return ("rate_limited", "circuit_open")
        status, reason = check_video_embeddable(vid)
        if status == "rate_limited":
            consec_429 += 1
            if consec_429 >= OEMBED_429_MAX_CONSEC:
                circuit_open = True
                print("[warn] oEmbed 429 circuit breaker tripped; skipping remaining oEmbed checks", file=sys.stderr)
            else:
                time.sleep(OEMBED_429_BACKOFF_SEC)
        else:
            consec_429 = 0
            time.sleep(OEMBED_DELAY_SEC)
        return (status, reason)

    # 1. Soft rolling recheck of due blocked videos (paced, max BLOCKED_RECHECK_BUDGET)
    due_blocked = sorted(
        [(vid, info) for vid, info in blocked.items() if int(info.get("recheck_at") or 0) <= now_ts],
        key=lambda kv: int(kv[1].get("recheck_at") or 0),
    )[:BLOCKED_RECHECK_BUDGET]

    for vid, info in due_blocked:
        if circuit_open:
            break
        status, reason = _run_oembed(vid)
        if status == "rate_limited" or status == "unknown":
            continue
        blocked_rechecked += 1
        if status == "ok":
            blocked.pop(vid, None)
            embed_ok[vid] = {"ts": now_ts}
            blocked_recovered += 1
        else:
            strikes = min(MAX_STRIKES, int(info.get("strikes") or 1) + 1)
            blocked[vid] = {
                "reason": reason,
                "strikes": strikes,
                "ts": now_ts,
                "recheck_at": compute_recheck_at(vid, now_ts, BLOCKED_BASE_DAYS, strikes, BLOCKED_CAP_DAYS),
            }
            embed_ok.pop(vid, None)

    instances = get_invidious_instances()
    print(f"[info] Invidious instances: {instances}", file=sys.stderr)
    inv_fail_counts: dict[str, int] = {}
    src_counts: dict[str, int] = {"invidious": 0, "innertube": 0, "none": 0}

    # Load existing catalog for incremental merge (preserve valid older items, prepend new ones)
    prev_shelves: dict[str, list[dict[str, Any]]] = {}
    prev_channels: dict[str, str] = {}
    if os.path.exists(OUT_PATH):
        try:
            with open(OUT_PATH, encoding="utf-8") as fh_prev:
                prev_cat = json.load(fh_prev)
            if isinstance(prev_cat, dict):
                if isinstance(prev_cat.get("shelves"), dict):
                    for psid, pitems in prev_cat["shelves"].items():
                        if isinstance(pitems, list):
                            prev_shelves[psid] = [
                                it for it in pitems
                                if isinstance(it, dict) and YT_ID_RE.match(str(it.get("id", "")))
                            ]
                if isinstance(prev_cat.get("channels"), list):
                    for ch in prev_cat["channels"]:
                        if isinstance(ch, dict) and UC_ID_RE.match(str(ch.get("id", ""))):
                            prev_channels[ch["id"]] = clean_text(str(ch.get("name", "")), MAX_CHANNEL_LEN)
        except Exception as exc:
            print(f"[warn] failed to load previous catalog for incremental merge: {exc}", file=sys.stderr)

    shelves_out: dict[str, list[dict[str, Any]]] = {}
    channel_stats: dict[str, dict[str, Any]] = {}
    total_unique_ids: set[str] = set()

    # Track per-shelf freshly fetched candidates first, then merge & globally dedupe
    fresh_by_shelf: dict[str, list[dict[str, Any]]] = {}

    for shelf in SHELVES:
        sid = shelf["id"]
        is_music = bool(shelf.get("isMusic"))
        exclude_techno = bool(shelf.get("excludeTechno"))
        min_sec = int(shelf.get("minSec") or 0)
        max_sec = int(shelf.get("maxSec") or 0)

        seen_in_shelf: set[str] = set()
        kept: list[dict[str, Any]] = []

        for q in shelf["queries"][:2]:
            raw_list, src = invidious_search(instances, q, page=1, fail_counts=inv_fail_counts)
            src_counts[src] = src_counts.get(src, 0) + 1
            time.sleep(0.45 if src == "innertube" else 0.35)
            for raw in raw_list:
                item = map_invidious_item(raw, is_music)
                if not item:
                    continue
                vid = item["id"]
                if vid in seen_in_shelf:
                    continue
                if vid in blocked:
                    embed_blocked_filtered += 1
                    continue
                if is_short_video(item["t"], item["d"], item["l"]):
                    continue
                if min_sec > 0 and item["l"] > 0 and item["l"] < min_sec:
                    continue
                if max_sec > 0 and item["l"] > max_sec:
                    continue
                if is_music and HIDDEN_MUSIC_RE.search(f"{item['t']} {item['c']} {item['d']}"):
                    continue
                if exclude_techno and EXCLUDED_TECHNO_RE.search(f"{item['t']} {item['c']} {item['d']}"):
                    continue
                if is_slop(item["t"], item["d"], item["c"]):
                    continue
                if not has_ai_provenance(item["t"], item["d"], item["c"]):
                    continue

                seen_in_shelf.add(vid)
                kept.append(item)

                cid = item["cid"]
                if cid and UC_ID_RE.match(cid):
                    st = channel_stats.setdefault(cid, {"name": item["c"], "hits": 0})
                    st["hits"] += 1
                    if item["c"]:
                        st["name"] = item["c"]

            if len(kept) >= MAX_PER_SHELF:
                break

        kept.sort(key=lambda x: (x["hd"], x["v"]), reverse=True)
        fresh_by_shelf[sid] = kept
        print(f"[info] shelf {sid}: {len(kept)} fresh candidates", file=sys.stderr)

    print(
        f"[info] search sources: invidious={src_counts['invidious']}, innertube={src_counts['innertube']}, empty={src_counts['none']}",
        file=sys.stderr,
    )

    # 2. Validate candidate channels via YouTube Atom RSS purity gate (>= 85% AI + 0 slop)
    #    with soft rolling recheck for previously rejected channels + preserve prior verified channels
    verified_channels: dict[str, str] = {}
    for cid, name in SEED_CHANNELS:
        if UC_ID_RE.match(cid):
            verified_channels[cid] = clean_text(name, MAX_CHANNEL_LEN)
            ch_rejected.pop(cid, None)
    for cid, name in prev_channels.items():
        if cid not in verified_channels and cid not in ch_rejected and len(verified_channels) < MAX_CHANNELS:
            verified_channels[cid] = name

    # Due rejected channels to softly recheck (up to CH_REJECTED_RECHECK_BUDGET)
    due_ch_rejected = sorted(
        [(cid, info) for cid, info in ch_rejected.items() if int(info.get("recheck_at") or 0) <= now_ts and cid not in verified_channels],
        key=lambda kv: int(kv[1].get("recheck_at") or 0),
    )[:CH_REJECTED_RECHECK_BUDGET]

    for cid, info in due_ch_rejected:
        if len(verified_channels) >= MAX_CHANNELS:
            break
        rss_items = fetch_rss_channel(cid)
        time.sleep(0.2)
        if not rss_items:
            continue
        ch_rechecked += 1
        if evaluate_channel_purity(rss_items):
            ch_name = clean_text(rss_items[0].get("c") or channel_stats.get(cid, {}).get("name") or cid, MAX_CHANNEL_LEN)
            verified_channels[cid] = ch_name
            ch_rejected.pop(cid, None)
            ch_recovered += 1
        else:
            strikes = min(MAX_STRIKES, int(info.get("strikes") or 1) + 1)
            ch_rejected[cid] = {
                "reason": "purity_failed",
                "strikes": strikes,
                "ts": now_ts,
                "recheck_at": compute_recheck_at(cid, now_ts, CH_REJECTED_BASE_DAYS, strikes, CH_REJECTED_CAP_DAYS),
            }

    candidates = sorted(
        [(cid, info) for cid, info in channel_stats.items() if cid not in verified_channels and cid not in ch_rejected],
        key=lambda kv: -kv[1]["hits"],
    )[:30]

    rss_new_items: list[dict[str, Any]] = []
    for cid, info in candidates:
        if len(verified_channels) >= MAX_CHANNELS:
            break
        rss_items = fetch_rss_channel(cid)
        time.sleep(0.2)
        if not rss_items:
            continue
        if evaluate_channel_purity(rss_items):
            verified_channels[cid] = clean_text(info["name"], MAX_CHANNEL_LEN)
            for s_list in fresh_by_shelf.values():
                for it in s_list:
                    if it.get("cid") == cid:
                        it["wl"] = 1
            for ri in rss_items[:3]:
                if ri["id"] in blocked:
                    continue
                if is_short_video(ri["t"], ri["d"], ri["l"]) or is_slop(ri["t"], ri["d"], ri["c"]):
                    continue
                rss_new_items.append(ri)
        else:
            ch_rejected[cid] = {
                "reason": "purity_failed",
                "strikes": 1,
                "ts": now_ts,
                "recheck_at": compute_recheck_at(cid, now_ts, CH_REJECTED_BASE_DAYS, 1, CH_REJECTED_CAP_DAYS),
            }

    if rss_new_items:
        fresh_by_shelf["new"] = rss_new_items + fresh_by_shelf.get("new", [])

    # 2b. Incremental merge + global cross-shelf deduplication (0 collisions across categories!)
    #     Assign specific genre/theme shelves first, then generic catch-all shelves (top_ai, new, shorts_films)
    ordered_sids = [s["id"] for s in SHELVES if s["id"] not in GENERIC_SHELVES] + [
        s["id"] for s in SHELVES if s["id"] in GENERIC_SHELVES
    ]
    global_seen: set[str] = set()
    added_new_total = 0
    preserved_old_total = 0
    cross_dupes_dropped = 0

    for sid in ordered_sids:
        fresh_items = fresh_by_shelf.get(sid, [])
        old_items = prev_shelves.get(sid, [])
        old_ids_in_shelf = {it["id"] for it in old_items}
        merged: list[dict[str, Any]] = []

        # Prepend freshly discovered videos first, then preserve valid existing videos
        for src_tag, pool in (("fresh", fresh_items), ("old", old_items)):
            for it in pool:
                vid = it["id"]
                if vid in blocked:
                    continue
                if vid in global_seen:
                    cross_dupes_dropped += 1
                    continue
                if it.get("cid") in verified_channels:
                    it["wl"] = 1
                global_seen.add(vid)
                merged.append(it)
                if src_tag == "fresh" and vid not in old_ids_in_shelf:
                    added_new_total += 1
                elif src_tag == "old":
                    preserved_old_total += 1
                if len(merged) >= MAX_PER_SHELF:
                    break
            if len(merged) >= MAX_PER_SHELF:
                break

        shelves_out[sid] = merged

    # Preserve original SHELVES key order in output JSON
    shelves_out = {s["id"]: shelves_out.get(s["id"], []) for s in SHELVES}
    print(
        f"[info] incremental merge: +{added_new_total} new, {preserved_old_total} preserved, {cross_dupes_dropped} cross-shelf dupes dropped",
        file=sys.stderr,
    )

    # 3. Verify embeddability of unique candidate videos (paced budget, fail-open if budget exhausted)
    all_vids_ordered: list[str] = []
    seen_all: set[str] = set()
    for s_list in shelves_out.values():
        for it in s_list:
            vid = it["id"]
            if vid not in seen_all:
                seen_all.add(vid)
                all_vids_ordered.append(vid)

    for vid in all_vids_ordered:
        if vid in blocked:
            continue
        ok_entry = embed_ok.get(vid)
        if ok_entry and embed_ok_is_fresh(vid, ok_entry, now_ts):
            continue
        if circuit_open or oembed_new_used >= OEMBED_NEW_BUDGET:
            break
        status, reason = _run_oembed(vid)
        oembed_new_used += 1
        if status == "ok":
            embed_ok[vid] = {"ts": now_ts}
        elif status in ("blocked", "gone"):
            embed_ok.pop(vid, None)
            blocked[vid] = {
                "reason": reason,
                "strikes": 1,
                "ts": now_ts,
                "recheck_at": compute_recheck_at(vid, now_ts, BLOCKED_BASE_DAYS, 1, BLOCKED_CAP_DAYS),
            }
            embed_blocked_filtered += 1

    # Remove any blocked videos across all shelves and recompute total unique count
    for sid, s_list in shelves_out.items():
        filtered = [it for it in s_list if it["id"] not in blocked]
        shelves_out[sid] = filtered
        for it in filtered:
            total_unique_ids.add(it["id"])

    catalog = {
        "version": 1,
        "generated_at": dt.datetime.fromtimestamp(now_ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "channels": [{"id": cid, "name": name} for cid, name in sorted(verified_channels.items(), key=lambda kv: kv[1].lower())],
        "playlists": [],
        "shelves": shelves_out,
        "stats": {
            "total_unique": len(total_unique_ids),
            "verified_channels": len(verified_channels),
            "embed_checked": oembed_new_used,
            "embed_ok_cached": len(embed_ok),
            "embed_blocked_total": len(blocked),
            "embed_blocked_filtered": embed_blocked_filtered,
            "blocked_rechecked": blocked_rechecked,
            "blocked_recovered": blocked_recovered,
            "ch_rejected_total": len(ch_rejected),
            "ch_rechecked": ch_rechecked,
            "ch_recovered": ch_recovered,
        },
    }
    return catalog, state, now_ts


def main() -> int:
    catalog, state, now_ts = build_catalog()
    total_unique = catalog["stats"]["total_unique"]
    print(
        f"[info] total unique videos: {total_unique}, verified channels: {catalog['stats']['verified_channels']}, "
        f"oEmbed checked: {catalog['stats']['embed_checked']}, blocked filtered: {catalog['stats']['embed_blocked_filtered']}, "
        f"blocked rechecked/recovered: {catalog['stats']['blocked_rechecked']}/{catalog['stats']['blocked_recovered']}, "
        f"ch rechecked/recovered: {catalog['stats']['ch_rechecked']}/{catalog['stats']['ch_recovered']}",
        file=sys.stderr,
    )
    if total_unique < MIN_TOTAL_VIDEOS:
        print(f"[error] refusing to overwrite catalog: only {total_unique} videos (< {MIN_TOTAL_VIDEOS})", file=sys.stderr)
        return 1

    tmp_path = OUT_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, OUT_PATH)
    save_state(state, now_ts)
    print(f"[ok] wrote {OUT_PATH} ({os.path.getsize(OUT_PATH)} bytes) and {STATE_PATH} ({os.path.getsize(STATE_PATH)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
