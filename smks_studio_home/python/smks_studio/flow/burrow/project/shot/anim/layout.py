# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging
import os

from kabaret import flow

# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksAction
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.attributes_json import (
    AttributesJsonProduct
)
from smks_studio.flow.burrow.products.maya.baked import (
    MayaAnimBaked
)
from smks_studio.flow.burrow.products.maya.blast import MayaLayoutBlastProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.burrow.project.asset import CameraAsset
from smks_studio.flow.burrow.project.shot.anim import BaseAnimTask, AnimTask, BaseMayaAnimWork
from smks_studio.flow.burrow.project.shot.anim.split import SplitMirror, SplitGroup
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.asset import CameraAsset
from smks_studio.flow.common.action.maya_client_actions import ShowPlayBlastManager
from smks_studio.flow.burrow.project.shot.anim import BaseMayaContextTools
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct


class ShowKabaretEditShotAction(SmksAction):
    ICON = 'edit_shot'

    _task = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._task)
        editor.show()


class ShowLayoutPlayBlastManager(ShowPlayBlastManager):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def get_publish_blast_action(self):
        return self._task.get_product_of_type(MayaLayoutBlastProduct, create=True)._publish_blast

    def get_scene(self):
        return self._work.file

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        return self._asset.get_cameras()


class ShotsChoiceValue(SmksMultiChoice):
    _action = flow.Parent()

    def unfiltered_choices(self):
        return [shot.name() for shot in self._action._task.get_sequence_shots()]

    def get_shots(self):
        names = self.get()
        return [shot for shot in self._action._task.get_sequence_shots() if shot.name() in names]


class CommitToSplitAction(SmksAction):
    _task = flow.Parent(4)

    ICON = "stamp"

    DEFAULT_MESSAGE = "This action brand the selected objects to make them available for split\n" \
                      "You can select in which shots they should be present"
    OK = "Commit"
    OK_ALL = "Commit to All Shots"

    shots = flow.Param([], ShotsChoiceValue)

    def get_buttons(self):
        return super().get_buttons() + [self.OK_ALL]

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        if button == self.CANCEL:
            return
        sequence = self._task.get_shot()

        if button == self.OK_ALL:
            shots = [sequence]
        else:
            shots = self.shots.get_shots()
            if not shots:
                self.set_error_message("Please select at least one shot or click in '{}'".format(
                    self.OK_ALL
                ))
                return self.get_result(close=False)

        sets = []

        for shot in self._task.get_sequence_shots() + [sequence]:
            utils.remove_selection_from_set(shot.name())
        for shot in shots:
            utils.add_selection_to_set(shot.name())
            sets.append(shot.name())

        sets_names = ', '.join('"{}"'.format(s) for s in sets[:-1])
        if len(sets_names) > 1:
            sets_names += " and \"{}\"".format(sets[-1])
        else:
            sets_names = '"{}"'.format(sets[0])

        self.set_success_message("Selection has been added into sets {}".format(sets_names))

        return self.get_result(close=False)


class MayaLayoutContext(BaseMayaContextTools):

    playblast_manager = flow.Child(ShowLayoutPlayBlastManager).ui(label="Supa Blast Manager")
    pull_range = flow.Child(flow.Action).ui(hidden=True)
    push_range = flow.Child(flow.Action).ui(hidden=True)
    commit_to_split = flow.Child(CommitToSplitAction)


class MayaLayoutWork(BaseMayaAnimWork):
    """
    Maya Layout Work that override post_configure_scene to have one camera or
    multiple camera using the global param use_one_cam_per_sequence.
    """

    _sequence = flow.Parent(4)
    _maya_context = flow.Child(MayaLayoutContext)

    @staticmethod
    def get_camera_parent():
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        camera_short_name = CameraAsset.ASSET_SHORT_TYPE
        camera_group_name = "ASSETS|{}".format(camera_short_name)
        camera_parent = maya_utils.ls(camera_group_name) or maya_utils.make_transforms(camera_group_name)
        if isinstance(camera_parent, list):
            camera_parent = camera_parent[0]
        return camera_parent

    def create_n_import_cameras(self, camera_parent, sequence_in, worker):
        """
        Run a job that initialize/reset all shots cameras, get the project default camera and make a scene with this for
        each shot. It will create a CameraTask and a CameraMayaProduct in each shot.
        Then add all cameras as reference in the scene.
        :param camera_parent: Camera parent group
        :param sequence_in: First frame of the sequence
        :param worker: Worker
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from maya import cmds

        # Create cameras in every shots
        cameras_job = self._sequence.make_maya_cameras.create_job(force=True)
        cameras_job.submit()
        cameras_job.wait()
        shot_list = self._sequence.get_sequence_shots()

        for shot in shot_list:
            # self.load_shot_sounds(shot, sequence_in) They make it manually maybe reimplement it later
            nodes = self.load_shot_camera(shot, camera_parent, worker.message)

            shot_in = sequence_in + int(shot.montage.first.get()) - 1
            shot_out = sequence_in + int(shot.montage.last.get()) - 1
            cameras = cmds.ls(nodes, type='camera')
            if cameras:
                utils.organize_sequencer(cameras[0], shot_in, shot_out)
            else:
                logging.getLogger("kabaret.smks_studio").warning("Cannot find cameras for {}".format(shot.name()))

        for shot in cmds.sequenceManager(listShots=True) or []:
            cmds.shot(shot, edit=True, lock=True)

    def create_n_import_camera(self, camera_parent, messager):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from maya import cmds

        sequence = self._sequence
        camera = sequence.get_sequence_camera().get_maya_cam_actor()
        camera_path = camera.get_direct_read_path()
        messager("Camera path: %s" % camera_path)

        camera_short_name = CameraAsset.ASSET_SHORT_TYPE
        namespace = ':{}_{}'.format(camera_short_name, sequence.name())

        camera_smart_path = make_smart_path(camera_path)
        ref_node = None
        try:
            ref_node = cmds.referenceQuery(camera_smart_path, referenceNode=True)
        except RuntimeError:  # No corresponding reference
            pass
        if ref_node:
            utils.reload_reference(camera_smart_path, namespace=namespace, messager=messager)
        else:
            utils.add_reference(camera_smart_path, namespace=namespace, parent=camera_parent, messager=messager)

        # Add into dependencies list
        self.file.dependencies.list.add_item_from(camera_smart_path, camera.file)
        # Todo: Build sequencer with the lonely camera

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        messager = worker.message

        first, last = self._sequence.montage.get_scene_range()
        sequence_in = first

        utils.set_range(first, last, messager)

        camera_parent = self.get_camera_parent()

        if is_update:
            utils.clean_sequencer()
            utils.clear_sound_files()

        if not self.get_task().get_settings().global_settings.use_one_cam_per_sequence.get():
            self.create_n_import_cameras(camera_parent, sequence_in, worker)
        else:
            self.create_n_import_camera(camera_parent, messager)


class LayoutTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        layout = prod_tracker.layout_task_name.get()

        return [layout]


class LayoutTask(BaseAnimTask):
    TYPENAME = 'Layout'
    TASK_SHORT_TYPE = "LYT"

    task_tracker = indexed_relation(flow.Child(LayoutTaskTracker), 1)
    edit_shot = flow.Child(ShowKabaretEditShotAction)
    split = flow.Child(SplitMirror)

    with flow.group("Pipe Stuff"):
        split_group = flow.Child(SplitGroup)

    def available_product_types(self):
        return [MayaLayoutProduct, MayaAnimBaked, MayaLayoutBlastProduct,
                MayaSceneDescription, MayaAnimBlastProduct]

    def available_work_types(self):
        return [MayaLayoutWork]

    def get_default_work_type(self, for_basename=''):
        return MayaLayoutWork

    def get_default_product_type(self):
        return MayaLayoutProduct

    def get_sequence_shots(self, sorted=True):
        return self._shot.get_sequence_shots(sorted)

    def default_images_product(self):
        product = self.get_product_of_type(MayaLayoutBlastProduct, create=True, strict=True)

        return product

    def on_validate(self, product):
        super(LayoutTask, self).on_validate(product)
        if isinstance(product, MayaWork):
            new_product = self.get_product_of_type(MayaLayoutProduct, create=True)
            if not new_product.main_source.get() or not os.path.isfile(new_product.file_path()):
                new_product.main_source.set(product)
                new_product.generate(force=True, do_publish=True, do_validate=True)
        if not self._shot.is_sequence() and isinstance(product, MayaLayoutProduct):
            anim_task = self.get_shot().get_task_of_type(AnimTask, create=True)

            anim_task.inputs.clear()
            anim_task.copy_actor_inputs_from_task(self)

            input = anim_task.inputs.add_input_from_product(product)
            work = anim_task.get_default_work(create=True)
            work.main_source.set(input)
            if not os.path.isfile(work.file_path()) \
                    or anim_task.status.get() in ("TODO", "WTS"):
                work.initialize(force=True, do_publish=True, do_validate=False)


class ConfoLayoutTask(LayoutTask):
    """
    This task is created in a shot when splitting layout from a sequence,
    if destination of the split is set to Confo Layout
    Nothing changes from the LayoutTask for now, but we create a different class to make the process clearer.
    """
    TASK_SHORT_TYPE = "CFL"


class MayaLayoutProduct(MayaProduct):
    TYPENAME = "LayoutProduct"

    def _process_scene(self, job, worker):
        super(MayaLayoutProduct, self)._process_scene(job, worker)
        self.fix_actors_paths(job, worker)
