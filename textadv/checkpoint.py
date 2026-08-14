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


@dataclass(frozen=True, eq=False)
class DialogAction(Action):
    """A conversation between two people.

    Equality/hashing is order-independent - a conversation between Puck and
    Oberon is the same action regardless of which one a story author lists
    first, so it can be looked up either way.
    """
    person1: Person
    person2: Person

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DialogAction):
            return NotImplemented
        return {self.person1, self.person2} == {other.person1, other.person2}

    def __hash__(self) -> int:
        return hash(frozenset((self.person1, self.person2)))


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
    is_ending: bool = False  # firing this transition ends the story


class State:
    def __init__(self, transitions: list[Transition], player: Person | None = None) -> None:
        self.checkpoints: set[Checkpoint] = set()
        self.transitions = transitions
        self.player = player
        self.auto_log: list[Transition] = []
        self.game_over = False
        att: dict[Action, list[Transition]] = {}
        for t in transitions:
            att.setdefault(t.action, []).append(t)
        self.action_to_transitions = att

    def is_transition_valid(self, t: Transition) -> bool:
        return (t.to not in self.checkpoints
            and len(t.priors - self.checkpoints) == 0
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
        if t.is_ending:
            self.game_over = True
        return t.result

    def _is_npc_only_dialog(self, t: Transition) -> bool:
        """A dialog that neither involves the player nor was chosen by them.

        These are conversations happening "off-screen" between other
        characters - the story should move them along on its own instead
        of waiting for the hero to trigger them.
        """
        if self.player is None or not isinstance(t.action, DialogAction):
            return False
        return self.player not in (t.action.person1, t.action.person2)

    def run_auto_transitions(self) -> list[Transition]:
        """Fire every currently-valid NPC-to-NPC dialog, to a fixed point.

        Firing one transition can satisfy the priors of another, so this
        keeps scanning until nothing new becomes valid. Each fired
        transition is appended to `auto_log` and returned, in the order
        it fired, so callers can narrate what just happened.
        """
        fired: list[Transition] = []
        progressed = True
        while progressed:
            progressed = False
            for t in self.transitions:
                if not self._is_npc_only_dialog(t):
                    continue
                if not self.is_transition_valid(t):
                    continue
                self.transition(t)
                self.auto_log.append(t)
                fired.append(t)
                progressed = True
                break
        return fired
