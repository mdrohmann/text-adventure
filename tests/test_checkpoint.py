from textadv.checkpoint import (
    Checkpoint,
    Dialog,
    DialogAction,
    State,
    Transition,
    Use1Action,
    Use2Action,
)
from textadv.obj import Obj, Person


def test_checkpoints_with_same_id_are_equal_and_hash_equal():
    a = Checkpoint("cp01")
    b = Checkpoint("cp01")
    assert a == b
    assert hash(a) == hash(b)
    assert {a, b} == {a}


def test_checkpoints_with_different_ids_are_distinct():
    a = Checkpoint("cp01")
    b = Checkpoint("cp02")
    assert a != b


def test_actions_with_same_payload_are_equal_and_hash_equal():
    sandwich = Obj("sandwich", None, [])
    assert Use1Action(sandwich) == Use1Action(sandwich)
    assert hash(Use1Action(sandwich)) == hash(Use1Action(sandwich))


def test_use2_action_distinguishes_what_and_on():
    knife = Obj("knife", None, [])
    bread = Obj("bread", None, [])
    assert Use2Action(knife, bread) != Use2Action(bread, knife)


def test_dialog_action_equality_is_order_independent():
    puck = Person("puck", None, [])
    oberon = Person("oberon", None, [])
    assert DialogAction(puck, oberon) == DialogAction(oberon, puck)
    assert hash(DialogAction(puck, oberon)) == hash(DialogAction(oberon, puck))


def test_dialog_action_inequality_for_different_pairs():
    puck = Person("puck", None, [])
    oberon = Person("oberon", None, [])
    titania = Person("titania", None, [])
    assert DialogAction(puck, oberon) != DialogAction(puck, titania)


def test_dialog_action_pairs_two_people():
    puck = Person("puck", None, [])
    egeus = Person("egeus", None, [])
    action = DialogAction(puck, egeus)
    assert action.person1 is puck
    assert action.person2 is egeus


def _transition(action, priors=(), negations=(), to_id="cp_done", result="done", is_ending=False):
    return Transition(
        to=Checkpoint(to_id),
        priors=set(priors),
        negations=set(negations),
        action=action,
        dialog=None,
        result=result,
        is_ending=is_ending,
    )


def test_state_starts_with_no_checkpoints():
    state = State([])
    assert state.checkpoints == set()


def test_transition_with_no_priors_or_negations_is_valid_from_the_start():
    sandwich = Obj("sandwich", None, [])
    action = Use1Action(sandwich)
    t = _transition(action)
    state = State([t])

    assert state.is_transition_valid(t) is True


def test_transition_is_invalid_until_its_priors_are_reached():
    sandwich = Obj("sandwich", None, [])
    action = Use1Action(sandwich)
    prior = Checkpoint("cp_prior")
    t = _transition(action, priors=[prior])
    state = State([t])

    assert state.is_transition_valid(t) is False
    state.checkpoints.add(prior)
    assert state.is_transition_valid(t) is True


def test_transition_is_invalid_once_a_negation_is_reached():
    sandwich = Obj("sandwich", None, [])
    action = Use1Action(sandwich)
    blocker = Checkpoint("cp_blocker")
    t = _transition(action, negations=[blocker])
    state = State([t])

    assert state.is_transition_valid(t) is True
    state.checkpoints.add(blocker)
    assert state.is_transition_valid(t) is False


def test_get_transitions_for_action_filters_by_action_and_validity():
    sandwich = Obj("sandwich", None, [])
    knife = Obj("knife", None, [])
    prior = Checkpoint("cp_prior")

    matching_but_locked = _transition(Use1Action(sandwich), priors=[prior], to_id="cp_a")
    matching_and_valid = _transition(Use1Action(sandwich), to_id="cp_b")
    other_action = _transition(Use1Action(knife), to_id="cp_c")

    state = State([matching_but_locked, matching_and_valid, other_action])

    results = state.get_transitions_for_action(Use1Action(sandwich))
    assert results == [matching_and_valid]


def test_get_transitions_for_action_returns_empty_list_for_unknown_action():
    state = State([])
    unknown = Use1Action(Obj("nothing", None, []))
    assert state.get_transitions_for_action(unknown) == []


def test_transition_applies_checkpoint_and_returns_result():
    sandwich = Obj("sandwich", None, [])
    t = _transition(Use1Action(sandwich), result="You eat the sandwich.")
    state = State([t])

    result = state.transition(t)

    assert result == "You eat the sandwich."
    assert t.to in state.checkpoints


def test_transition_defaults_to_not_ending_the_game():
    sandwich = Obj("sandwich", None, [])
    t = _transition(Use1Action(sandwich))
    assert t.is_ending is False


def test_state_starts_with_game_not_over():
    state = State([])
    assert state.game_over is False


def test_firing_an_ending_transition_sets_game_over():
    sandwich = Obj("sandwich", None, [])
    t = _transition(Use1Action(sandwich), is_ending=True)
    state = State([t])

    state.transition(t)

    assert state.game_over is True


def test_firing_a_non_ending_transition_leaves_game_over_false():
    sandwich = Obj("sandwich", None, [])
    t = _transition(Use1Action(sandwich), is_ending=False)
    state = State([t])

    state.transition(t)

    assert state.game_over is False


def test_an_invalid_ending_transition_does_not_set_game_over():
    sandwich = Obj("sandwich", None, [])
    prior = Checkpoint("cp_prior")
    t = _transition(Use1Action(sandwich), priors=[prior], is_ending=True)
    state = State([t])

    result = state.transition(t)

    assert result is None
    assert state.game_over is False


def test_transition_returns_none_and_leaves_state_unchanged_when_invalid():
    sandwich = Obj("sandwich", None, [])
    prior = Checkpoint("cp_prior")
    t = _transition(Use1Action(sandwich), priors=[prior], result="You eat the sandwich.")
    state = State([t])

    result = state.transition(t)

    assert result is None
    assert state.checkpoints == set()


def test_transition_can_carry_a_dialog():
    puck = Person("puck", None, [])
    egeus = Person("egeus", None, [])
    dialog = Dialog(question="What troubles you?", answer="My daughter defies me!")
    t = Transition(
        to=Checkpoint("cp01"),
        priors=set(),
        negations=set(),
        action=DialogAction(puck, egeus),
        dialog=dialog,
        result="You learn of Egeus's complaint.",
    )
    state = State([t])

    [valid] = state.get_transitions_for_action(DialogAction(puck, egeus))
    assert valid.dialog.question == "What troubles you?"


def test_transition_does_not_refire_once_its_checkpoint_is_reached():
    sandwich = Obj("sandwich", None, [])
    t = _transition(Use1Action(sandwich), result="You eat the sandwich.")
    state = State([t])

    assert state.transition(t) == "You eat the sandwich."
    assert state.transition(t) is None
    assert state.is_transition_valid(t) is False


def _npc_dialog_state(hero, priors=()):
    a = Person("gossip_a", None, [])
    b = Person("gossip_b", None, [])
    t = Transition(
        to=Checkpoint("cp_gossip"),
        priors=set(priors),
        negations=set(),
        action=DialogAction(a, b),
        dialog=None,
        result="Word spreads through the garden.",
    )
    return State([t], player=hero), t, a, b


def test_run_auto_transitions_fires_dialogs_that_do_not_involve_the_player():
    hero = Person("hero", None, [])
    state, t, a, b = _npc_dialog_state(hero)

    fired = state.run_auto_transitions()

    assert fired == [t]
    assert t.to in state.checkpoints
    assert state.auto_log == [t]


def test_run_auto_transitions_ignores_dialogs_involving_the_player():
    hero = Person("hero", None, [])
    a = Person("sage", None, [])
    t = Transition(
        to=Checkpoint("cp_hero_dialog"),
        priors=set(),
        negations=set(),
        action=DialogAction(hero, a),
        dialog=None,
        result="You speak with the sage.",
    )
    state = State([t], player=hero)

    assert state.run_auto_transitions() == []
    assert state.checkpoints == set()
    assert state.auto_log == []


def test_run_auto_transitions_does_nothing_without_a_configured_player():
    a = Person("gossip_a", None, [])
    b = Person("gossip_b", None, [])
    t = Transition(
        to=Checkpoint("cp_gossip"),
        priors=set(),
        negations=set(),
        action=DialogAction(a, b),
        dialog=None,
        result="Word spreads through the garden.",
    )
    state = State([t])  # no player configured

    assert state.run_auto_transitions() == []
    assert state.checkpoints == set()


def test_run_auto_transitions_chains_through_newly_satisfied_priors():
    hero = Person("hero", None, [])
    a = Person("gossip_a", None, [])
    b = Person("gossip_b", None, [])
    c = Person("gossip_c", None, [])
    first = Transition(
        to=Checkpoint("cp_first"), priors=set(), negations=set(),
        action=DialogAction(a, b), dialog=None, result="First rumor spreads.",
    )
    second = Transition(
        to=Checkpoint("cp_second"), priors={first.to}, negations=set(),
        action=DialogAction(b, c), dialog=None, result="Second rumor spreads.",
    )
    state = State([first, second], player=hero)

    fired = state.run_auto_transitions()

    assert fired == [first, second]
    assert {first.to, second.to} <= state.checkpoints


def test_run_auto_transitions_is_idempotent_once_drained():
    hero = Person("hero", None, [])
    state, t, a, b = _npc_dialog_state(hero)

    state.run_auto_transitions()
    assert state.run_auto_transitions() == []
    assert state.auto_log == [t]
