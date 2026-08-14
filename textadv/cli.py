from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from textadv.checkpoint import DialogAction, Use1Action, Use2Action
from textadv.loader import load_story
from textadv.obj import Direction, Obj, OpenableObj, Person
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
    perform: Callable[[], str | None] | None = None
    submenu: Callable[[], list[MenuOption]] | None = None

    def __post_init__(self) -> None:
        if (self.perform is None) == (self.submenu is None):
            raise ValueError("MenuOption requires exactly one of perform or submenu")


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

    if build_objects_menu(scene):
        options.append(MenuOption("Objects...", submenu=lambda: build_objects_menu(scene)))

    nearby = scene.nearby_objects()
    carried = list(scene.player.inventory)
    doors = scene.nearby_doors()
    reachable_set = set(nearby) | set(carried) | set(doors)
    people = [o for o in nearby if isinstance(o, Person)]
    nearby_things = [o for o in nearby if not isinstance(o, Person)]
    usable_things = nearby_things + carried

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
        if not scene.is_visible(action.what):
            continue
        if scene.state.get_transitions_for_action(action):
            options.append(MenuOption(
                f"Use {_pretty(action.what.display_name(definite=True))} on {_pretty(action.on.display_name(definite=True))}",
                lambda w=action.what, o=action.on: scene.use2(w.name, o.name),
            ))

    # Unlocking a locked OpenableObj is a generic engine mechanic, not
    # something a story needs to author a transition for - offer it
    # whenever both the door and its key are reachable.
    for candidate in reachable_set:
        if not (isinstance(candidate, OpenableObj) and candidate.is_locked and candidate.required_key in reachable_set):
            continue
        label = f"Use {_pretty(candidate.required_key.display_name(definite=True))} on {_pretty(candidate.display_name(definite=True))}"
        if not any(o.label == label for o in options):
            options.append(MenuOption(label, lambda k=candidate.required_key, o=candidate: scene.use2(k.name, o.name)))

    for person in people:
        for dialog in scene.dialog(person.name):
            options.append(MenuOption(
                f'Ask {_pretty(person.display_name())}: "{dialog.question}"',
                lambda p=person, q=dialog.question, a=dialog.answer: _perform_ask(scene, p, q, a),
            ))

    options.append(MenuOption("Check your inventory", perform=lambda: _describe_inventory(scene)))
    options.append(MenuOption("Look around again", perform=lambda: scene.describe_tile()))

    return options


def _pickup_targets(scene: Scene) -> list[Obj]:
    return [o for o in scene.nearby_objects() if not isinstance(o, Person)]


def _drop_targets(scene: Scene) -> list[Obj]:
    return list(scene.player.inventory)


def _inspect_targets(scene: Scene) -> list[Obj]:
    return scene.nearby_objects() + scene.nearby_doors() + list(scene.player.inventory)


def _open_targets(scene: Scene) -> list[Obj]:
    return [
        o for o in _inspect_targets(scene)
        if isinstance(o, OpenableObj) and not o.is_locked and not o.is_open
    ]


def build_pickup_menu(scene: Scene) -> list[MenuOption]:
    return [
        MenuOption(_pretty(o.display_name(definite=True)), perform=lambda o=o: scene.pick_up(o.name))
        for o in _pickup_targets(scene)
    ]


def build_drop_menu(scene: Scene) -> list[MenuOption]:
    return [
        MenuOption(_pretty(o.display_name(definite=True)), perform=lambda o=o: scene.drop(o.name))
        for o in _drop_targets(scene)
    ]


def build_inspect_menu(scene: Scene) -> list[MenuOption]:
    return [
        MenuOption(_pretty(o.display_name(definite=True)), perform=lambda o=o: scene.inspect(o.name))
        for o in _inspect_targets(scene)
    ]


def build_open_menu(scene: Scene) -> list[MenuOption]:
    return [
        MenuOption(_pretty(o.display_name(definite=True)), perform=lambda o=o: scene.open(o.name))
        for o in _open_targets(scene)
    ]


def build_objects_menu(scene: Scene) -> list[MenuOption]:
    """Verb selection: Pick up / Inspect / Drop / Open, each opening its own object list."""
    options: list[MenuOption] = []
    if _pickup_targets(scene):
        options.append(MenuOption("Pick up...", submenu=lambda: build_pickup_menu(scene)))
    if _inspect_targets(scene):
        options.append(MenuOption("Inspect...", submenu=lambda: build_inspect_menu(scene)))
    if _drop_targets(scene):
        options.append(MenuOption("Drop...", submenu=lambda: build_drop_menu(scene)))
    if _open_targets(scene):
        options.append(MenuOption("Open...", submenu=lambda: build_open_menu(scene)))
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


def _run_menu(
    scene: Scene,
    get_options: Callable[[], list[MenuOption]],
    input_func: Callable[[str], str],
    print_func: Callable[[str], None],
    allow_back: bool,
) -> bool:
    """Show a menu, act on choices, recurse into submenus.

    Returns False if the player quit (propagated out through every nesting
    level), or True if they just backed out one level.
    """
    while True:
        menu = get_options()
        if not menu and allow_back:
            print_func("Nothing more here.")
            return True
        print_func("")
        print_func("What will you do?")
        for i, option in enumerate(menu, start=1):
            print_func(f"  {i}. {option.label}")
        if allow_back:
            print_func("  b. Back")
        print_func("  q. Quit")

        try:
            choice = input_func("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print_func("")
            return False

        if choice in ("q", "quit", "exit"):
            return False
        if allow_back and choice in ("b", "back"):
            return True

        if not choice.isdigit() or not (1 <= int(choice) <= len(menu)):
            print_func("Please pick a number from the menu (or 'q' to quit).")
            continue

        option = menu[int(choice) - 1]
        if option.submenu is not None:
            if not _run_menu(scene, option.submenu, input_func, print_func, allow_back=True):
                return False
            continue

        result = option.perform() if option.perform else None
        if result:
            print_func(result)

        _print_auto_dialogs(scene, print_func)

        if scene.state.game_over:
            print_func("")
            print_func("THE END!")
            return False


def run(
    story_path: str | Path,
    input_func: Callable[[str], str] = input,
    print_func: Callable[[str], None] = print,
) -> None:
    scene = load_story(story_path)
    print_func(scene.describe_tile())
    _print_auto_dialogs(scene, print_func)

    if scene.state.game_over:
        print_func("")
        print_func("THE END!")
        return

    _run_menu(scene, lambda: build_menu(scene), input_func, print_func, allow_back=False)


def main() -> None:
    default_story = Path(__file__).resolve().parent.parent / "stories" / "midsummer_nights_dream.yaml"
    run(sys.argv[1] if len(sys.argv) > 1 else default_story)


if __name__ == "__main__":
    main()
