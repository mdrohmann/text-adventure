from pathlib import Path

import pytest

from textadv.checkpoint import DialogAction, Use2Action
from textadv.loader import StoryLoadError, load_story
from textadv.obj import Direction, Obj, OpenableObj, OtherRelations, Person, Tile
from textadv.player import Player

FIXTURE = Path(__file__).parent / "fixtures" / "tiny_story.yaml"
REAL_STORY = Path(__file__).parent.parent / "stories" / "midsummer_nights_dream.yaml"


def test_load_story_returns_a_scene_at_the_start_tile():
    scene = load_story(FIXTURE)
    assert scene.current_tile.name == "hall"


def test_load_story_builds_the_player_as_a_player_instance():
    scene = load_story(FIXTURE)
    assert isinstance(scene.player, Player)
    assert scene.player.name == "hero"
    assert scene.state.player is scene.player


def test_load_story_resolves_tile_to_tile_directions():
    scene = load_story(FIXTURE)
    garden = scene.current_tile.get_relation(Direction.EAST)
    assert isinstance(garden, Tile)
    assert garden.name == "garden"
    assert garden.get_relation(Direction.WEST) is scene.current_tile


def test_load_story_links_people_and_objects_back_to_their_parent_tile():
    scene = load_story(FIXTURE)
    sage = scene.get_object_by_name("sage")
    key = scene.get_object_by_name("key")

    assert isinstance(sage, Person)
    assert sage.parent is scene.current_tile
    assert scene.current_tile.has_relation(OtherRelations.NEAR)
    assert any(r.what is sage for r in scene.current_tile.relates_to)

    assert isinstance(key, Obj)
    assert key.parent is scene.current_tile
    assert any(r.what is key and r.relationship == OtherRelations.CONTAINS for r in scene.current_tile.relates_to)


def test_load_story_builds_dialog_transitions():
    scene = load_story(FIXTURE)
    sage = scene.get_object_by_name("sage")
    action = DialogAction(scene.player, sage)
    transitions = scene.state.get_transitions_for_action(action)

    assert len(transitions) == 1
    assert transitions[0].dialog.question == "What news?"
    assert transitions[0].result == "The sage nods knowingly."


def test_load_story_builds_use2_transitions_gated_by_priors():
    scene = load_story(FIXTURE)
    key = scene.get_object_by_name("key")
    chest = scene.get_object_by_name("chest")
    action = Use2Action(key, chest)

    # locked behind cp01/cp02, so nothing should be valid yet
    assert scene.state.get_transitions_for_action(action) == []

    for cp_id in ("cp01_greeted_sage", "cp02_gossip_spreads"):
        scene.state.checkpoints.add(_checkpoint(scene, cp_id))

    transitions = scene.state.get_transitions_for_action(action)
    assert len(transitions) == 1
    assert "clicks satisfyingly open" in transitions[0].result


def _checkpoint(scene, checkpoint_id: str):
    for t in scene.state.transitions:
        if t.to.id == checkpoint_id:
            return t.to
    raise AssertionError(f"no transition targets {checkpoint_id!r}")


def test_load_story_end_to_end_playthrough_reaches_every_checkpoint():
    scene = load_story(FIXTURE)
    state = scene.state

    state.run_auto_transitions()
    assert scene.talk("sage", "What news?") == "The sage nods knowingly."
    state.run_auto_transitions()
    assert scene.use2("key", "chest") is not None

    assert len(state.checkpoints) == 3
    # the gossip_a/gossip_b conversation never involves the hero, so it
    # must have resolved on its own
    assert any(t.to.id == "cp02_gossip_spreads" for t in state.auto_log)
    # opening the chest is the fixture's ending beat
    assert state.game_over is True


def test_load_story_parses_is_ending_on_transitions():
    scene = load_story(FIXTURE)
    by_checkpoint = {t.to.id: t for t in scene.state.transitions}

    assert by_checkpoint["cp03_chest_opened"].is_ending is True
    assert by_checkpoint["cp01_greeted_sage"].is_ending is False


def test_load_story_defaults_is_ending_to_false_when_absent():
    scene = load_story(FIXTURE)
    for t in scene.state.transitions:
        if t.to.id != "cp03_chest_opened":
            assert t.is_ending is False


def test_load_story_hides_a_gated_object_before_its_checkpoint():
    scene = load_story(FIXTURE)
    assert scene.get_object_by_name("secret_note") is None
    assert all(o.name != "secret_note" for o in scene.nearby_objects())


def test_load_story_resolves_appears_after_and_reveals_the_object_once_reached():
    scene = load_story(FIXTURE)
    cp = _checkpoint(scene, "cp01_greeted_sage")

    scene.state.checkpoints.add(cp)
    note = scene.get_object_by_name("secret_note")

    assert note is not None
    assert note.appears_after == {cp}
    assert note in scene.nearby_objects()


def test_load_story_raises_for_unknown_checkpoint_in_appears_after(tmp_path):
    broken = tmp_path / "broken.yaml"
    broken.write_text(
        FIXTURE.read_text().replace(
            "appears_after: [cp01_greeted_sage]",
            "appears_after: [cp_does_not_exist]",
        )
    )

    with pytest.raises(StoryLoadError):
        load_story(broken)


def test_load_story_raises_for_unknown_reference(tmp_path):
    broken = tmp_path / "broken.yaml"
    broken.write_text(FIXTURE.read_text().replace("what: garden", "what: nowhere"))

    with pytest.raises(StoryLoadError):
        load_story(broken)


@pytest.mark.skipif(not REAL_STORY.exists(), reason="real story file not present")
def test_real_story_loads_and_completes():
    scene = load_story(REAL_STORY)
    state = scene.state

    def auto():
        state.run_auto_transitions()

    auto()
    scene.talk("egeus", "What troubles you, old man?")
    auto()
    scene.talk("helena", "Why do you chase him through the brambles?")
    auto()
    scene.talk("oberon", "My lord, you sent for me?")
    auto()
    scene.use("flower")
    auto()
    scene.use("dians_bud")
    auto()
    scene.use2("flower", "lysander")
    auto()
    scene.talk("oberon", "My lord, is something wrong?")
    auto()
    scene.use2("flower", "demetrius")
    auto()
    scene.use2("donkey_head", "bottom")
    auto()
    scene.use2("dians_bud", "lysander")
    auto()
    scene.talk("theseus", "Egeus, I will overbear your will this once.")
    auto()
    scene.use("pyramus_and_thisbe_script")
    auto()
    scene.use("broom")
    auto()

    assert len(state.checkpoints) == len(state.transitions) == 18
