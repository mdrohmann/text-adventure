from __future__ import annotations

from typing import Callable

from textadv.checkpoint import Dialog, DialogAction, State, Use1Action, Use2Action
from textadv.obj import Direction, Obj, OpenableObj, Person, Tile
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
        return self.current_tile.describe()

    def get_object_by_name(self, name: str) -> Obj | None:
        # walk graph from current tile to all reachable objects, until we find one with name "name"

        return find_walk(self.current_tile, lambda x: x.name == name)

    def inspect(self, name: str) -> str | None:
        obj = self.get_object_by_name(name)
        if obj is not None:
            return obj.describe()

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

        a = Use2Action(obj, obj2)
        transitions = self.state.get_transitions_for_action(a)
        results = []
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
