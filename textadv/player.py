from __future__ import annotations

from textadv.obj import Obj, Person


class Player(Person):

    def __init__(self, name: str = "player") -> None:
        super().__init__(name, None, [])
        self.using: Obj | None = None
        self.inventory: set[Obj] = set()
