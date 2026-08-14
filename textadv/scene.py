from __future__ import annotations

from typing import Callable

from textadv.checkpoint import Dialog, DialogAction, State, Use1Action, Use2Action
from textadv.obj import Direction, Obj, OpenableObj, OtherRelations, Person, Relationship, Tile
from textadv.player import Player


class Scene:

    def __init__(self, start_tile: Tile, player: Player, state: State) -> None:
        self.current_object: Obj = start_tile
        self.current_tile: Tile = start_tile
        self.player: Player = player
        self.state: State = state


    def move_possible(self, direction: Direction) -> Tile | None:
        if not self.current_tile.has_relation(direction):
            return None
        obj = self.current_tile.get_relation(direction)
        while not isinstance(obj, Tile):
            if not isinstance(obj, OpenableObj):
                return None
            if not obj.is_open:
                return None
            if not obj.has_relation(direction):
                return None
            obj = obj.get_relation(direction)

        return obj

    def move(self, direction: Direction) -> bool:
        next_tile = self.move_possible(direction)
        if next_tile is None:
            return False
        self.current_tile = next_tile
        return True

    def describe_tile(self) -> str:
        return self.current_tile.describe(details=True)

    def is_visible(self, obj: Obj) -> bool:
        """Whether obj's appears_after checkpoints (if any) have all been reached.

        This is what lets a story introduce a prop or character partway
        through - like Puck's donkey-head, which shouldn't be findable
        before Oberon sends him off in a fury.
        """
        return obj.appears_after <= self.state.checkpoints

    def get_object_by_name(self, name: str) -> Obj | None:
        # carried items first, then walk the graph from the current tile to
        # all reachable objects, until we find one with name "name"
        for obj in self.player.inventory:
            if obj.name == name:
                return obj
        return find_walk(self.current_tile, lambda x: x.name == name and self.is_visible(x))

    def nearby_objects(self) -> list[Obj]:
        """The people and objects located in the current tile (not further afield)."""
        return [
            r.what for r in self.current_tile.relates_to
            if not isinstance(r.relationship, Direction) and r.what is not self.player
            and self.is_visible(r.what)
        ]

    def nearby_doors(self) -> list[OpenableObj]:
        """Doors/gates directly reachable via an exit from here."""
        return [
            r.what for r in self.current_tile.relates_to
            if isinstance(r.relationship, Direction) and isinstance(r.what, OpenableObj)
        ]

    def pick_up(self, name: str) -> str | None:
        """ pick up a portable object and carry it in the inventory """
        obj = self.get_object_by_name(name)
        if obj is None or isinstance(obj, (Tile, Person)):
            return None
        if obj in self.player.inventory:
            return f"You are already carrying {obj.display_name(definite=True)}."

        if obj.parent is not None:
            obj.parent.relates_to = [r for r in obj.parent.relates_to if r.what is not obj]
        obj.parent = self.player
        self.player.inventory.add(obj)
        return f"You pick up {obj.display_name()}."

    def drop(self, name: str) -> str | None:
        """ set a carried object down in the current tile """
        obj = self.get_object_by_name(name)
        if obj is None or obj not in self.player.inventory:
            return None

        self.player.inventory.discard(obj)
        obj.parent = self.current_tile
        self.current_tile.relates_to.append(Relationship(obj, OtherRelations.CONTAINS))
        return f"You set down {obj.display_name(definite=True)}."

    def inspect(self, name: str) -> str | None:
        obj = self.get_object_by_name(name)
        if obj is None:
            return None
        if isinstance(obj, OpenableObj):
            return obj.describe(details=obj.is_open)
        return obj.describe()

    def open(self, name: str) -> str | None:
        """ open an unlocked door, box, or other OpenableObj """
        obj = self.get_object_by_name(name)
        if obj is None or not isinstance(obj, OpenableObj) or obj.is_locked:
            return None
        if obj.is_open:
            heading = obj.display_name(definite=True)
            return f"{heading[:1].upper()}{heading[1:]} is already open."

        obj.is_open = True
        return f"You open {obj.display_name(definite=True)}."

    def use(self, name: str) -> str | None:
        """ use an object, such as eating a sandwich """
        obj = self.get_object_by_name(name)

        if obj is None:
            return None
        a = Use1Action(obj)
        transitions = self.state.get_transitions_for_action(a)
        results = []
        for t in transitions:
            results.append(self.state.transition(t))

        return '\n'.join(r for r in results if r is not None)

    def use2(self, name: str, other: str) -> str | None:
        """ use an object with something else """
        obj = self.get_object_by_name(name)

        if obj is None:
            return None

        obj2 = self.get_object_by_name(other)

        if obj2 is None:
            return None

        results = []
        if isinstance(obj2, OpenableObj) and obj2.is_locked and obj2.required_key is obj:
            obj2.is_locked = False
            results.append(f"You unlock {obj2.display_name(definite=True)} with {obj.display_name()}.")

        a = Use2Action(obj, obj2)
        transitions = self.state.get_transitions_for_action(a)
        for t in transitions:
            results.append(self.state.transition(t))

        return '\n'.join(r for r in results if r is not None)

    def dialog(self, other: str) -> list[Dialog]:
        """ get all possible dialogs with a person """
        obj = self.get_object_by_name(other)
        if not isinstance(obj, Person):
            return []
        a = DialogAction(self.player, obj)
        transitions = self.state.get_transitions_for_action(a)
        return [t.dialog for t in transitions if t.dialog is not None]

    def talk(self, other: str, question: str) -> str | None:
        """ talk to a person, asking a question, transitioning the state if possible """
        obj = self.get_object_by_name(other)
        if not isinstance(obj, Person):
            return None

        a = DialogAction(self.player, obj)
        transitions = self.state.get_transitions_for_action(a)
        for t in transitions:
            if t.dialog is not None and t.dialog.question == question:
                return self.state.transition(t)
        return None


def find_walk(root: Obj, filt: Callable[[Obj], bool], visited: set[Obj] | None = None) -> Obj | None:
    if visited is None:
        visited = set()
    for rel in root.relates_to:
        n_obj = rel.what
        if n_obj in visited:
            continue
        visited.add(n_obj)
        if filt(n_obj):
            return n_obj
        cand = find_walk(n_obj, filt, visited)
        if cand is not None:
            return cand
    return None
