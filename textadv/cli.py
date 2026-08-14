from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from textadv.checkpoint import DialogAction, Use1Action, Use2Action
from textadv.loader import load_story
from textadv.obj import Direction, Person
from textadv.scene import Scene

_DIRECTION_NAMES = {
    Direction.NORTH: "north",
    Direction.EAST: "east",
    Direction.SOUTH: "south",
    Direction.WEST: "west",
}


def _pretty(text: str) -> str:
    return text.replace("_", " ")


def _bold(text: str) -> str:
    return f"\033[1m{text}\033[0m"


def _speaker_line(name: str, line: str) -> str:
    return f"{_bold(_pretty(name) + ':')} {line}"


@dataclass
class MenuOption:
    label: str
    perform: Callable[[], str | None]


def _print_auto_dialogs(scene: Scene, print_func: Callable[[str], None]) -> None:
    for t in scene.state.run_auto_transitions():
        lines = ["Meanwhile:"]
        if isinstance(t.action, DialogAction) and t.dialog is not None:
            lines.append(_speaker_line(t.action.person1.display_name(), t.dialog.question))
            lines.append(_speaker_line(t.action.person2.display_name(), t.dialog.answer))
        lines.append(t.result)
        print_func("\n".join(lines))


def build_menu(scene: Scene) -> list[MenuOption]:
    """Every currently possible action, ready to be shown as a numbered menu."""
    options: list[MenuOption] = []

    for direction, name in _DIRECTION_NAMES.items():
        destination = scene.move_possible(direction)
        if destination is not None:
            options.append(MenuOption(
                f"Go {name} to {_pretty(destination.display_name())}",
                lambda d=direction: _do_move(scene, d),
            ))

    nearby = scene.nearby_objects()
    carried = list(scene.player.inventory)
    reachable_set = set(nearby) | set(carried)
    people = [o for o in nearby if isinstance(o, Person)]
    nearby_things = [o for o in nearby if not isinstance(o, Person)]
    usable_things = nearby_things + carried

    for thing in nearby_things:
        options.append(MenuOption(
            f"Pick up {_pretty(thing.display_name(definite=True))}",
            lambda o=thing: scene.pick_up(o.name),
        ))

    for item in carried:
        options.append(MenuOption(
            f"Drop {_pretty(item.display_name(definite=True))}",
            lambda o=item: scene.drop(o.name),
        ))

    for thing in usable_things:
        if scene.state.get_transitions_for_action(Use1Action(thing)):
            options.append(MenuOption(
                f"Use {_pretty(thing.display_name(definite=True))}",
                lambda o=thing: scene.use(o.name),
            ))

    # The "on" target has to be right here (or in hand); the "what" item
    # may be sitting anywhere it's been left or is being carried, so this
    # checks every use2 action the story defines rather than only objects
    # physically nearby.
    for action in scene.state.action_to_transitions:
        if not isinstance(action, Use2Action) or action.on not in reachable_set:
            continue
        if scene.state.get_transitions_for_action(action):
            options.append(MenuOption(
                f"Use {_pretty(action.what.display_name(definite=True))} on {_pretty(action.on.display_name(definite=True))}",
                lambda w=action.what, o=action.on: scene.use2(w.name, o.name),
            ))

    for person in people:
        for dialog in scene.dialog(person.name):
            options.append(MenuOption(
                f'Ask {_pretty(person.display_name())}: "{dialog.question}"',
                lambda p=person, q=dialog.question, a=dialog.answer: _perform_ask(scene, p, q, a),
            ))

    for obj in nearby + carried:
        options.append(MenuOption(
            f"Inspect {_pretty(obj.display_name(definite=True))}",
            lambda o=obj: scene.inspect(o.name),
        ))

    options.append(MenuOption("Check your inventory", lambda: _describe_inventory(scene)))
    options.append(MenuOption("Look around again", lambda: scene.describe_tile()))

    return options


def _do_move(scene: Scene, direction: Direction) -> str | None:
    scene.move(direction)
    return scene.describe_tile()


def _perform_ask(scene: Scene, person: Person, question: str, answer: str) -> str | None:
    result = scene.talk(person.name, question)
    if result is None:
        return None
    lines = [
        _speaker_line(scene.player.display_name(), question),
        _speaker_line(person.display_name(), answer),
        result,
    ]
    return "\n".join(lines)


def _describe_inventory(scene: Scene) -> str:
    names = [_pretty(o.name) for o in scene.player.inventory]
    return "You are carrying: " + (", ".join(names) if names else "nothing")


def run(
    story_path: str | Path,
    input_func: Callable[[str], str] = input,
    print_func: Callable[[str], None] = print,
) -> None:
    scene = load_story(story_path)
    print_func(scene.describe_tile())
    _print_auto_dialogs(scene, print_func)

    while True:
        menu = build_menu(scene)
        print_func("")
        print_func("What will you do?")
        for i, option in enumerate(menu, start=1):
            print_func(f"  {i}. {option.label}")
        print_func("  q. Quit")

        try:
            choice = input_func("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print_func("")
            return

        if choice in ("q", "quit", "exit"):
            return

        if not choice.isdigit() or not (1 <= int(choice) <= len(menu)):
            print_func("Please pick a number from the menu (or 'q' to quit).")
            continue

        result = menu[int(choice) - 1].perform()
        if result:
            print_func(result)

        _print_auto_dialogs(scene, print_func)


def main() -> None:
    default_story = Path(__file__).resolve().parent.parent / "stories" / "midsummer_nights_dream.yaml"
    run(sys.argv[1] if len(sys.argv) > 1 else default_story)


if __name__ == "__main__":
    main()
