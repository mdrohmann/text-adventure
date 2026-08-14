from __future__ import annotations

from textadv.obj import Obj, Person, Relationship


class Player(Person):

    def __init__(
        self,
        name: str = "player",
        parent: Obj | None = None,
        relates_to: list[Relationship] | None = None,
        description: str | None = None,
    ) -> None:
        super().__init__(name, parent, relates_to if relates_to is not None else [], description)
        self.using: Obj | None = None
        self.inventory: set[Obj] = set()
