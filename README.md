# Madison Dance Events

Reproducible pipeline that pulls public dance events around Madison, WI, and tags each one by music/dance type using Claude, with embedding-based similarity search.

## How it fits together

```
config/sources.yaml  --fetch-->  data/raw/<source>/<timestamp>.json  --build-->  data/processed/events.db
                                  (append-only, source of truth)                 (events, tags, embeddings)
                                                                                          |
                                                                              tag (Claude) + embed (Voyage)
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
madison-dance run-all    # fetch + build + tag + embed, in order (used by CI)

madison-dance similar --event-id <id> --top-k 5   # find similar events
```

## Scheduling

`.github/workflows/pull-events.yml` runs `run-all` daily, commits new raw snapshots back to the repo, and caches `data/processed/events.db` between runs so tags/embeddings aren't recomputed for events already processed. Set the `ANTHROPIC_API_KEY` / `VOYAGE_API_KEY` / `EVENTBRITE_TOKEN` repo secrets for it to work.

## Music-type taxonomy

Edit `config/taxonomy.yaml` to change the label set the tagger can choose from. It's a closed list on purpose — the model can't invent new categories, only pick from what's defined (plus `other`).
