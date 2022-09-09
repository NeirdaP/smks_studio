import os

from kabaret import flow

from smks_studio.flow.common.action.in_dcc_actions import SupaSaveClientAction
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct
from smks_studio.flow.common.action.maya_client_actions import PlayBlastPlaySeqAction, PlayBlastPlayMovAction


class ShowPlayBlastManager(flow.Action):
    """
    Shows the playblast_gui by instancing HoudiniBlastManager
    """

    ICON = "supa_prod"
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    montage_range = flow.Computed()
    _play_sequence = flow.Child(PlayBlastPlaySeqAction)
    _play_mov = flow.Child(PlayBlastPlayMovAction)

    def compute_child_value(self, child_value):
        if child_value == self.montage_range:
            self.montage_range.set(self._work.get_montage().get_scene_range())
        else:
            super(ShowPlayBlastManager, self).compute_child_value(child_value)

    def get_publish_blast_action(self):
        blast_name = self._work.basename.get()
        blast = self._task.outputs.direct_add_product(blast_name, HoudiniFxBlastProduct)
        blast.main_source.set(self._work)
        return blast._publish_blast

    def needs_dialog(self):
        return False

    def get_scene(self):
        return self._work.file

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        return self._asset.get_cameras()

    def run(self, button):
        from smks_studio.utils.file import get_app_data_folder
        from smks_studio.flow.common.dcc_scripts.playblast import playblast_gui
        from smks_studio.flow.common.dcc_scripts.houdini.playblast.playblast_manager import HoudiniBlastManager
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        self.message.set(
            "<font color='yellow'>This function is not yet implemented.\nContact support if needed.</font>")
        scene_path = self.get_scene().path()
        dir, base = os.path.split(scene_path)

        user_disk = os.path.splitdrive(get_app_data_folder())[0] + os.sep
        blast_path = dir.replace(os.path.dirname(self.root().project().path()), "LOCAL_STORE_P")
        local_path = os.path.join(user_disk, blast_path, str(base.split('.', 1)[0]))
        default_camera = ""
        cameras = self.get_cameras()
        if cameras:
            for camera in cameras:
                houdini_cam = utils.get_node(camera)
                if houdini_cam:
                    default_camera = houdini_cam.name()
                    break

        main_window = utils.get_main_window()
        manager_type = HoudiniBlastManager
        playblast_gui.show_panel(main_window,
                                 manager_type,
                                 self.root().session(),
                                 self._work.oid(),
                                 self.montage_range,
                                 self._play_sequence,
                                 self._play_mov,
                                 self.get_publish_blast_action(),
                                 default_camera,
                                 local_path,
                                 scene_path
                                 )


class HoudiniContext(flow.Object):
    ICON = "houdini"

    supa_save = flow.Child(SupaSaveClientAction)
    playblast_manager = flow.Child(ShowPlayBlastManager).ui(label="Supa Blast Manager")

