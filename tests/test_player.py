from textadv.obj import Obj, Person
from textadv.player import Player


def test_player_is_a_person():
    player = Player()
    assert isinstance(player, Person)


def test_player_default_name():
    player = Player()
    assert player.name == "player"


def test_player_custom_name():
    player = Player("puck")
    assert player.name == "puck"


def test_player_starts_with_empty_inventory_and_no_active_item():
    player = Player()
    assert player.inventory == set()
    assert player.using is None


def test_player_inventory_holds_objects():
    player = Player()
    sandwich = Obj("sandwich", None, [])
    player.inventory.add(sandwich)
    assert sandwich in player.inventory
