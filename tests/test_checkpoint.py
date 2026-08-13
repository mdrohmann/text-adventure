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


def test_dialog_action_pairs_two_people():
    puck = Person("puck", None, [])
    egeus = Person("egeus", None, [])
    action = DialogAction(puck, egeus)
    assert action.person1 is puck
    assert action.person2 is egeus


def _transition(action, priors=(), negations=(), to_id="cp_done", result="done"):
    return Transition(
        to=Checkpoint(to_id),
        priors=set(priors),
        negations=set(negations),
        action=action,
        dialog=None,
        result=result,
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
