from __future__ import annotations

from pathlib import Path

import yaml

from textadv.checkpoint import (
    Checkpoint,
    Dialog,
    DialogAction,
    State,
    Transition,
    Use1Action,
    Use2Action,
)
from textadv.obj import Direction, Obj, OtherRelations, Person, Relationship, Tile
from textadv.player import Player
from textadv.scene import Scene


class StoryLoadError(ValueError):
    """Raised when a story file is malformed or references something that doesn't exist."""


def _clean(text: str | None) -> str | None:
    return text.strip() if text else None


def _resolve_relationship(name: str) -> Direction | OtherRelations:
    if name in Direction.__members__:
        return Direction[name]
    if name in OtherRelations.__members__:
        return OtherRelations[name]
    raise StoryLoadError(f"unknown relationship type: {name!r}")


def _lookup(objects_by_name: dict[str, Obj], name: str) -> Obj:
    try:
        return objects_by_name[name]
    except KeyError:
        raise StoryLoadError(f"unknown reference: {name!r}") from None


def _lookup_checkpoint(checkpoints_by_id: dict[str, Checkpoint], checkpoint_id: str) -> Checkpoint:
    try:
        return checkpoints_by_id[checkpoint_id]
    except KeyError:
        raise StoryLoadError(f"unknown checkpoint: {checkpoint_id!r}") from None


def load_story(path: str | Path) -> Scene:
    """Load a story YAML file (see stories/*.yaml) into a playable Scene.

    The file has no cross-reference anchors - the tile map is a cycle, and
    plain YAML anchors can't express that - so every reference is a plain
    string naming another entry's `name`/`id`. This loader does two passes:
    first every Tile/Person/Obj/Checkpoint is built by name, then a second
    pass resolves the string references (parent, relates_to, action
    participants, priors/negations) into real object references.
    """
    data = yaml.safe_load(Path(path).read_text())

    objects_by_name: dict[str, Obj] = {}
    checkpoints_by_id: dict[str, Checkpoint] = {}

    player_name = data["start"]["player"]

    # --- pass 1: create every Tile/Person/Obj/Checkpoint by name -----------
    for entry in data.get("tiles", []):
        objects_by_name[entry["name"]] = Tile(entry["name"], [], _clean(entry.get("description")))

    for entry in data.get("people", []):
        name = entry["name"]
        description = _clean(entry.get("description"))
        if name == player_name:
            objects_by_name[name] = Player(name, None, [], description)
        else:
            objects_by_name[name] = Person(name, None, [], description)

    for entry in data.get("objects", []):
        objects_by_name[entry["name"]] = Obj(entry["name"], None, [], _clean(entry.get("description")))

    for entry in data.get("checkpoints", []):
        checkpoints_by_id[entry["id"]] = Checkpoint(entry["id"])

    # --- pass 2: resolve parent / relates_to string references -------------
    # `parent` only records where something is - it doesn't by itself make
    # that place able to find it. Scene.get_object_by_name walks relates_to
    # links, so a parent also needs the matching forward link back down to
    # its child (people are NEAR their location, objects are CONTAINS-ed).
    people_and_objects = data.get("people", []) + data.get("objects", [])
    for entry in people_and_objects:
        obj = _lookup(objects_by_name, entry["name"])
        obj.appears_after = {
            _lookup_checkpoint(checkpoints_by_id, cp) for cp in entry.get("appears_after", [])
        }
        if entry.get("parent") is not None:
            parent = _lookup(objects_by_name, entry["parent"])
            obj.parent = parent
            relationship = OtherRelations.NEAR if isinstance(obj, Person) else OtherRelations.CONTAINS
            if not any(r.what is obj and r.relationship == relationship for r in parent.relates_to):
                parent.relates_to.append(Relationship(obj, relationship))

    for entry in data.get("tiles", []) + people_and_objects:
        obj = _lookup(objects_by_name, entry["name"])
        for rel in entry.get("relates_to", []):
            what = _lookup(objects_by_name, rel["what"])
            relationship = _resolve_relationship(rel["relationship"])
            obj.relates_to.append(Relationship(what, relationship))

    # --- transitions ---------------------------------------------------------
    transitions: list[Transition] = []
    for entry in data.get("transitions", []):
        action_data = entry["action"]
        action_type = action_data["type"]
        if action_type == "dialog":
            action = DialogAction(
                _lookup(objects_by_name, action_data["person1"]),
                _lookup(objects_by_name, action_data["person2"]),
            )
        elif action_type == "use1":
            action = Use1Action(_lookup(objects_by_name, action_data["what"]))
        elif action_type == "use2":
            action = Use2Action(
                _lookup(objects_by_name, action_data["what"]),
                _lookup(objects_by_name, action_data["on"]),
            )
        else:
            raise StoryLoadError(f"unknown action type: {action_type!r}")

        dialog_data = entry.get("dialog")
        dialog = (
            Dialog(_clean(dialog_data["question"]), _clean(dialog_data["answer"]))
            if dialog_data
            else None
        )

        transitions.append(
            Transition(
                to=checkpoints_by_id[entry["to"]],
                priors={checkpoints_by_id[cp] for cp in entry.get("priors", [])},
                negations={checkpoints_by_id[cp] for cp in entry.get("negations", [])},
                action=action,
                dialog=dialog,
                result=_clean(entry["result"]),
            )
        )

    player = _lookup(objects_by_name, player_name)
    if not isinstance(player, Player):
        raise StoryLoadError(f"start.player {player_name!r} was not found among the story's people")

    state = State(transitions, player=player)
    for item_name in data["start"].get("inventory", []):
        player.inventory.add(_lookup(objects_by_name, item_name))

    start_tile = _lookup(objects_by_name, data["start"]["tile"])
    if not isinstance(start_tile, Tile):
        raise StoryLoadError(f"start.tile {data['start']['tile']!r} is not a tile")

    return Scene(start_tile, player, state)
