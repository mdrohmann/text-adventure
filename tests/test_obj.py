import pytest

from textadv.obj import (
    Direction,
    Obj,
    OpenableObj,
    OtherRelations,
    Person,
    Relationship,
    Tile,
)


def test_get_relation_returns_related_object_or_none():
    kitchen = Tile("kitchen", [])
    garden = Tile("garden", [])
    kitchen.relates_to.append(Relationship(garden, Direction.EAST))

    assert kitchen.get_relation(Direction.EAST) is garden
    assert kitchen.get_relation(Direction.WEST) is None


def test_get_relation_returns_first_match_for_duplicate_relations():
    kitchen = Tile("kitchen", [])
    sandwich = Obj("sandwich", kitchen, [])
    knife = Obj("knife", kitchen, [])
    kitchen.relates_to.append(Relationship(sandwich, OtherRelations.CONTAINS))
    kitchen.relates_to.append(Relationship(knife, OtherRelations.CONTAINS))

    assert kitchen.get_relation(OtherRelations.CONTAINS) is sandwich


def test_describe_without_details_returns_bare_name():
    sandwich = Obj("sandwich", None, [])
    assert sandwich.describe() == "sandwich"
    assert sandwich.describe(details=False) == "sandwich"


def test_describe_with_details_lists_relationships():
    kitchen = Tile("kitchen", [])
    sandwich = Obj("sandwich", kitchen, [])
    kitchen.relates_to.append(Relationship(sandwich, OtherRelations.CONTAINS))

    description = kitchen.describe(details=True)
    assert description.startswith("The kitchen.")
    assert "Here you find a sandwich." in description


def test_describe_with_details_groups_and_joins_same_relationship():
    kitchen = Tile("kitchen", [])
    sandwich = Obj("sandwich", kitchen, [])
    knife = Obj("knife", kitchen, [])
    apple = Obj("apple", kitchen, [])
    kitchen.relates_to.append(Relationship(sandwich, OtherRelations.CONTAINS))
    kitchen.relates_to.append(Relationship(knife, OtherRelations.CONTAINS))
    kitchen.relates_to.append(Relationship(apple, OtherRelations.CONTAINS))

    description = kitchen.describe(details=True)
    assert "Here you find a sandwich, a knife, and an apple." in description


def test_describe_with_details_uses_direction_phrasing_and_definite_article():
    kitchen = Tile("kitchen", [])
    garden = Tile("garden", [])
    kitchen.relates_to.append(Relationship(garden, Direction.NORTH))

    description = kitchen.describe(details=True)
    assert "To the north lies the garden." in description


def test_describe_with_details_gives_people_no_article():
    kitchen = Tile("kitchen", [])
    bob = Person("bob", kitchen, [])
    kitchen.relates_to.append(Relationship(bob, OtherRelations.NEAR))

    description = kitchen.describe(details=True)
    assert "Nearby is bob." in description


def test_indefinite_article_depends_on_leading_sound():
    assert Obj("sandwich", None, []).indefinite_article() == "a"
    assert Obj("apple", None, []).indefinite_article() == "an"


def test_obj_display_name_uses_indefinite_article_by_default():
    assert Obj("sandwich", None, []).display_name() == "a sandwich"
    assert Obj("apple", None, []).display_name() == "an apple"


def test_obj_display_name_uses_definite_article_when_requested():
    assert Obj("sandwich", None, []).display_name(definite=True) == "the sandwich"


def test_tile_display_name_is_always_definite():
    kitchen = Tile("kitchen", [])
    assert kitchen.display_name() == "the kitchen"
    assert kitchen.display_name(definite=False) == "the kitchen"


def test_person_display_name_has_no_article():
    bob = Person("bob", None, [])
    assert bob.display_name() == "bob"
    assert bob.display_name(definite=True) == "bob"


def test_openable_obj_starts_closed():
    door = OpenableObj("door", None, [])
    assert door.is_open is False


def test_openable_obj_is_an_obj_and_can_be_opened():
    door = OpenableObj("door", None, [])
    door.is_open = True
    assert isinstance(door, Obj)
    assert door.is_open is True


def test_openable_obj_without_a_key_starts_unlocked():
    door = OpenableObj("door", None, [])
    assert door.required_key is None
    assert door.is_locked is False


def test_openable_obj_with_a_key_starts_locked():
    key = Obj("key", None, [])
    door = OpenableObj("door", None, [], required_key=key)
    assert door.required_key is key
    assert door.is_locked is True


def test_tile_forces_parent_to_none():
    kitchen = Tile("kitchen", [Relationship(Tile("garden", []), Direction.EAST)])
    assert kitchen.parent is None


def test_person_is_an_obj():
    bob = Person("bob", None, [])
    assert isinstance(bob, Obj)
    assert bob.name == "bob"


@pytest.mark.parametrize("relationship", [Direction.NORTH, OtherRelations.NEAR])
def test_has_relation_works_for_direction_and_other_relations(relationship):
    a = Obj("a", None, [])
    b = Obj("b", None, [])
    a.relates_to.append(Relationship(b, relationship))
    assert a.has_relation(relationship) is True
