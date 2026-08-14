from pathlib import Path

import pytest

from textadv.checkpoint import State
from textadv.cli import (
    build_drop_menu,
    build_inspect_menu,
    build_menu,
    build_objects_menu,
    build_open_menu,
    build_pickup_menu,
    run,
)
from textadv.loader import load_story
from textadv.obj import Direction, Obj, OpenableObj, OtherRelations, Relationship, Tile
from textadv.player import Player
from textadv.scene import Scene

FIXTURE = Path(__file__).parent / "fixtures" / "tiny_story.yaml"


@pytest.fixture
def scene():
    return load_story(FIXTURE)


def _labels(scene):
    return [o.label for o in build_menu(scene)]


def test_menu_lists_available_movement():
    scene = load_story(FIXTURE)
    assert "Go east to the garden" in _labels(scene)


def test_menu_excludes_blocked_directions(scene):
    # hall only has an east exit in the fixture
    assert not any(l.startswith("Go north") for l in _labels(scene))
    assert not any(l.startswith("Go west") for l in _labels(scene))


def test_menu_lists_ask_option_for_a_currently_valid_dialog(scene):
    assert 'Ask sage: "What news?"' in _labels(scene)


def test_menu_does_not_offer_dialog_that_does_not_involve_the_player(scene):
    # gossip_a/gossip_b only ever talk to each other, and that resolves
    # automatically - the hero should never be offered it as a menu choice
    assert not any(l.startswith("Ask gossip_a") for l in _labels(scene))
    assert not any(l.startswith("Ask gossip_b") for l in _labels(scene))


def test_menu_always_offers_inventory_and_look(scene):
    labels = _labels(scene)
    assert "Check your inventory" in labels
    assert "Look around again" in labels


def _pick_up(scene, label: str) -> None:
    [option] = [o for o in build_pickup_menu(scene) if o.label == label]
    option.perform()


def _drop(scene, label: str) -> None:
    [option] = [o for o in build_drop_menu(scene) if o.label == label]
    option.perform()


def test_menu_offers_a_single_objects_entry_at_top_level(scene):
    assert "Objects..." in _labels(scene)


def test_objects_entry_absent_when_nothing_is_around():
    from textadv.checkpoint import State
    from textadv.obj import Tile
    from textadv.player import Player
    from textadv.scene import Scene

    empty_room = Tile("void", [])
    scene = Scene(empty_room, Player(), State([]))

    assert "Objects..." not in _labels(scene)


def test_objects_menu_offers_verb_selection(scene):
    verb_labels = [o.label for o in build_objects_menu(scene)]
    assert "Pick up..." in verb_labels
    assert "Inspect..." in verb_labels
    # nothing carried yet, so there's nothing to drop
    assert "Drop..." not in verb_labels


def test_pickup_menu_lists_nearby_portable_objects(scene):
    assert "the key" in [o.label for o in build_pickup_menu(scene)]


def test_pickup_menu_excludes_a_gated_object_before_its_checkpoint(scene):
    assert not any("secret note" in o.label for o in build_pickup_menu(scene))


def test_pickup_menu_includes_a_gated_object_once_its_checkpoint_is_reached(scene):
    [ask] = [o for o in build_menu(scene) if o.label.startswith("Ask sage")]
    ask.perform()

    assert "the secret note" in [o.label for o in build_pickup_menu(scene)]


def test_pickup_menu_excludes_people(scene):
    assert not any(l.startswith("sage") for l in [o.label for o in build_pickup_menu(scene)])


def test_inspect_menu_lists_everything_in_the_room(scene):
    labels = [o.label for o in build_inspect_menu(scene)]
    assert "sage" in labels
    assert "the key" in labels


def test_inspect_menu_does_not_include_things_in_other_rooms(scene):
    assert not any("chest" in l for l in [o.label for o in build_inspect_menu(scene)])


def test_inspecting_a_closed_openable_via_the_menu_hides_its_contents():
    room = Tile("room", [])
    box = OpenableObj("box", room, [])
    gem = Obj("gem", box, [])
    box.relates_to.append(Relationship(gem, OtherRelations.CONTAINS))
    room.relates_to.append(Relationship(box, OtherRelations.CONTAINS))
    scene = Scene(room, Player(), State([]))

    [inspect_box] = [o for o in build_inspect_menu(scene) if o.label == "the box"]
    result = inspect_box.perform()
    assert "gem" not in result

    scene.open("box")
    result = inspect_box.perform()
    assert "gem" in result


def test_picking_up_moves_the_item_from_pick_up_menu_to_drop_menu(scene):
    _pick_up(scene, "the key")

    assert "the key" not in [o.label for o in build_pickup_menu(scene)]
    assert "the key" in [o.label for o in build_drop_menu(scene)]
    assert "Drop..." in [o.label for o in build_objects_menu(scene)]


def test_carried_object_stays_inspectable_from_a_different_room(scene):
    _pick_up(scene, "the key")
    scene.move(Direction.EAST)  # -> garden

    assert "the key" in [o.label for o in build_inspect_menu(scene)]


def test_dropping_moves_the_item_back_to_pick_up_menu(scene):
    _pick_up(scene, "the key")
    _drop(scene, "the key")

    assert "the key" in [o.label for o in build_pickup_menu(scene)]
    assert "the key" not in [o.label for o in build_drop_menu(scene)]


def test_menu_offers_use2_by_target_location_even_when_the_item_is_elsewhere():
    # the key lives in the hall, but once the priors are met, "use key on
    # chest" should show up while standing in the garden (where the chest
    # is), mirroring how the real story lets you use a far-off item on
    # someone/something local - there's no separate carrying simulation.
    scene = load_story(FIXTURE)
    for opt in build_menu(scene):
        if opt.label.startswith("Ask sage"):
            opt.perform()
            break
    scene.state.run_auto_transitions()

    scene.move(Direction.EAST)  # -> garden, where the chest is
    assert scene.current_tile.name == "garden"
    assert "Use the key on the chest" in _labels(scene)


def test_use2_works_when_the_item_was_actually_picked_up_and_carried_over():
    scene = load_story(FIXTURE)
    [ask] = [o for o in build_menu(scene) if o.label.startswith("Ask sage")]
    ask.perform()
    scene.state.run_auto_transitions()

    _pick_up(scene, "the key")
    assert scene.get_object_by_name("key") in scene.player.inventory

    scene.move(Direction.EAST)  # -> garden, carrying the key
    [use2] = [o for o in build_menu(scene) if o.label == "Use the key on the chest"]
    result = use2.perform()

    assert "clicks satisfyingly open" in result


def test_performing_a_menu_option_fires_the_underlying_transition(scene):
    [ask_option] = [o for o in build_menu(scene) if o.label.startswith("Ask sage")]
    result = ask_option.perform()
    assert "The sage nods knowingly." in result
    assert any(t.result in result for t in scene.state.transitions if t.to in scene.state.checkpoints)


def test_asking_shows_who_says_what(scene):
    [ask_option] = [o for o in build_menu(scene) if o.label.startswith("Ask sage")]
    result = ask_option.perform()

    assert "hero:" in result
    assert "What news?" in result
    assert "sage:" in result
    assert "The garden gate is unlocked" in result
    # names are bold-coded for the terminal
    assert "\x1b[1mhero:\x1b[0m" in result
    assert "\x1b[1msage:\x1b[0m" in result


def test_auto_triggered_dialog_gets_a_meanwhile_prefix_and_speaker_attribution():
    from textadv.cli import _print_auto_dialogs

    scene = load_story(FIXTURE)
    [ask] = [o for o in build_menu(scene) if o.label.startswith("Ask sage")]
    ask.perform()

    printed: list[str] = []
    _print_auto_dialogs(scene, printed.append)

    assert len(printed) == 1
    assert printed[0].startswith("Meanwhile:")
    assert "\x1b[1mgossip a:\x1b[0m Did you hear?" in printed[0]
    assert "\x1b[1mgossip b:\x1b[0m Yes, everyone knows by now!" in printed[0]
    assert "Word spreads through the garden like wildfire." in printed[0]


def _make_driver(*responses: str):
    """Build an (input_func, print_func, lines) trio that drives run() the
    way a real player would: each response is matched against the most
    recently printed numbered menu (so option positions never need to be
    hardcoded), "b" means back out one level, and "q" is sent once the
    scripted responses run out.
    """
    lines: list[str] = []
    queue = iter(responses)

    def fake_print(line: str) -> None:
        lines.append(line)

    def fake_input(prompt: str) -> str:
        try:
            target = next(queue)
        except StopIteration:
            return "q"
        if target == "b":
            return "b"
        for line in reversed(lines):
            stripped = line.strip()
            prefix, sep, label = stripped.partition(". ")
            if sep and prefix.isdigit() and target in label:
                return prefix
        raise AssertionError(f"no menu option contains {target!r} in:\n" + "\n".join(lines))

    return fake_input, fake_print, lines


def test_run_plays_through_the_fixture_story_via_numbered_choices():
    # run() owns its Scene internally, so drive it by reading the numbered
    # menu it just printed (the same transcript a real player would see)
    # rather than hardcoding option positions or building a shadow Scene.
    fake_input, fake_print, lines = _make_driver("Ask sage", "Go east", "Use the key on the chest")

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    joined = "\n".join(lines)
    assert "sage nods knowingly" in joined
    assert "Word spreads through the garden" in joined
    assert "clicks satisfyingly open" in joined


def test_run_prints_the_end_and_stops_once_the_story_ends():
    # opening the chest is tiny_story's ending beat
    fake_input, fake_print, lines = _make_driver("Ask sage", "Go east", "Use the key on the chest")

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    assert lines[-1] == "THE END!"
    # no further menu was printed after the ending fired
    assert not any(l.strip() == "What will you do?" for l in lines[lines.index("THE END!"):])


def test_run_does_not_ask_for_more_input_once_the_story_ends():
    # a queued response is left unconsumed after the ending beat - if run()
    # looped back for another prompt, it would print another menu (and fail
    # to parse "b" as a valid choice at the root level), so the transcript
    # would no longer end on "THE END!"
    fake_input, fake_print, lines = _make_driver("Ask sage", "Go east", "Use the key on the chest", "b")

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    assert lines[-1] == "THE END!"


def test_run_can_pick_up_and_carry_an_item_through_the_nested_menu():
    fake_input, fake_print, lines = _make_driver(
        "Ask sage", "Objects...", "Pick up...", "the key", "b", "b",
        "Go east", "Use the key on the chest",
    )

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    joined = "\n".join(lines)
    assert "You pick up" in joined
    assert "clicks satisfyingly open" in joined


def test_run_back_returns_to_the_parent_menu_without_quitting():
    fake_input, fake_print, lines = _make_driver("Objects...", "b", "Ask sage")

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    # after backing out of Objects..., the top-level menu (with "Ask sage")
    # must still be reachable - proves "b" didn't quit the whole game
    assert "sage nods knowingly" in "\n".join(lines)


def test_run_quit_from_a_nested_submenu_exits_the_whole_game():
    fake_input, fake_print, lines = _make_driver("Objects...", "Pick up...")
    # the driver sends "q" once its scripted responses are exhausted, so
    # this quits from two levels deep

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    # nothing printed after the pick-up submenu (no bounce back to a parent
    # menu before exiting)
    assert lines[-1].strip() in ("b. Back", "q. Quit")


def test_run_auto_backs_out_of_a_submenu_that_just_emptied():
    # the hall in the fixture has exactly one pickupable item ("key") -
    # taking it should empty the "Pick up..." submenu and bounce back to
    # the verb menu on its own, rather than sitting on an empty list
    fake_input, fake_print, lines = _make_driver("Objects...", "Pick up...", "the key")

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    assert "Nothing more here." in lines


def test_run_stops_cleanly_on_eof():
    def fake_input(prompt: str) -> str:
        raise EOFError

    lines: list[str] = []
    run(FIXTURE, input_func=fake_input, print_func=lines.append)
    assert lines[0] == load_story(FIXTURE).describe_tile()


def test_run_reprompts_on_invalid_choice():
    commands = iter(["not-a-number", "q"])

    def fake_input(prompt: str) -> str:
        return next(commands)

    lines: list[str] = []
    run(FIXTURE, input_func=fake_input, print_func=lines.append)
    assert any("pick a number" in l for l in lines)


def test_run_reprompts_on_out_of_range_choice():
    commands = iter(["999", "q"])

    def fake_input(prompt: str) -> str:
        return next(commands)

    lines: list[str] = []
    run(FIXTURE, input_func=fake_input, print_func=lines.append)
    assert any("pick a number" in l for l in lines)


def _locked_door_scene():
    """hall <-iron_door (locked, needs brass_key)-> vault, key in the hall."""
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

    return Scene(hall, Player(), State([]))


def test_use_key_on_door_option_offered_when_both_reachable():
    scene = _locked_door_scene()
    assert "Use the brass key on the iron door" in _labels(scene)


def test_use_key_on_door_option_absent_once_unlocked():
    scene = _locked_door_scene()
    [option] = [o for o in build_menu(scene) if o.label == "Use the brass key on the iron door"]
    option.perform()

    assert "Use the brass key on the iron door" not in _labels(scene)


def test_open_verb_absent_while_locked():
    scene = _locked_door_scene()
    assert "Open..." not in [o.label for o in build_objects_menu(scene)]


def test_open_verb_present_once_unlocked():
    scene = _locked_door_scene()
    [unlock] = [o for o in build_menu(scene) if o.label == "Use the brass key on the iron door"]
    unlock.perform()

    assert "Open..." in [o.label for o in build_objects_menu(scene)]
    assert "the iron door" in [o.label for o in build_open_menu(scene)]


def test_performing_open_menu_option_opens_the_door_and_allows_movement():
    scene = _locked_door_scene()
    [unlock] = [o for o in build_menu(scene) if o.label == "Use the brass key on the iron door"]
    unlock.perform()

    [open_option] = [o for o in build_open_menu(scene) if o.label == "the iron door"]
    result = open_option.perform()

    assert result == "You open the iron_door."
    assert scene.move(Direction.NORTH) is True
    assert scene.current_tile.name == "vault"


def test_open_verb_disappears_from_objects_menu_once_door_is_open():
    scene = _locked_door_scene()
    [unlock] = [o for o in build_menu(scene) if o.label == "Use the brass key on the iron door"]
    unlock.perform()
    [open_option] = [o for o in build_open_menu(scene) if o.label == "the iron door"]
    open_option.perform()

    assert "Open..." not in [o.label for o in build_objects_menu(scene)]
