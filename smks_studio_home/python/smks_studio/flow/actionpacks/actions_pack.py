

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.maya import MayaScene

from .pack_actions import Actions
from .pack_assets import Assets
from .pack_lightset import LightSet
from .pack_vrak import PackVrak

from .reports import USE_INGRID
if USE_INGRID:
    from .reports.pack_report import PackReport, ShowInGridDialogAction

class CamScene(MayaScene):
    pass

class CamConfig(flow.Object):

    render_cam_name = flow.Param('Camera')
    anim_set = flow.Param('all_anim_set')

class CamAsset(flow.Object, FolderMixin):

    scene = flow.Child(CamScene)
    asset_config = flow.Child(CamConfig)


class ActionsPack(flow.Object, FolderMixin):

    project = flow.Parent(2)
    assets = flow.Child(Assets)
    actions = flow.Child(Actions)
    cam = flow.Child(CamAsset)
    lightset = flow.Child(LightSet)
    vrak = flow.Child(PackVrak)

    if USE_INGRID:
        pack_report = flow.Child(PackReport).ui(hidden=True)
        open_report = flow.Child(ShowInGridDialogAction)

    def _get_path_folder_object(self):
        return self.project

    def get_ingrid_config_oids(self):
        return [
            self.pack_report.oid(),
        ]

class AddPackAction(flow.Action):

    _packs = flow.Parent()

    pack_name = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Create Pack']

    def run(self, button):
        self._packs.add(str(self.pack_name.get()).strip())
        self._packs.touch()

class ActionsPacks(flow.Map):

    add_pack = flow.Child(AddPackAction)

    @classmethod
    def mapped_type(cls):
        return ActionsPack

