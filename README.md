# Madison Dance Events

Reproducible pipeline that pulls public dance events around Madison, WI, and tags each one by music/dance type using Claude, with embedding-based similarity search.

## How it fits together

```
config/sources.yaml  --fetch-->  data/raw/<source>/<timestamp>.json  --build-->  data/processed/events.db
                                  (append-only, source of truth)                 (events, tags, embeddings)
                                                                                          |
                                                                              tag (Claude) + embed (Voyage)
                                                                                          |
                                                                          export (JSON) --> render (static HTML)
```

- **Raw snapshots are the source of truth.** Every `fetch` run writes a new timestamped JSON file per source and never overwrites one. `build` is a pure function of everything under `data/raw/` — delete `data/processed/events.db` and rerun `build` to reconstruct it from scratch.
- **Tags and embeddings are derived, and idempotent.** Tagging skips events already tagged under the current prompt version (`tagging.PROMPT_VERSION`); bump that constant to force re-tagging after a taxonomy or prompt change. Embeddings are keyed by event id + model name.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env   # fill in ANTHROPIC_API_KEY and VOYAGE_API_KEY
```

Add real sources to `config/sources.yaml` (see the commented examples there). Three source types are supported out of the box:

- **`ical`** — any public `.ics` feed (Google Calendar export, etc.). The most reliable option for small dance clubs.
- **`html`** — a config-driven scraper: give it a CSS selector per field and it works without writing Python.
- **`eventbrite`** — pulls a specific known organizer's events (Eventbrite has no public cross-organizer search API anymore, so this only helps if you already know an organizer id).

## Usage

```bash
madison-dance fetch      # pull all enabled sources, write raw snapshots
madison-dance build      # upsert raw snapshots into data/processed/events.db
madison-dance tag        # classify untagged events by music type (Claude)
madison-dance embed      # generate embeddings for un-embedded events (Voyage)
madison-dance export     # write upcoming events (+ tags) to data/processed/events_export.json
madison-dance render     # turn that export into site/index.html — open it in any browser
madison-dance run-all    # fetch + build + tag + embed + export + render, in order (used by CI)

madison-dance similar --event-id <id> --top-k 5   # find similar events
```

## Browsing events

`site/index.html` is a self-contained static page — a "dance card" list of upcoming events, filterable by dance style, with a search box and a link out to each organizer's own listing. It's regenerated from whatever's in `events.db` at the time (`export` then `render`), so it always reflects the last `fetch`/`tag`/`embed` run. No API keys or server needed to view it — just open the file.

Two known data quirks worth knowing about, from the source calendars rather than the pipeline:
- Some events on the contra dance calendar carry inconsistent timezone info (a mix of `TZID=America/Chicago` and bare UTC timestamps), which can shift the displayed local time by a few hours for the events affected. Not fixed yet — it would need the ingestion layer to track whether each event's original timestamp was zone-aware or an all-day date, and localize accordingly. Flag it if it's worth prioritizing.
- A midnight (`12:00 AM`) start time is treated as a signal the source event was date-only (e.g. a weekend festival like "Squirrel Moon") and the clock time is hidden in the UI rather than shown as a misleading literal time.

## Running it

`.github/workflows/pull-events.yml` is manual-trigger only (`workflow_dispatch`) — run it from the Actions tab, or `gh workflow run pull-events.yml`, whenever you want a fresh pull. It commits new raw snapshots back to the repo and caches `data/processed/events.db` between runs so tags/embeddings aren't recomputed for events already processed. Set the `ANTHROPIC_API_KEY` / `VOYAGE_API_KEY` / `EVENTBRITE_TOKEN` repo secrets for it to work. Add a `schedule:` cron block back to the workflow's `on:` section if you later want it to run automatically.

## Current sources

- **`madison_contra_dance`** (enabled) — Wil-Mar Neighborhood Center contra dance, pulled from its public Google Calendar feed. Verified working.
- **`madison_west_coast_swing_club`** (disabled) — the calendar embedded on mwcsc.org turned out to be someone's personal Google Calendar, not a maintained club feed (zero real events in the next 90 days, plus personal reminders unrelated to the club). Left in the config, disabled, as a reminder not to re-add it as-is.
- Madison Tango Society and Madison salsa events (The Capitol Social) were researched but aren't wired up — see the comments in `config/sources.yaml` for why and what it'd take.

## Music-type taxonomy

Edit `config/taxonomy.yaml` to change the label set the tagger can choose from. It's a closed list on purpose — the model can't invent new categories, only pick from what's defined (plus `other`).
