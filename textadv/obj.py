from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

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


@dataclass
class Relationship:
    what: Obj
    relationship: Direction | OtherRelations

class Obj:
    
    def __init__(self, name: str, parent: Obj | None, relates_to: list[Relationship]) -> None:
        self.name = name
        self.parent = parent
        self.relates_to = relates_to

    def has_relation(self, relationship: Direction | OtherRelations) -> bool:
        return any(r.relationship == relationship for r in self.relates_to)

    def get_relation(self, relationship: Direction | OtherRelations) -> Obj | None:
        for r in self.relates_to:
            if r.relationship == relationship:
                return r.what
        return None

    def describe(self, details: bool=False) -> str:
        if details:
            """
            Describe the object in detail, including its direct relationships.
            """
            description = f"{self.name}:\n"
            for rel in self.relates_to:
                description += f"  - {rel.relationship.name} {rel.what.name}\n"
            return description.strip()
        return f"{self.name}"

class OpenableObj(Obj):

    def __init__(self, name: str, parent: Obj | None, relates_to: list[Relationship]) -> None:
        super().__init__(name, parent, relates_to)
        self.is_open = False



class Tile(Obj):
    """
    Tile represents a part of the scene, such as a room or a distinct part of the environment such as a meadow, or a place under a tree...
    """
    def __init__(self, name: str, relates_to: list[Relationship]) -> None:
        super().__init__(name, None, relates_to)

class Person(Obj):
    """
    Person represents a character in the scene, such as a player or an NPC.
    """
    def __init__(self, name: str, parent: Obj | None, relates_to: list[Relationship]) -> None:
        super().__init__(name, parent, relates_to)