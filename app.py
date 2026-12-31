#!/usr/bin/env python3
"""The Borderline Hunter — a Hack-mas 2026 personal agent.

It hunts two kinds of borders for its owner, a Web3 bug bounty hunter and
Hindi map-video creator:
  1. weird borders on maps  -> a ready-to-shoot 60-second Hinglish script
  2. security boundaries in code -> a bounty hunter's boundary checklist

Python 3 standard library only. No API key is required to run the demo:
GitHub data comes through the Sprites connector gateway when available
(the credential never enters the Sprite), and falls back to clearly
labelled sample data everywhere else.
"""

import hashlib
import html
import json
import os
import random
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from data import EN_ANOMALY, PLACES, PLACES_BY_SLUG

APP_DIR = Path(__file__).resolve().parent
DEFAULT_REPO = os.environ.get("BORDERLINE_REPO", "OpenZeppelin/openzeppelin-contracts")
MEMORY_PATH = Path(
    os.environ.get("BORDERLINE_MEMORY", str(APP_DIR / "borderline_memory.json"))
)
GATEWAY_TIMEOUT = float(os.environ.get("BORDERLINE_GATEWAY_TIMEOUT", "4"))
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

# --------------------------------------------------------------------------
# Map side: script, captions, title, hashtags, SVG card
# --------------------------------------------------------------------------


def caption_chunks(script, max_words=4):
    """Split a script into 2-5 word English-caption-sized chunks.

    The script itself is Roman Hinglish; chunks follow the owner's caption
    rhythm (short lower-third bursts). Punctuation is stripped per chunk.
    """
    chunks = []
    for sentence in re.split(r"[.!?]+", script):
        words = re.findall(r"[A-Za-z0-9'’\-]+", sentence)
        i = 0
        while i < len(words):
            size = min(max_words, len(words) - i)
            # Avoid a lonely 1-word tail chunk within a sentence.
            if len(words) - i == max_words + 1:
                size = 3
            chunks.append(" ".join(words[i : i + size]))
            i += size
    return [c for c in chunks if c]


def hashtags_for(place):
    base = ["#MapKiKahani", "#Geography", "#WeirdBorders", "#MapFacts", "#Shorts"]
    extra = []
    for tag in place.get("tags", []):
        extra.append("#" + "".join(part.capitalize() for part in tag.split("-")))
    name_tag = "#" + re.sub(r"[^A-Za-z0-9]", "", place["name"])
    seen, out = set(), []
    for tag in [name_tag] + extra + base:
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out[:8]


def generate_script(place):
    """Template Hinglish script. Complete and shootable with zero keys."""
    f1, f2, f3 = place["facts"]
    lines = [
        place["hook"],
        f"Ye hai {place['name']}, {place['region']} mein. "
        f"Map par dekho, {place['anomaly']}.",
        f"Pehli baat, {f1}",
        f"Dusri baat aur bhi interesting hai. {f2}",
        f"Aur teesri baat suno. {f3}",
        "Matlab border sirf ek line nahi hota, "
        "uske peeche history, galtiyan aur samjhote chhupe hote hain.",
        f"Toh ab samjhe, {place['name']} {place['anomaly_short']}?",
        "Aisi hi ajeeb border wali kahani roz chahiye, toh follow kar lo. "
        "Kal ek nayi border, ek nayi kahani.",
    ]
    script = " ".join(lines)
    words = len(script.split())
    title_anomaly = place["anomaly_short"].replace(" kyun ", " ")
    en_line = (
        f"Why is {place['name']} like this? "
        f"{EN_ANOMALY.get(place['slug'], 'A weird border story')} "
        f"in {place['region']}. Three facts, one strange border, "
        "and a story you will not forget."
    )
    return {
        "script": script,
        "word_count": words,
        # ~2.2 words/sec is a calm Hinglish shorts pace.
        "estimated_seconds": round(words / 2.2),
        "captions": caption_chunks(script),
        "captions_en": caption_chunks(en_line),
        "title": f"Kyun {place['name']} {title_anomaly}? 🤯",
        "hashtags": hashtags_for(place),
        "hook": place["hook"],
    }


def _seeded_points(slug, cx, cy, radius, count=11):
    rng = random.Random(hashlib.sha256(slug.encode()).hexdigest())
    points = []
    for i in range(count):
        angle = 2 * 3.141592653589793 * i / count
        r = radius * rng.uniform(0.55, 1.05)
        points.append((cx + r * 1.25 * _cos(angle), cy + r * 0.82 * _sin(angle)))
    return points


def _cos(x):
    import math

    return math.cos(x)


def _sin(x):
    import math

    return math.sin(x)


def svg_map_card(place, width=640, height=800):
    """Procedural map card in the owner's palette.

    Black background, white land with a thick black border, dark-blue
    water, green highlight region, red pin + arrow. Deterministic per
    place so the same place always renders the same card.
    """
    land = _seeded_points(place["slug"], width * 0.5, height * 0.46, width * 0.30)
    neighbour = _seeded_points(
        place["slug"] + "-neighbour", width * 0.82, height * 0.24, width * 0.20
    )
    highlight = _seeded_points(
        place["slug"] + "-highlight", width * 0.52, height * 0.48, width * 0.13
    )

    def poly(points):
        return " ".join(f"{x:.0f},{y:.0f}" for x, y in points)

    name = html.escape(place["name"].upper())
    region = html.escape(place["region"])
    hook = html.escape(place["hook"])
    # Wrap the hook crudely for the card.
    hook_lines, line = [], ""
    for word in hook.split():
        if len(line) + len(word) > 38:
            hook_lines.append(line.strip())
            line = ""
        line += word + " "
    if line.strip():
        hook_lines.append(line.strip())
    hook_svg = "".join(
        f'<text x="40" y="{height - 118 + i * 30}" class="hook">{l}</text>'
        for i, l in enumerate(hook_lines[:3])
    )
    return f"""<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Map card for {name}">
<style>
  .title {{ font: 800 54px system-ui, sans-serif; fill: #ffffff; letter-spacing: 1px; }}
  .region {{ font: 600 24px system-ui, sans-serif; fill: #9fd8ff; }}
  .hook {{ font: 600 25px system-ui, sans-serif; fill: #ffffff; }}
  .brand {{ font: 700 20px system-ui, sans-serif; fill: #ffd60a; letter-spacing: 3px; }}
</style>
<rect width="{width}" height="{height}" fill="#000000"/>
<rect x="18" y="18" width="{width - 36}" height="{height - 36}" rx="28" fill="#062a5e"/>
<circle cx="{width * 0.16:.0f}" cy="{height * 0.78:.0f}" r="90" fill="#0a3a7d"/>
<circle cx="{width * 0.9:.0f}" cy="{height * 0.62:.0f}" r="70" fill="#0a3a7d"/>
<polygon points="{poly(neighbour)}" fill="#cfd8dc" stroke="#000000" stroke-width="10" stroke-linejoin="round"/>
<polygon points="{poly(land)}" fill="#ffffff" stroke="#000000" stroke-width="12" stroke-linejoin="round"/>
<polygon points="{poly(highlight)}" fill="#22c55e" stroke="#000000" stroke-width="7" stroke-linejoin="round"/>
<line x1="{width * 0.18:.0f}" y1="{height * 0.66:.0f}" x2="{width * 0.84:.0f}" y2="{height * 0.26:.0f}" stroke="#ef4444" stroke-width="6" stroke-dasharray="14 10"/>
<circle cx="{width * 0.52:.0f}" cy="{height * 0.48:.0f}" r="17" fill="#ef4444" stroke="#ffffff" stroke-width="6"/>
<path d="M {width * 0.74:.0f} {height * 0.30:.0f} L {width * 0.56:.0f} {height * 0.44:.0f}" stroke="#ffd60a" stroke-width="10" stroke-linecap="round"/>
<path d="M {width * 0.56:.0f} {height * 0.44:.0f} l 34 -4 l -12 32 z" fill="#ffd60a"/>
<text x="40" y="86" class="brand">MAP KI KAHANI</text>
<text x="40" y="148" class="title">{name}</text>
<text x="40" y="186" class="region">{region}</text>
{hook_svg}
</svg>"""


# --------------------------------------------------------------------------
# Code side: boundary scorer + checklist
# --------------------------------------------------------------------------

# keyword -> (weight, boundary category)
BOUNDARY_KEYWORDS = {
    "auth": (5, "identity"),
    "authentication": (5, "identity"),
    "authorization": (6, "identity"),
    "permission": (6, "access-control"),
    "access control": (7, "access-control"),
    "accesscontrol": (7, "access-control"),
    "onlyowner": (7, "access-control"),
    "owner": (4, "access-control"),
    "admin": (5, "access-control"),
    "role": (4, "access-control"),
    "privilege": (6, "access-control"),
    "limit": (4, "limits"),
    "cap": (3, "limits"),
    "rate limit": (5, "limits"),
    "validation": (4, "validation"),
    "validate": (4, "validation"),
    "sanitize": (4, "validation"),
    "boundary": (5, "validation"),
    "bounds": (4, "validation"),
    "overflow": (6, "validation"),
    "upgrade": (6, "upgradeability"),
    "proxy": (6, "upgradeability"),
    "initialize": (6, "upgradeability"),
    "initializer": (6, "upgradeability"),
    "oracle": (6, "price"),
    "price feed": (6, "price"),
    "liquidation": (6, "money"),
    "liquidate": (6, "money"),
    "withdraw": (6, "money"),
    "deposit": (4, "money"),
    "mint": (6, "money"),
    "burn": (5, "money"),
    "transfer": (3, "money"),
    "signature": (6, "identity"),
    "nonce": (5, "identity"),
    "replay": (6, "identity"),
    "pause": (4, "access-control"),
    "blacklist": (5, "access-control"),
    "allowlist": (5, "access-control"),
    "whitelist": (5, "access-control"),
    "timelock": (5, "upgradeability"),
    "governance": (4, "upgradeability"),
}

CATEGORY_TESTS = {
    "identity": "Try calling it with no auth, expired auth, and another user's auth. Who is believed, and why?",
    "access-control": "Call it as a random unprivileged account first. Then as every role below the intended one.",
    "limits": "Test exactly at the limit, one above it, zero, and the maximum value. Limits break at the edges.",
    "validation": "Feed empty, oversized, negative/zero and malformed input. What is checked, and what is trusted?",
    "upgradeability": "Check who can upgrade/initialize, whether initialize can run twice, and what storage survives.",
    "price": "Ask what happens with a stale, zero, or manipulated price. Who profits if the price lies?",
    "money": "Follow the money in and out: can anyone withdraw/mint/burn more than they put in?",
}


def score_text(text):
    lowered = (text or "").lower()
    hits, categories, score = [], set(), 0
    for keyword, (weight, category) in BOUNDARY_KEYWORDS.items():
        if keyword in lowered:
            hits.append(keyword)
            categories.add(category)
            score += weight
    # Multi-category changes move more than one boundary: bonus.
    if len(categories) > 1:
        score += 3 * (len(categories) - 1)
    return {"score": score, "keywords": sorted(hits), "categories": sorted(categories)}


def score_change(change):
    scored = score_text(f"{change.get('title', '')} {change.get('body', '')}")
    return {**change, **scored}


def boundary_checklist(top):
    if not top:
        return [
            "No boundary-moving change flagged today. Widen the watchlist or lower the threshold tomorrow."
        ]
    categories = top.get("categories") or ["validation"]
    items = [
        f"What boundary moved? Read the diff for: {top['title']}",
        "Who can cross it now who could not before — and who lost access?",
    ]
    for category in categories:
        if category in CATEGORY_TESTS:
            items.append(CATEGORY_TESTS[category])
    items += [
        "Check prior audits, known issues and open PRs before rating severity (dedupe first).",
        "Write a coded PoC and run it locally before filing. No PoC, no report.",
        "If it is admin/governance-only or documented behaviour, cap it at Low/Info.",
    ]
    return items


# --------------------------------------------------------------------------
# GitHub via Sprites connector gateway (no token on the Sprite)
# --------------------------------------------------------------------------


def discover_gateway_base():
    """Return (gateway_base_url, how) or (None, reason).

    Order: explicit env base -> env connection id -> sprite-env discovery.
    The gateway attaches the stored GitHub credential server-side; this
    app never sends an Authorization header and never sees a token.
    """
    explicit = os.environ.get("BORDERLINE_GITHUB_GATEWAY_BASE", "").strip()
    if explicit:
        return explicit.rstrip("/"), "env:BORDERLINE_GITHUB_GATEWAY_BASE"
    connection_id = os.environ.get("GITHUB_CONNECTION_ID", "").strip()
    gateway_root = os.environ.get(
        "SPRITES_GATEWAY_BASE", "http://sprite.internal/v1/gateway"
    ).rstrip("/")
    if connection_id:
        return f"{gateway_root}/github/{connection_id}", "env:GITHUB_CONNECTION_ID"
    sprite_env = shutil.which("sprite-env")
    if sprite_env:
        try:
            out = subprocess.run(
                [sprite_env, "connectors", "find", "github"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            payload = json.loads(out.stdout or "{}")
            base = _find_gateway_base_url(payload)
            if base:
                return base.rstrip("/"), "sprite-env connectors find github"
        except Exception:
            pass
    return None, "gateway not configured (local demo)"


def _find_gateway_base_url(payload):
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key == "gateway_base_url" and isinstance(value, str) and value:
                return value
            found = _find_gateway_base_url(value)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_gateway_base_url(item)
            if found:
                return found
    return None


def _gateway_get(base, path):
    request = urllib.request.Request(
        base + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "borderline-hunter-hackmas",
            # Deliberately NO Authorization header: the Sprites gateway
            # attaches the connector credential outside the Sprite.
        },
    )
    with urllib.request.urlopen(request, timeout=GATEWAY_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _normalise(kind, items):
    changes = []
    for item in items or []:
        if kind == "commit":
            commit = item.get("commit", {})
            title = (commit.get("message") or "").splitlines()[0] if commit else ""
            body = commit.get("message", "")
            author = (commit.get("author") or {}).get("name", "")
            when = (commit.get("author") or {}).get("date", "")
            url = item.get("html_url", "")
        else:
            if kind == "issue" and item.get("pull_request"):
                continue  # PRs arrive via the pulls endpoint
            title = item.get("title", "")
            body = item.get("body") or ""
            author = (item.get("user") or {}).get("login", "")
            when = item.get("updated_at", "")
            url = item.get("html_url", "")
        if title:
            changes.append(
                {
                    "kind": kind,
                    "title": title,
                    "body": (body or "")[:600],
                    "author": author,
                    "date": when,
                    "url": url,
                }
            )
    return changes


def sample_changes(repo):
    """Clearly-labelled sample data so the demo always runs offline."""
    return [
        {
            "kind": "pull_request",
            "title": "[SAMPLE] Tighten withdraw limit and add pause role check",
            "body": "Sample data: changes withdraw validation, adds an admin pause "
            "permission and a per-account limit boundary.",
            "author": "sample-contributor",
            "date": "",
            "url": f"https://github.com/{repo}",
        },
        {
            "kind": "commit",
            "title": "[SAMPLE] Fix oracle price validation on liquidation",
            "body": "Sample data: stale oracle price could trigger liquidation "
            "without a bounds check.",
            "author": "sample-contributor",
            "date": "",
            "url": f"https://github.com/{repo}",
        },
        {
            "kind": "issue",
            "title": "[SAMPLE] Should onlyOwner be able to upgrade the proxy?",
            "body": "Sample data: access control question about upgrade "
            "authorization and the timelock boundary.",
            "author": "sample-reporter",
            "date": "",
            "url": f"https://github.com/{repo}",
        },
        {
            "kind": "commit",
            "title": "[SAMPLE] Update README examples",
            "body": "Sample data: documentation only, nothing security-relevant.",
            "author": "sample-contributor",
            "date": "",
            "url": f"https://github.com/{repo}",
        },
    ]


_cache = {}
_cache_lock = threading.Lock()


def fetch_github_changes(repo):
    """Return (changes, source_label). Live via gateway, else sample."""
    if not REPO_RE.match(repo or ""):
        repo = DEFAULT_REPO
    now = time.time()
    with _cache_lock:
        cached = _cache.get(repo)
        if cached and now - cached[0] < 300:
            return cached[1], cached[2]
    base, how = discover_gateway_base()
    changes, source = [], None
    if base:
        owner, name = repo.split("/", 1)
        endpoints = [
            ("commit", f"/repos/{owner}/{name}/commits?per_page=15"),
            ("pull_request", f"/repos/{owner}/{name}/pulls?state=all&per_page=15"),
            ("issue", f"/repos/{owner}/{name}/issues?state=all&per_page=15"),
        ]
        errors = []
        for kind, path in endpoints:
            try:
                changes += _normalise(kind, _gateway_get(base, path))
            except Exception as exc:  # gateway down, policy deny, 404...
                errors.append(f"{kind}: {type(exc).__name__}")
        if changes:
            source = f"live via Sprites GitHub connector gateway ({how})"
        else:
            source = (
                "SAMPLE DATA — gateway unreachable or denied "
                f"({'; '.join(errors) or 'no data'}); connect the GitHub "
                "connector and grant this Sprite access for live data"
            )
    if not changes:
        changes = sample_changes(repo)
        source = source or (
            f"SAMPLE DATA — {how}; on a Sprite with the GitHub connector "
            "connected this becomes live repo data"
        )
    with _cache_lock:
        _cache[repo] = (now, changes, source)
    return changes, source


def maybe_polish_script(script):
    """Optional model polish via a model connector gateway. Never required.

    Set BORDERLINE_MODEL_GATEWAY_BASE to an OpenAI-compatible gateway base
    (e.g. http://sprite.internal/v1/gateway/openrouter/<connection_id>/v1).
    Any failure returns the template script untouched.
    """
    base = os.environ.get("BORDERLINE_MODEL_GATEWAY_BASE", "").strip().rstrip("/")
    if not base:
        return script, "template (no model connector configured, $0)"
    payload = {
        "model": os.environ.get("BORDERLINE_MODEL", "openai/gpt-4o-mini"),
        "messages": [
            {
                "role": "system",
                "content": "Polish this Roman Hinglish 60-second map-video script. "
                "Keep easy Hindi+English mix, same facts, same length. Return only the script.",
            },
            {"role": "user", "content": script},
        ],
    }
    try:
        request = urllib.request.Request(
            base + "/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            # No Authorization header: gateway attaches the credential.
        )
        with urllib.request.urlopen(request, timeout=8) as response:
            data = json.loads(response.read().decode("utf-8"))
        polished = data["choices"][0]["message"]["content"].strip()
        if len(polished) > 200:
            return polished, "polished via model connector gateway"
    except Exception:
        pass
    return script, "template (model gateway unavailable, $0 fallback)"


# --------------------------------------------------------------------------
# Memory: persistent disk JSON (survives Sprite sleep)
# --------------------------------------------------------------------------


class Memory:
    def __init__(self, path=MEMORY_PATH):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data = self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("used_places", [])
                data.setdefault("watched_repos", [])
                data.setdefault("history", [])
                data.setdefault("streak", {"count": 0, "last_date": None})
                data.setdefault("cycle", 1)
                return data
        except Exception:
            pass
        return {
            "used_places": [],
            "watched_repos": [],
            "history": [],
            "streak": {"count": 0, "last_date": None},
            "cycle": 1,
        }

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def pick_place(self):
        """Next unused place; resets the cycle only when exhausted."""
        used = set(self.data["used_places"])
        for place in PLACES:
            if place["slug"] not in used:
                return place
        self.data["used_places"] = []
        self.data["cycle"] += 1
        return PLACES[0]

    def record(self, place, repo, top_title, source, today):
        if place["slug"] not in self.data["used_places"]:
            self.data["used_places"].append(place["slug"])
        if repo not in self.data["watched_repos"]:
            self.data["watched_repos"].append(repo)
        streak = self.data["streak"]
        last = streak.get("last_date")
        if last == today.isoformat():
            pass
        elif last == (today - timedelta(days=1)).isoformat():
            streak["count"] += 1
            streak["last_date"] = today.isoformat()
        else:
            streak["count"] = 1
            streak["last_date"] = today.isoformat()
        self.data["history"].append(
            {
                "date": today.isoformat(),
                "place": place["slug"],
                "repo": repo,
                "top_boundary": top_title,
                "source": source,
            }
        )
        self.data["history"] = self.data["history"][-60:]
        self.save()


MEMORY = Memory()


def build_report(repo=DEFAULT_REPO, advance=False, today=None, memory=None,
                 fetcher=fetch_github_changes):
    """Assemble today's Border Report. Idempotent per day unless advance."""
    memory = memory or MEMORY
    today = today or date.today()
    if not REPO_RE.match(repo or ""):
        repo = DEFAULT_REPO
    with memory.lock:
        todays = [h for h in memory.data["history"] if h["date"] == today.isoformat()]
        if todays and not advance:
            place = PLACES_BY_SLUG.get(todays[-1]["place"], PLACES[0])
            fresh = False
        else:
            place = memory.pick_place()
            fresh = True
        changes, source = fetcher(repo)
        flagged = sorted(
            (score_change(c) for c in changes),
            key=lambda c: c["score"],
            reverse=True,
        )
        top = flagged[0] if flagged and flagged[0]["score"] > 0 else None
        if fresh:
            memory.record(
                place, repo, top["title"] if top else "", source, today
            )
        elif repo not in memory.data["watched_repos"]:
            memory.data["watched_repos"].append(repo)
            memory.save()
        streak = dict(memory.data["streak"])
        history = list(reversed(memory.data["history"][-7:]))
        used_count = len(memory.data["used_places"])
        cycle = memory.data["cycle"]
    script_pack = generate_script(place)
    polished, model_label = maybe_polish_script(script_pack["script"])
    if polished != script_pack["script"]:
        script_pack["script"] = polished
        script_pack["captions"] = caption_chunks(polished)
        script_pack["word_count"] = len(polished.split())
    return {
        "date": today.isoformat(),
        "agent": "The Borderline Hunter",
        "tagline": "It hunts two kinds of borders: weird borders on maps, "
        "and security boundaries in code.",
        "place": place,
        "video": script_pack,
        "map_svg": svg_map_card(place),
        "repo": repo,
        "data_source": source,
        "model_source": model_label,
        "boundary_changes": flagged,
        "top_boundary": top,
        "checklist": boundary_checklist(top),
        "streak": streak,
        "history": history,
        "places_used_this_cycle": used_count,
        "places_total": len(PLACES),
        "cycle": cycle,
    }


# --------------------------------------------------------------------------
# Web UI (server-rendered, no external assets)
# --------------------------------------------------------------------------

CSS = """
*{box-sizing:border-box} body{margin:0;background:#000;color:#fff;
font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 64px}
.eyebrow{color:#ffd60a;letter-spacing:4px;font-weight:800;font-size:13px}
h1{font-size:clamp(44px,8vw,92px);line-height:.95;margin:10px 0 8px}
h1 .red{color:#ef4444} h1 .green{color:#22c55e}
.tag{font-size:clamp(18px,3vw,26px);color:#cfe8ff;max-width:820px}
.chips{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}
.chip{border:2px solid #1f3a5f;background:#04122b;border-radius:999px;
padding:8px 16px;font-weight:700}
.chip b{color:#ffd60a}
form{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0 30px}
input{background:#04122b;border:2px solid #1f3a5f;color:#fff;border-radius:12px;
padding:13px 16px;font-size:16px;min-width:300px}
button,.btn{background:#ef4444;color:#fff;border:0;border-radius:12px;
padding:13px 20px;font-size:16px;font-weight:800;cursor:pointer;text-decoration:none}
.btn.alt{background:#14532d}
.grid{display:grid;grid-template-columns:minmax(300px,460px) 1fr;gap:26px}
@media(max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:#050505;border:2px solid #1f3a5f;border-radius:24px;padding:24px}
.card svg{width:100%;height:auto;border-radius:16px;display:block}
h2{font-size:32px;margin:4px 0 12px} h3{color:#9fd8ff;margin:22px 0 8px}
.script{font-size:19px;line-height:1.65;color:#f4f8ff}
.captions{display:flex;flex-wrap:wrap;gap:7px}
.cap{background:#111;border:1px solid #333;border-radius:8px;padding:5px 9px;
font-weight:700;font-size:14px}
.title{font-size:24px;font-weight:900;color:#ffd60a}
.tags{color:#9fd8ff;font-weight:700;line-height:1.7}
.source{border-left:6px solid #ffd60a;background:#171200;padding:12px 16px;
border-radius:0 12px 12px 0;font-weight:700}
.change{border:2px solid #222;border-radius:16px;padding:16px;margin:12px 0}
.change.top{border-color:#ef4444;background:#160404}
.score{display:inline-block;background:#ef4444;border-radius:999px;
padding:3px 12px;font-weight:900}
.kw{color:#ffd60a;font-weight:700}
.meta{color:#9db4cc;font-size:14px}
ol{font-size:17px;line-height:1.6}
a{color:#9fd8ff}
footer{color:#8aa3bd;margin-top:36px;line-height:1.6}
"""


def render_home(report):
    place = report["place"]
    video = report["video"]
    esc = html.escape
    captions = "".join(
        f'<span class="cap">{esc(c)}</span>' for c in video["captions_en"]
    )
    changes = ""
    for i, change in enumerate(report["boundary_changes"][:6]):
        top_cls = " top" if i == 0 and change["score"] > 0 else ""
        url = esc(change.get("url") or "#")
        changes += f"""
        <div class="change{top_cls}">
          <span class="score">{change['score']}</span>
          <b>{esc(change['kind'].replace('_', ' ').title())}</b>
          <div style="font-size:19px;font-weight:800;margin:8px 0">
            <a href="{url}">{esc(change['title'])}</a></div>
          <div class="kw">{esc(', '.join(change['keywords']) or 'no boundary keywords')}</div>
          <div class="meta">{esc(change.get('author') or '')} {esc(change.get('date') or '')}</div>
        </div>"""
    checklist = "".join(f"<li>{esc(item)}</li>" for item in report["checklist"])
    history = "".join(
        f"<li>{esc(h['date'])} — {esc(h['place'])} · {esc(h['repo'])}</li>"
        for h in report["history"]
    ) or "<li>No reports yet. Today is day one.</li>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Borderline Hunter — Border Report {esc(report['date'])}</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="eyebrow">FLY.IO HACK-MAS 2026 · PERSONAL AGENT ON A SPRITE</div>
<h1>THE <span class="red">BORDER</span>LINE<br><span class="green">HUNTER</span></h1>
<p class="tag">{esc(report['tagline'])}</p>
<div class="chips">
  <span class="chip">🔥 Streak <b>{report['streak']['count']} day(s)</b></span>
  <span class="chip">🗺️ Places hunted <b>{report['places_used_this_cycle']}/{report['places_total']}</b> (cycle {report['cycle']})</span>
  <span class="chip">📅 {esc(report['date'])}</span>
  <span class="chip">🤖 {esc(report['model_source'])}</span>
</div>
<form method="get" action="/">
  <input name="repo" value="{esc(report['repo'])}" aria-label="GitHub owner/repo"
         placeholder="owner/repo">
  <button type="submit">Hunt this repo</button>
  <a class="btn alt" href="/?advance=1&amp;repo={esc(urllib.parse.quote(report['repo']))}">Next border →</a>
</form>

<div class="grid">
  <section class="card">
    {report['map_svg']}
    <p class="title">{esc(video['title'])}</p>
    <p class="tags">{esc(' '.join(video['hashtags']))}</p>
  </section>
  <section class="card">
    <div class="eyebrow">MAP SIDE · TODAY'S VIDEO</div>
    <h2>{esc(place['name'])} — {esc(place['region'])}</h2>
    <p class="script"><b>Hook:</b> {esc(place['hook'])}</p>
    <h3>60-second Hinglish script ({video['word_count']} words, ~{video['estimated_seconds']}s)</h3>
    <p class="script">{esc(video['script'])}</p>
    <h3>English caption chunks</h3>
    <div class="captions">{captions}</div>
  </section>
</div>

<section class="card" style="margin-top:26px">
  <div class="eyebrow">CODE SIDE · BOUNDARY REPORT</div>
  <h2>{esc(report['repo'])}</h2>
  <p class="source">Data source: {esc(report['data_source'])}</p>
  {changes}
  <h3>Bounty hunter's boundary checklist</h3>
  <ol>{checklist}</ol>
</section>

<section class="card" style="margin-top:26px">
  <h2>Memory on disk</h2>
  <p class="script">Used places, watched repos, history and streak persist in a
  JSON file on the Sprite's disk, so no place repeats until all
  {report['places_total']} are hunted.</p>
  <ol>{history}</ol>
</section>
<footer>Built for Fly.io Hack-mas 2026. GitHub access goes through the Sprites
connector gateway — the credential never enters the Sprite, and this app
sends no Authorization header. JSON: <a href="/api/report">/api/report</a> ·
Health: <a href="/healthz">/healthz</a></footer>
</div></body></html>"""


# --------------------------------------------------------------------------
# HTTP server
# --------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    server_version = "BorderlineHunter/1.0"

    def log_message(self, fmt, *args):  # keep demo logs clean
        pass

    def _send(self, code, body, content_type):
        payload = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, indent=2, ensure_ascii=False),
                   "application/json; charset=utf-8")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)
        repo = (query.get("repo") or [DEFAULT_REPO])[0]
        advance = (query.get("advance") or ["0"])[0] in ("1", "true", "yes")
        try:
            if path == "/healthz":
                self._json(200, {"ok": True, "agent": "The Borderline Hunter",
                                 "places": len(PLACES)})
            elif path == "/":
                self._send(200, render_home(build_report(repo, advance)),
                           "text/html; charset=utf-8")
            elif path == "/api/report":
                report = build_report(repo, advance)
                self._json(200, report)
            elif path == "/api/places":
                self._json(200, {"places": PLACES})
            elif path.startswith("/api/place/"):
                slug = urllib.parse.unquote(path[len("/api/place/"):])
                place = PLACES_BY_SLUG.get(slug)
                if not place:
                    self._json(404, {"error": "place not found", "slug": slug})
                else:
                    self._json(200, {"place": place,
                                     "video": generate_script(place),
                                     "map_svg": svg_map_card(place)})
            else:
                self._json(404, {"error": "not found", "path": path})
        except BrokenPipeError:
            pass
        except Exception as exc:  # demo must fail honestly, not hang
            self._json(500, {"error": type(exc).__name__, "detail": str(exc)})


def main():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"The Borderline Hunter listening on http://0.0.0.0:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
