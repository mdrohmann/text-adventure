class Player:

    def __init__(self) -> None:
        self.using = None
        self.inventory: set[Obj] = set()
