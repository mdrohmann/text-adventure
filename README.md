# Shakespearian text adventure

A fun project for a text adventure game engine.

The engine is designed with human reasoning building a graph of objects with very general abstractions.

The refinement of rules and tests is done by Claude.

It is an interesting transitioning between the Art of Programming to the Commodity of Programming.

In a follow-up iteration, I want to see what happens if I create the entire
thing with Claude: Is there still some ART in reproducing a fresh version of game concept that was invented 30 years ago?

Comes with a numbered-menu CLI and a full retelling of *A Midsummer Night's
Dream* as the example story.

See [`stories/README.md`](stories/README.md) for the story behind this project.

## Play it

```bash
uv sync
uv run textadv                      # plays stories/midsummer_nights_dream.yaml
uv run textadv path/to/story.yaml   # or point it at any other story
```

At each prompt, pick a numbered action (move, use an item, talk to someone,
pick up/inspect/drop/open things via the `Objects...` submenu) or `q` to quit.

## How it's put together

- `textadv/obj.py` — the object model: `Obj`, `Tile`, `Person`, `OpenableObj`
  (doors, boxes — lockable and openable), and the `Relationship` graph that
  connects them (directions between tiles, containment, etc.).
- `textadv/checkpoint.py` — `Checkpoint`/`Transition`/`State`: the story's
  progression is a set of reached checkpoints, and each `Transition` declares
  what action unlocks it, what prior checkpoints it needs, and what it
  narrates. Conversations between NPCs that don't involve the player resolve
  on their own once their priors are met.
- `textadv/scene.py` — `Scene`, the player-facing API: move, inspect, use,
  talk, pick up/drop, open/unlock.
- `textadv/loader.py` — parses a story YAML file into a playable `Scene`.
- `textadv/cli.py` — the interactive REPL.
- `stories/` — story content. `midsummer_nights_dream.yaml` is the built-in
  example; the format is documented in the comments at the top of that file.

## Development

```bash
uv sync
uv run pytest -q
```
