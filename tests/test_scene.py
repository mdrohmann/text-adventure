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
