from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from textadv.checkpoint import Checkpoint

class Direction(Enum):
    NORTH = 1
    EAST = 2
    SOUTH = 3
    WEST = 4

class OtherRelations(Enum):
    ON_TOP_OF = 1
    BENEATH = 2
    INSIDE_OF = 3
    CONTAINS = 4
    BESIDES = 5
    NEAR = 6


_RELATION_PHRASES: dict[Direction | OtherRelations, str] = {
    Direction.NORTH: "To the north lies {}.",
    Direction.EAST: "To the east lies {}.",
    Direction.SOUTH: "To the south lies {}.",
    Direction.WEST: "To the west lies {}.",
    OtherRelations.ON_TOP_OF: "Resting on top is {}.",
    OtherRelations.BENEATH: "Underneath lies {}.",
    OtherRelations.INSIDE_OF: "Tucked inside is {}.",
    OtherRelations.CONTAINS: "Here you find {}.",
    OtherRelations.BESIDES: "Beside it stands {}.",
    OtherRelations.NEAR: "Nearby is {}.",
}


_VOWEL_SOUNDS = "aeiouAEIOU"


def _join_names(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


@dataclass
class Relationship:
    what: Obj
    relationship: Direction | OtherRelations

class Obj:

    def __init__(
        self,
        name: str,
        parent: Obj | None,
        relates_to: list[Relationship],
        description: str | None = None,
        appears_after: set[Checkpoint] | None = None,
    ) -> None:
        self.name = name
        self.parent = parent
        self.relates_to = relates_to
        self.description = description
        self.appears_after = appears_after if appears_after is not None else set()

    def has_relation(self, relationship: Direction | OtherRelations) -> bool:
        return any(r.relationship == relationship for r in self.relates_to)

    def get_relation(self, relationship: Direction | OtherRelations) -> Obj | None:
        for r in self.relates_to:
            if r.relationship == relationship:
                return r.what
        return None

    def indefinite_article(self) -> str:
        return "an" if self.name[:1] in _VOWEL_SOUNDS else "a"

    def display_name(self, definite: bool = False) -> str:
        article = "the" if definite else self.indefinite_article()
        return f"{article} {self.name}"

    def describe(self, details: bool=False) -> str:
        if not details:
            return self.description if self.description else f"{self.name}"

        if self.description:
            sentences = [self.description]
        else:
            heading = self.display_name(definite=True)
            sentences = [f"{heading[:1].upper()}{heading[1:]}."]

        grouped: dict[Direction | OtherRelations, list[str]] = {}
        for rel in self.relates_to:
            definite = isinstance(rel.relationship, Direction)
            grouped.setdefault(rel.relationship, []).append(rel.what.display_name(definite))

        for relationship, names in grouped.items():
            phrase = _RELATION_PHRASES.get(relationship, "Connected to {}.")
            sentences.append(phrase.format(_join_names(names)))
        return " ".join(sentences)

class OpenableObj(Obj):

    def __init__(
        self,
        name: str,
        parent: Obj | None,
        relates_to: list[Relationship],
        description: str | None = None,
        required_key: Obj | None = None,
    ) -> None:
        super().__init__(name, parent, relates_to, description)
        self.is_open = False
        self.required_key = required_key
        self.is_locked = required_key is not None



class Tile(Obj):
    """
    Tile represents a part of the scene, such as a room or a distinct part of the environment such as a meadow, or a place under a tree...
    """
    def __init__(self, name: str, relates_to: list[Relationship], description: str | None = None) -> None:
        super().__init__(name, None, relates_to, description)

    def display_name(self, definite: bool = False) -> str:
        # a place is always specific - "the kitchen", never "a kitchen"
        return f"the {self.name}"

class Person(Obj):
    """
    Person represents a character in the scene, such as a player or an NPC.
    """
    def __init__(self, name: str, parent: Obj | None, relates_to: list[Relationship], description: str | None = None) -> None:
        super().__init__(name, parent, relates_to, description)

    def display_name(self, definite: bool = False) -> str:
        # a person's name is a proper noun - no article
        return self.name