from pathlib import Path

import pytest

from textadv.cli import build_menu, run
from textadv.loader import load_story
from textadv.obj import Direction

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


def test_menu_lists_inspect_for_everything_in_the_room(scene):
    labels = _labels(scene)
    assert "Inspect sage" in labels
    assert "Inspect the key" in labels


def test_menu_does_not_inspect_things_in_other_rooms(scene):
    assert not any("chest" in l for l in _labels(scene))


def test_menu_always_offers_inventory_and_look(scene):
    labels = _labels(scene)
    assert "Check your inventory" in labels
    assert "Look around again" in labels


def test_menu_offers_pick_up_for_nearby_portable_objects(scene):
    assert "Pick up the key" in _labels(scene)


def test_menu_does_not_offer_pick_up_for_people(scene):
    assert not any(l.startswith("Pick up sage") for l in _labels(scene))


def test_picking_up_swaps_pick_up_for_drop_in_the_menu(scene):
    [option] = [o for o in build_menu(scene) if o.label == "Pick up the key"]
    option.perform()

    labels = _labels(scene)
    assert "Drop the key" in labels
    assert "Pick up the key" not in labels


def test_carried_object_stays_inspectable_from_a_different_room(scene):
    [option] = [o for o in build_menu(scene) if o.label == "Pick up the key"]
    option.perform()
    scene.move(Direction.EAST)  # -> garden

    assert "Inspect the key" in _labels(scene)


def test_dropping_swaps_drop_for_pick_up_back_in_the_room(scene):
    [pick_up] = [o for o in build_menu(scene) if o.label == "Pick up the key"]
    pick_up.perform()

    [drop] = [o for o in build_menu(scene) if o.label == "Drop the key"]
    drop.perform()

    labels = _labels(scene)
    assert "Pick up the key" in labels
    assert "Drop the key" not in labels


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

    [pick_up] = [o for o in build_menu(scene) if o.label == "Pick up the key"]
    pick_up.perform()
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


def test_run_plays_through_the_fixture_story_via_numbered_choices():
    # run() owns its Scene internally, so drive it by reading the numbered
    # menu it just printed (the same transcript a real player would see)
    # rather than hardcoding option positions or building a shadow Scene.
    lines: list[str] = []

    def fake_print(line: str) -> None:
        lines.append(line)

    def pick(label_substring: str) -> str:
        for line in reversed(lines):
            stripped = line.strip()
            prefix, sep, label = stripped.partition(". ")
            if sep and prefix.isdigit() and label_substring in label:
                return prefix
        raise AssertionError(f"no menu option contains {label_substring!r} in:\n" + "\n".join(lines))

    responses = iter(["Ask sage", "Go east", "Use the key on the chest"])

    def fake_input(prompt: str) -> str:
        try:
            return pick(next(responses))
        except StopIteration:
            return "q"

    run(FIXTURE, input_func=fake_input, print_func=fake_print)

    joined = "\n".join(lines)
    assert "sage nods knowingly" in joined
    assert "Word spreads through the garden" in joined
    assert "clicks satisfyingly open" in joined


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
