from __future__ import annotations

from dataclasses import dataclass

from textadv.obj import Obj, Person


@dataclass(frozen=True)
class Checkpoint:
    """
    a checkpoint is a state change in the game
    """
    id: str


@dataclass(frozen=True)
class Action:
    pass


@dataclass(frozen=True)
class DialogAction(Action):
    person1: Person
    person2: Person


@dataclass(frozen=True)
class Use1Action(Action):
    what: Obj

@dataclass(frozen=True)
class Use2Action(Action):
    what: Obj
    on: Obj

@dataclass
class Dialog:
    question: str
    answer: str

@dataclass
class Transition:
    to: Checkpoint  # the checkpoint this transition gets to
    priors: set[Checkpoint]  # the prior checkpoints that need to be reached for this transition to work
    negations: set[Checkpoint]  # if the checkpoint is reached, the transition goes away
    action: Action   # The action that allows this transition
    dialog: None | Dialog
    result: str


class State:
    def __init__(self, transitions: list[Transition]) -> None:
        self.checkpoints: set[Checkpoint] = set()
        self.transitions = transitions
        att: dict[Action, list[Transition]] = {}
        for t in transitions:
            att.setdefault(t.action, []).append(t)
        self.action_to_transitions = att

    def is_transition_valid(self, t: Transition) -> bool:
        return (len(t.priors - self.checkpoints) == 0
            and len(t.negations & self.checkpoints) == 0)

    def get_transitions_for_action(self, action: Action) -> list[Transition]:
        return [
            t for t in self.action_to_transitions.get(action, [])
            if self.is_transition_valid(t)
        ]

    def transition(self, t: Transition) -> None | str:
        if not self.is_transition_valid(t):
            return None

        self.checkpoints.add(t.to)
        return t.result
