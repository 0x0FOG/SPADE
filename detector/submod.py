import os

class SubMod():

    def __init__(self, root, pkg=None, mp=None) -> None:
        self.root = root

class WholeMod(SubMod):

    def __init__(self, root, pkg=None, mp=None) -> None:
        super().__init__(root, pkg, mp)
