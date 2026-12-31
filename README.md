# The Borderline Hunter 🗺️🔐

**It hunts two kinds of borders: weird borders on maps, and security
boundaries in code.**

A personal agent built for **Fly.io Hack-mas 2026** (Dec 26, 2026 – Jan 1,
2027), running on a Fly.io Sprite and using the **Sprites GitHub
connector**.

**Live demo:** https://borderline-hunter-cau7z.sprites.app
(`/api/report` for the JSON report, `/healthz` for liveness)

## Why this agent is personal (and not another briefing elf)

Its owner has two lives that look unrelated until you name them:

1. **Hindi map-video creator** — 60+ map videos on the channel
   *Map Ki Kahani*, every one about a weird border, enclave or exclave.
2. **Web3 bug bounty hunter** — paid to find where a security boundary
   in code can be crossed by the wrong person.

The Borderline Hunter is the one agent that serves both. Every day it
produces a **Border Report**:

- **Map side:** the next weird-border place from a curated dataset of 26
  (never repeating until all are used), with a ready-to-shoot 60-second
  Hinglish script (easy Hindi+English mix, Roman script), caption chunks,
  a `Kyun [place] [anomaly]? 🤯` title, hashtags, and a procedural SVG map
  card in the channel palette — black background, white land, thick black
  borders, dark-blue water, green+red highlights.
- **Code side:** recent commits, issues and PRs from a watched GitHub repo
  (default `OpenZeppelin/openzeppelin-contracts`), scored by a
  boundary-change heuristic (auth, permission, access control, owner,
  admin, limit, validation, boundary, upgrade, proxy, oracle,
  liquidation, withdraw, mint, burn, …). The top flagged change gets a
  bounty hunter's checklist: what boundary moved, who can cross it now,
  what to test first, and a dedupe/PoC reminder before filing.
- **Memory:** used places, watched repos, report history and a streak
  counter persist in a JSON file on the Sprite's disk, so the agent
  remembers across sleeps and never repeats a place within a cycle.

## Connectors used

| Connector | How | Credential |
|---|---|---|
| **GitHub** (required) | `GET http://sprite.internal/v1/gateway/github/<connection_id>/repos/{owner}/{repo}/commits|pulls|issues` | Stored by Fly in the organization; the gateway attaches it server-side. **No token ever enters the Sprite and the app sends no `Authorization` header.** |
| Model (optional) | OpenAI-compatible chat completions through a model connector gateway (Meta / OpenRouter / Claude), only to polish the Hinglish script | Same gateway pattern; **never required** — template generation produces a complete script at $0 with no key |

Gateway discovery, in order:

1. `BORDERLINE_GITHUB_GATEWAY_BASE` — full gateway base URL, if set
2. `GITHUB_CONNECTION_ID` (+ optional `SPRITES_GATEWAY_BASE`, default
   `http://sprite.internal/v1/gateway`)
3. `sprite-env connectors find github` inside the Sprite, reading
   `gateway_base_url` from its JSON

If the gateway is unreachable (local dev, connector not connected yet, or
access policy not granted), the agent falls back to **clearly labelled
sample data** so the demo always runs. The data source is printed on the
page and in `/api/report` — sample data is never passed off as live.

## Run locally (zero keys, zero cost)

Requires Python 3.10+. Standard library only — nothing to install.

```bash
cd hackmas-borderline-hunter
python3 app.py            # http://localhost:8080  (PORT env to change)
python3 -m unittest discover -s tests -v
```

Endpoints:

- `/` — the Border Report UI (`?repo=owner/repo`, `?advance=1` for the next place)
- `/api/report` — the same report as JSON
- `/api/places`, `/api/place/<slug>` — dataset + per-place script/card
- `/healthz` — liveness check

Environment variables: `PORT`, `BORDERLINE_REPO`,
`BORDERLINE_MEMORY` (memory JSON path),
`BORDERLINE_GITHUB_GATEWAY_BASE`, `GITHUB_CONNECTION_ID`,
`SPRITES_GATEWAY_BASE`, `BORDERLINE_MODEL_GATEWAY_BASE`,
`BORDERLINE_MODEL`, `BORDERLINE_GATEWAY_TIMEOUT`.

## Run on a Sprite

> Steps marked **[verify on Sprite]** depend on the exact Sprites
> generation/CLI version and must be confirmed on the actual Sprite
> before the demo. Nothing here needs a card: Hack-mas compute is covered
> by the Fly Free plan / welcome credit.

1. Install the Fly CLI and log in (Windows PowerShell):
   ```powershell
   iwr https://fly.io/install.ps1 -useb | iex
   fly auth login
   ```
2. Create the Sprite:
   ```powershell
   fly sprites create -o <your-org> borderline-hunter
   ```
3. In the Fly dashboard → your organization → **Connectors** → **Add
   connection** → **GitHub**, approve the OAuth consent, then grant this
   Sprite access to the connection (connectors are deny-by-default).
4. Get this code onto the Sprite (clone your public repo inside the
   Sprite, or push the files with the CLI) **[verify on Sprite: exact
   `fly sprites` file/exec subcommands for your CLI version]**.
5. Register the HTTP service on port 8080 **[verify on Sprite: service
   registration syntax, e.g. `fly sprites services register … --port
   8080 … -- python3 app.py`, and whether the URL is public or
   auth-gated]**.
6. Open the Sprite URL, confirm the data-source banner says *live via
   Sprites GitHub connector gateway*, and screenshot it for the demo.
7. Optional: connect a model connector (Meta / OpenRouter / Claude) and
   set `BORDERLINE_MODEL_GATEWAY_BASE` to its gateway base to enable
   script polishing **[verify on Sprite: provider path shape]**.

Before publishing any generated video, re-verify the place facts — the
dataset is curated and widely documented, but the creator's rule is
facts-checked before upload.

## Submission blurb (2 sentences)

The Borderline Hunter is a personal agent for a creator who is both a
Hindi map-video maker and a Web3 bug bounty hunter: every day on its Fly
Sprite it turns the next weird border on Earth into a ready-to-shoot
60-second Hinglish video script with a map card, and scans a watched
GitHub repo through the Sprites GitHub connector for security-boundary
changes worth hunting. It remembers every border it has hunted on the
Sprite's disk, needs no API key to run, and the GitHub credential never
enters the Sprite.

## 45-second demo script

- **0–5s:** "I'm a bug bounty hunter who also makes Hindi map videos.
  So my agent hunts borders — on maps, and in code." (Show the hero.)
- **5–18s:** "Today's border: Lesotho, a whole country inside South
  Africa. The agent already wrote my 60-second Hinglish script, captions,
  title and this map card — in my channel's colours."
- **18–32s:** "Same report, code side: it read a watched GitHub repo
  through the Sprites connector — no token on the Sprite — and flagged
  the change that moved a security boundary, with my hunting checklist."
- **32–42s:** "It remembers on disk: streak, history, and it never
  repeats a place until all 26 are hunted. Next border—" (click
  *Next border*, new place + card appear).
- **42–45s:** "The Borderline Hunter. Built on a Fly Sprite for
  Hack-mas." (Show `/api/report` JSON briefly.)
