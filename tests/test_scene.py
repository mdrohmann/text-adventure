import pytest

from textadv.checkpoint import Checkpoint, DialogAction, State, Transition, Use1Action, Use2Action, Dialog
from textadv.obj import Direction, Obj, OpenableObj, OtherRelations, Person, Relationship, Tile
from textadv.player import Player
from textadv.scene import Scene, find_walk


@pytest.fixture
def two_room_world():
    """kitchen <-door-> garden, with a sandwich in the kitchen and bob in the garden."""
    kitchen = Tile("kitchen", [])
    garden = Tile("garden", [])
    door = OpenableObj("door", None, [
        Relationship(kitchen, Direction.SOUTH),
        Relationship(garden, Direction.NORTH),
    ])
    kitchen.relates_to.append(Relationship(door, Direction.NORTH))
    garden.relates_to.append(Relationship(door, Direction.SOUTH))

    sandwich = Obj("sandwich", kitchen, [])
    kitchen.relates_to.append(Relationship(sandwich, OtherRelations.CONTAINS))

    bob = Person("bob", garden, [])
    garden.relates_to.append(Relationship(bob, OtherRelations.NEAR))

    player = Player()
    state = State([])
    scene = Scene(kitchen, player, state)

    return {
        "scene": scene,
        "kitchen": kitchen,
        "garden": garden,
        "door": door,
        "sandwich": sandwich,
        "bob": bob,
        "player": player,
        "state": state,
    }


@pytest.fixture
def locked_door_world():
    """hall <-iron door (locked, needs brass_key)-> vault, with the key in the hall."""
    hall = Tile("hall", [])
    vault = Tile("vault", [])
    key = Obj("brass_key", hall, [])
    door = OpenableObj("iron_door", None, [
        Relationship(hall, Direction.SOUTH),
        Relationship(vault, Direction.NORTH),
    ], required_key=key)
    hall.relates_to.append(Relationship(door, Direction.NORTH))
    hall.relates_to.append(Relationship(key, OtherRelations.CONTAINS))
    vault.relates_to.append(Relationship(door, Direction.SOUTH))

    player = Player()
    state = State([])
    scene = Scene(hall, player, state)

    return {
        "scene": scene,
        "hall": hall,
        "vault": vault,
        "door": door,
        "key": key,
        "player": player,
        "state": state,
    }


@pytest.fixture
def gated_object_world():
    """A room with a locket that only appears once cp_found_locket is reached."""
    room = Tile("room", [])
    cp = Checkpoint("cp_found_locket")
    locket = Obj("locket", room, [], appears_after={cp})
    room.relates_to.append(Relationship(locket, OtherRelations.CONTAINS))

    player = Player()
    state = State([])
    scene = Scene(room, player, state)

    return {"scene": scene, "room": room, "locket": locket, "checkpoint": cp}


@pytest.fixture
def closed_box_world():
    """A room with a closed wooden box containing a gem."""
    room = Tile("room", [])
    box = OpenableObj("box", room, [])
    gem = Obj("gem", box, [])
    box.relates_to.append(Relationship(gem, OtherRelations.CONTAINS))
    room.relates_to.append(Relationship(box, OtherRelations.CONTAINS))

    player = Player()
    scene = Scene(room, player, State([]))

    return {"scene": scene, "room": room, "box": box, "gem": gem}


def test_gated_object_is_hidden_from_nearby_objects_before_its_checkpoint(gated_object_world):
    scene = gated_object_world["scene"]
    assert gated_object_world["locket"] not in scene.nearby_objects()


def test_gated_object_appears_once_its_checkpoint_is_reached(gated_object_world):
    scene = gated_object_world["scene"]
    scene.state.checkpoints.add(gated_object_world["checkpoint"])
    assert gated_object_world["locket"] in scene.nearby_objects()


def test_get_object_by_name_returns_none_for_a_gated_object_before_its_checkpoint(gated_object_world):
    scene = gated_object_world["scene"]
    assert scene.get_object_by_name("locket") is None


def test_get_object_by_name_finds_a_gated_object_once_its_checkpoint_is_reached(gated_object_world):
    scene = gated_object_world["scene"]
    scene.state.checkpoints.add(gated_object_world["checkpoint"])
    assert scene.get_object_by_name("locket") is gated_object_world["locket"]


def test_inspect_a_gated_object_returns_none_before_its_checkpoint(gated_object_world):
    scene = gated_object_world["scene"]
    assert scene.inspect("locket") is None


def test_ungated_objects_default_to_always_visible(two_room_world):
    # Obj/Person default to an empty appears_after set, so nothing about
    # existing (non-gated) content should change.
    assert two_room_world["sandwich"].appears_after == set()


def test_scene_starts_at_the_given_tile(two_room_world):
    scene = two_room_world["scene"]
    assert scene.current_tile is two_room_world["kitchen"]


def test_move_blocked_by_closed_door(two_room_world):
    scene = two_room_world["scene"]
    assert scene.move(Direction.NORTH) is False
    assert scene.current_tile is two_room_world["kitchen"]


def test_move_blocked_returns_none_without_hanging(two_room_world):
    # a relation that leads to neither a Tile nor an OpenableObj must not
    # send move_possible into an infinite loop
    scene = two_room_world["scene"]
    decoration = Obj("mural", None, [])
    scene.current_tile.relates_to.append(Relationship(decoration, Direction.WEST))

    assert scene.move_possible(Direction.WEST) is None


def test_move_succeeds_through_an_open_door(two_room_world):
    scene = two_room_world["scene"]
    two_room_world["door"].is_open = True

    assert scene.move(Direction.NORTH) is True
    assert scene.current_tile is two_room_world["garden"]


def test_move_with_no_relation_in_that_direction(two_room_world):
    scene = two_room_world["scene"]
    assert scene.move(Direction.EAST) is False


def test_get_object_by_name_finds_object_across_the_graph(two_room_world):
    scene = two_room_world["scene"]
    assert scene.get_object_by_name("sandwich") is two_room_world["sandwich"]


def test_get_object_by_name_returns_none_for_unknown_name(two_room_world):
    scene = two_room_world["scene"]
    assert scene.get_object_by_name("nonexistent") is None


def test_pick_up_moves_object_into_inventory(two_room_world):
    scene = two_room_world["scene"]
    sandwich = two_room_world["sandwich"]

    scene.pick_up("sandwich")

    assert sandwich in scene.player.inventory
    assert sandwich.parent is scene.player


def test_pick_up_removes_object_from_its_former_location(two_room_world):
    scene = two_room_world["scene"]
    sandwich = two_room_world["sandwich"]
    kitchen = two_room_world["kitchen"]

    scene.pick_up("sandwich")

    assert all(r.what is not sandwich for r in kitchen.relates_to)
    assert sandwich not in scene.nearby_objects()


def test_pick_up_returns_a_narrative_message(two_room_world):
    scene = two_room_world["scene"]
    assert scene.pick_up("sandwich") == "You pick up a sandwich."


def test_pick_up_unknown_object_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.pick_up("nonexistent") is None


def test_pick_up_a_person_is_refused(two_room_world):
    scene = two_room_world["scene"]
    assert scene.pick_up("bob") is None


def test_pick_up_a_tile_is_refused(two_room_world):
    scene = two_room_world["scene"]
    assert scene.pick_up("garden") is None


def test_pick_up_already_carried_object_is_a_no_op_with_a_message(two_room_world):
    scene = two_room_world["scene"]
    scene.pick_up("sandwich")
    result = scene.pick_up("sandwich")
    assert result == "You are already carrying the sandwich."
    assert len(scene.player.inventory) == 1


def test_carried_objects_are_findable_from_any_tile(two_room_world):
    scene = two_room_world["scene"]
    two_room_world["door"].is_open = True
    scene.pick_up("sandwich")

    scene.move(Direction.NORTH)  # kitchen -> garden

    assert scene.get_object_by_name("sandwich") is two_room_world["sandwich"]


def test_drop_moves_object_back_into_the_current_tile(two_room_world):
    scene = two_room_world["scene"]
    sandwich = two_room_world["sandwich"]
    two_room_world["door"].is_open = True

    scene.pick_up("sandwich")
    scene.move(Direction.NORTH)  # kitchen -> garden
    result = scene.drop("sandwich")

    assert result == "You set down the sandwich."
    assert sandwich not in scene.player.inventory
    assert sandwich.parent is scene.current_tile
    assert sandwich in scene.nearby_objects()


def test_drop_object_not_carried_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.drop("sandwich") is None


def test_drop_unknown_object_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.drop("nonexistent") is None


def test_nearby_objects_only_includes_things_in_the_current_tile(two_room_world):
    scene = two_room_world["scene"]
    assert scene.nearby_objects() == [two_room_world["sandwich"]]


def test_nearby_objects_excludes_tile_exits(two_room_world):
    scene = two_room_world["scene"]
    two_room_world["door"].is_open = True
    assert all(o.name != "door" for o in scene.nearby_objects())


def test_nearby_objects_changes_as_the_player_moves(two_room_world):
    scene = two_room_world["scene"]
    two_room_world["door"].is_open = True
    scene.move(Direction.NORTH)
    assert scene.nearby_objects() == [two_room_world["bob"]]


def test_nearby_objects_excludes_the_player():
    kitchen = Tile("kitchen", [])
    player = Player()
    kitchen.relates_to.append(Relationship(player, OtherRelations.NEAR))
    scene = Scene(kitchen, player, State([]))

    assert player not in scene.nearby_objects()


def test_nearby_doors_finds_openables_reachable_via_an_exit(two_room_world):
    scene = two_room_world["scene"]
    assert scene.nearby_doors() == [two_room_world["door"]]


def test_nearby_doors_excludes_the_door_from_nearby_objects(two_room_world):
    # doors sit on a Direction relation (they're exits), not room contents
    scene = two_room_world["scene"]
    assert two_room_world["door"] not in scene.nearby_objects()


def test_nearby_doors_empty_when_no_exits(two_room_world):
    scene = two_room_world["scene"]
    scene.current_tile = Tile("closet", [])
    assert scene.nearby_doors() == []


def test_find_walk_handles_cyclic_graphs_without_recursing_forever():
    a = Tile("a", [])
    b = Tile("b", [])
    a.relates_to.append(Relationship(b, Direction.EAST))
    b.relates_to.append(Relationship(a, Direction.WEST))  # cycle back to a

    assert find_walk(a, lambda o: o.name == "b") is b
    assert find_walk(a, lambda o: o.name == "does-not-exist") is None


def test_inspect_returns_description(two_room_world):
    scene = two_room_world["scene"]
    assert scene.inspect("sandwich") == "sandwich"


def test_inspect_unknown_object_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.inspect("nonexistent") is None


def test_inspect_closed_openable_hides_its_relationships(closed_box_world):
    scene = closed_box_world["scene"]
    result = scene.inspect("box")
    assert "gem" not in result


def test_inspect_open_openable_reveals_its_relationships(closed_box_world):
    scene = closed_box_world["scene"]
    scene.open("box")

    result = scene.inspect("box")

    assert "gem" in result
    assert "Here you find a gem." in result


def test_use_triggers_matching_transition_and_updates_state(two_room_world):
    scene = two_room_world["scene"]
    sandwich = two_room_world["sandwich"]
    checkpoint = Checkpoint("ate_sandwich")
    scene.state.transitions.append(
        Transition(
            to=checkpoint,
            priors=set(),
            negations=set(),
            action=Use1Action(sandwich),
            dialog=None,
            result="You eat the sandwich.",
        )
    )
    scene.state.action_to_transitions = {Use1Action(sandwich): scene.state.transitions}

    result = scene.use("sandwich")

    assert result == "You eat the sandwich."
    assert checkpoint in scene.state.checkpoints


def test_use_unknown_object_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.use("nonexistent") is None


def test_use2_triggers_matching_transition(two_room_world):
    scene = two_room_world["scene"]
    sandwich = two_room_world["sandwich"]
    bob = two_room_world["bob"]
    checkpoint = Checkpoint("gave_bob_sandwich")
    action = Use2Action(sandwich, bob)
    t = Transition(
        to=checkpoint, priors=set(), negations=set(),
        action=action, dialog=None, result="Bob accepts the sandwich.",
    )
    scene.state.transitions.append(t)
    scene.state.action_to_transitions = {action: [t]}

    result = scene.use2("sandwich", "bob")

    assert result == "Bob accepts the sandwich."
    assert checkpoint in scene.state.checkpoints


def test_use2_returns_none_if_either_object_missing(two_room_world):
    scene = two_room_world["scene"]
    assert scene.use2("sandwich", "nonexistent") is None
    assert scene.use2("nonexistent", "sandwich") is None


def test_dialog_lists_available_questions(two_room_world):
    scene = two_room_world["scene"]
    bob = two_room_world["bob"]
    action = DialogAction(scene.player, bob)
    dialog = Dialog(question="How are you?", answer="Fine, thanks.")
    t = Transition(
        to=Checkpoint("greeted_bob"), priors=set(), negations=set(),
        action=action, dialog=dialog, result="Bob greets you back.",
    )
    scene.state.transitions.append(t)
    scene.state.action_to_transitions = {action: [t]}

    assert scene.dialog("bob") == [dialog]


def test_dialog_with_non_person_returns_empty_list(two_room_world):
    scene = two_room_world["scene"]
    assert scene.dialog("sandwich") == []


def test_talk_fires_the_transition_for_the_matching_question(two_room_world):
    scene = two_room_world["scene"]
    bob = two_room_world["bob"]
    action = DialogAction(scene.player, bob)
    dialog = Dialog(question="How are you?", answer="Fine, thanks.")
    checkpoint = Checkpoint("greeted_bob")
    t = Transition(
        to=checkpoint, priors=set(), negations=set(),
        action=action, dialog=dialog, result="Bob greets you back.",
    )
    scene.state.transitions.append(t)
    scene.state.action_to_transitions = {action: [t]}

    result = scene.talk("bob", "How are you?")

    assert result == "Bob greets you back."
    assert checkpoint in scene.state.checkpoints


def test_talk_with_unmatched_question_returns_none(two_room_world):
    scene = two_room_world["scene"]
    bob = two_room_world["bob"]
    action = DialogAction(scene.player, bob)
    dialog = Dialog(question="How are you?", answer="Fine, thanks.")
    t = Transition(
        to=Checkpoint("greeted_bob"), priors=set(), negations=set(),
        action=action, dialog=dialog, result="Bob greets you back.",
    )
    scene.state.transitions.append(t)
    scene.state.action_to_transitions = {action: [t]}

    assert scene.talk("bob", "What is the meaning of life?") is None


def test_talk_with_non_person_returns_none(two_room_world):
    scene = two_room_world["scene"]
    assert scene.talk("sandwich", "anything?") is None


def test_open_fails_while_locked(locked_door_world):
    scene = locked_door_world["scene"]
    assert scene.open("iron_door") is None
    assert locked_door_world["door"].is_open is False


def test_use2_with_the_matching_key_unlocks_the_door(locked_door_world):
    scene = locked_door_world["scene"]
    door = locked_door_world["door"]

    result = scene.use2("brass_key", "iron_door")

    assert door.is_locked is False
    assert "unlock" in result
    assert door.is_open is False  # unlocking and opening are separate steps


def test_use2_with_the_wrong_key_does_not_unlock(locked_door_world):
    scene = locked_door_world["scene"]
    door = locked_door_world["door"]
    wrong_key = Obj("copper_key", locked_door_world["hall"], [])
    locked_door_world["hall"].relates_to.append(Relationship(wrong_key, OtherRelations.CONTAINS))

    scene.use2("copper_key", "iron_door")

    assert door.is_locked is True


def test_open_succeeds_once_unlocked(locked_door_world):
    scene = locked_door_world["scene"]
    door = locked_door_world["door"]
    scene.use2("brass_key", "iron_door")

    result = scene.open("iron_door")

    assert result == "You open the iron_door."
    assert door.is_open is True


def test_open_already_open_returns_a_message_not_none(locked_door_world):
    scene = locked_door_world["scene"]
    scene.use2("brass_key", "iron_door")
    scene.open("iron_door")

    result = scene.open("iron_door")

    assert result is not None
    assert "already open" in result


def test_open_non_openable_object_returns_none(locked_door_world):
    scene = locked_door_world["scene"]
    assert scene.open("brass_key") is None


def test_open_unknown_object_returns_none(locked_door_world):
    scene = locked_door_world["scene"]
    assert scene.open("nonexistent") is None


def test_unlocking_and_opening_lets_the_player_move_through(locked_door_world):
    scene = locked_door_world["scene"]
    scene.use2("brass_key", "iron_door")
    scene.open("iron_door")

    assert scene.move(Direction.NORTH) is True
    assert scene.current_tile is locked_door_world["vault"]


def test_openable_object_without_a_key_can_be_opened_directly(two_room_world):
    scene = two_room_world["scene"]
    result = scene.open("door")

    assert result == "You open the door."
    assert two_room_world["door"].is_open is True
