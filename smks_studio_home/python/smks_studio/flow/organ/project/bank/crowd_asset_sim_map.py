"""
Crowd Asset Fx Map Module
Was needed to separate it from crowd_asset_sim.py to avoid circular imports
"""

from kabaret import flow

from smks_kabaret.flow import SmksMap
from smks_kabaret.flow.action import SmksAction
from smks_studio.flow.common.file.path import FolderMixin


class AddCrowdSimAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    crowd_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.crowd_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddCrowdSimAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.crowd_name.get())
        self._map.touch()


class CrowdAssetSimMap(SmksMap, FolderMixin):
    """
    Map that contains Crowd Simulations of the asset
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    ICON = "crowd"
    asset = flow.Parent(2)

    add_simulation = flow.Child(AddCrowdSimAction)

    @classmethod
    def mapped_type(cls):
        from smks_studio.flow.organ.project.bank.crowd_asset_sim import CrowdAssetSim

        return CrowdAssetSim

    def columns(self):
        return ["Name", "Type", "Summary"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.type()
        row["Summary"] = item.scene.summary()

    def _fill_ui(self, ui):
        from smks_studio.flow.organ.project.bank.asset import Set
        ui["hidden"] = type(self.asset) is not Set



