from kabaret import flow

from smks_kabaret.flow import SmksMap, SmksAction
from smks_studio.flow.common.file.path import FolderMixin


class AddCrowdFXAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    crowd_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.crowd_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddCrowdFXAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.crowd_name.get())
        self._map.touch()


class CrowdAssetFXMap(SmksMap, FolderMixin):
    ICON = 'golaem'

    add_crowd = flow.Child(AddCrowdFXAction)

    @classmethod
    def mapped_type(cls):
        from smks_studio.flow.organ.project.bank.crowd_asset_fx import CrowdAssetFX

        return CrowdAssetFX

    def columns(self):
        return ["Name", "Type", "Summary"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.type()
        row["Summary"] = item.scene.summary()



