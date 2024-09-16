"""
Shot Module
"""
import logging
import os
import re

import gazu.shot
from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksDynamicMap
from smks_kabaret.flow import indexed_relation
from smks_kabaret.flow import GenericRemoveFromMapAction
from smks_kabaret.values.choices import SmksMultiChoice
from smks_kabaret.values.user_value import UserValue
from smks_studio.flow.burrow.products.blender.baked import BlenderAlembicBaked, BlenderProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicGPUCache, MayaAlembicBaked
from smks_studio.flow.burrow.project.admin import ConnectToProdTrackerAction
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue
from smks_studio.flow.burrow.project.casting import Casting, CastingItem
from smks_studio.flow.burrow.project.shot.anim.camera import CameraTask, CameraMayaProduct, CameraBaked
from smks_studio.flow.burrow.project.shot.anim.layout import LayoutTask, ConfoLayoutTask
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.action.video import ConversionPreset
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.common.settings.montage import Montage
from smks_studio.flow.common.settings.timeline import ImportTimelineFileAction
from smks_studio.flow.common.settings.project_settings import Settings
from smks_studio.flow.common.task import OpenProdTracker, SetTaskStatusAction
from smks_studio.flow.common.task import SetCancelledAction, SetDoneAction, SetTodoAction, SetInProgressAction
from smks_studio.flow.common.task import TaskStatusValue
from smks_studio.flow.common.task import UpdateFromProdTracker, STATUS_DONE
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.common.task.tasks import CopyAssetsAction
from smks_studio.flow.common.task.tasks import Tasks, AddTask, TaskTypes
from smks_studio.flow.common.entity import EntityWithMontage
from smks_studio.flow.burrow.project.shot.groom import GroomShotTask

from .anim import AnimTask
from .comp import CompTask
from .fx import FXTask
from .lighting import BlenderLightingTask, MayaLightingTask, MayaConfoRenderTask, ConfoAnimTask
from .lighting import ConfoAnimTask
from .polish import PolishTask
from .shot_task import ShotProductTask, WhichToSend, BurninOptions


class ShotTasks(Tasks):
    _shots = flow.Parent()

    TASK_COLORS = {
        LayoutTask.TYPENAME: (133, 66, 66, 255),
        AnimTask.TYPENAME: (155, 134, 69, 255),
        GroomShotTask.TYPENAME: (69, 155, 69, 255),
        FXTask.TYPENAME: (69, 130, 155, 255),
        MayaConfoRenderTask.TYPENAME: (91, 69, 155, 255),
        MayaLightingTask.TYPENAME: (155, 69, 154, 255),
        CompTask.TYPENAME: (133, 66, 91, 255)
    }

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))

    def _filter_item(self, item_name, filters, extra_filters):
        if item_name.lower() in ('shot_status', 'shot_status', 'breakdown', 'spline', 'blocking'):
            return None
        item = super(ShotTasks, self)._filter_item(item_name, filters, extra_filters)
        if item:
            if not self._show_done and item.status.get() == STATUS_DONE:
                return None
        return item

    def get_shot(self):
        return self._shots


class ShotSourcesFolder(Browser):
    _shot = flow.Parent()

    def get_root_path(self):
        return os.path.join(self._shot.path(), self.name().title())


class ShotsFromRelatedSequence(SmksDynamicMap):
    _shots = flow.Parent(2)
    _shot = flow.Parent()

    def _fill_ui(self, ui):
        if self._shot.is_sequence():
            ui["hidden"] = True

    def mapped_names(self, page_num=0, page_size=None):
        """
        Display all the shot that are related except the shot himself
        """
        shot_names = []
        if not self._shot.is_sequence():
            shot_names = [shot.name() for shot in self._shots.mapped_items() if self._shot.oid() != shot.oid()]
        return shot_names

    def get_mapped(self, name):
        return self._shots.get_mapped(name)


class ShotCasting(Casting):
    _shot = flow.Parent()

    def enable_auto_casting_update(self):
        return self._shot.is_sequence()


class UpdateAllInputs(SmksAction):
    ICON = "update"
    _shot = flow.Parent()

    def run(self, button):
        for task in self._shot.tasks.mapped_items():
            task.inputs.update_from_casting()


class OpenShotProdTracker(OpenProdTracker):

    def run(self, button):
        id = self._task._prod_tracker_id.get()
        if not id:
            return
        prod_tracker = self.root().project().production_tracker_client()

        os.startfile(prod_tracker.get_shot_link(id))


class UpdateShotFromProdTracker(UpdateFromProdTracker):
    _shot = flow.Parent()

    def run(self, button):
        self._shot.update_shot_from_prod_tracker()


class SetShotTodoAction(SetTodoAction):
    """
    Override of SetTodoAction for Burrow
    Todo: Rework UX usage of status
    """

    def run(self, button):
        super(SetTaskStatusAction, self).run(button)
        id = self._task._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.set_task_status(id, self.PROD_TRACKER_STATUS)
            except Exception:
                logging.getLogger('kabaret.smks_studio.task').debug("Cannot update production tracker status for %s" %
                                                                    self._task.name())
        self._task.head.touch()


class SetShotInProgressAction(SetInProgressAction):
    """
    Override of SetInProgressAction for Burrow
    Todo: Rework UX usage of status
    """

    def run(self, button):
        super(SetTaskStatusAction, self).run(button)
        id = self._task._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.set_task_status(id, self.PROD_TRACKER_STATUS)
            except Exception:
                logging.getLogger('kabaret.smks_studio.task').debug("Cannot update production tracker status for %s" %
                                                                    self._task.name())
        self._task.head.touch()


class SetShotDoneAction(SetDoneAction):
    """
    Override of SetDoneAction for Burrow
    Todo: Rework UX usage of status
    """

    def run(self, button):

        super(SetTaskStatusAction, self).run(button)
        id = self._task._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.set_task_status(id, self.PROD_TRACKER_STATUS)
            except Exception:
                logging.getLogger('kabaret.smks_studio.task').debug("Cannot update production tracker status for %s" %
                                                                    self._task.name())
        self._task.head.touch()


class SetShotCancelledAction(SetCancelledAction):
    """
    Override of SetCancelledAction for Burrow
    Todo: Rework UX usage of status
    """

    def run(self, button):
        super(SetTaskStatusAction, self).run(button)
        id = self._task._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.set_task_status(id, self.PROD_TRACKER_STATUS)
            except Exception:
                logging.getLogger('kabaret.smks_studio.task').debug("Cannot update production tracker status for %s" %
                                                                    self._task.name())
        self._task.head.touch()


class ShotStatus(TaskStatusValue):
    with flow.group("Set Status"):
        to_do = flow.Child(SetShotTodoAction)
        in_progress = flow.Child(SetShotInProgressAction)
        done = flow.Child(SetShotDoneAction)
        cancelled = flow.Child(SetShotCancelledAction)

    def update_from_prod_tracker(self):
        try:
            task = self._task.tasks.get_mapped("Shot_status")
        except flow.MappedNameError:
            return

        task_id = task._prod_tracker_id.get()
        if task_id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                self.set(prod_tracker.get_tracked_task(task_id))
            except Exception:
                pass


class CloneShotConnectAction(flow.ConnectAction):
    """
    Allows a drag n drop of multiple shots into a Shot Map.
    A popup window will appear to enter the names of the new created shots.
    When confirm button is pressed, this will duplicate all castings, tasks, works and inputs in a new shot
    for all the given shots.
    If a shot name is clashing with one of the existing shots, an error message appears to the user explaining why.
    """
    _shots = flow.Parent()

    def __init__(self, parent, name):

        super(CloneShotConnectAction, self).__init__(parent, name)
        self.dialog = None
        self.shots_to_clone = []
        self.line_edits = []
        self.error_message = None

    def accept_label(self, objects, urls):
        dropable_objects = [obj for obj in objects
                            if isinstance(obj, Shot) and obj not in self._shots.mapped_items()]

        if not dropable_objects:
            return None

        label = dropable_objects[0].name()

        return "Duplicate shot '{}'".format(label)

    def run(self, objects, urls):
        from smks_studio.utils import color
        from qtpy import QtWidgets
        from qtpy import QtCore
        from kabaret.app import resources

        window = self.root().session().main_window_manager.main_window
        self.dialog = QtWidgets.QDialog(window)

        layout = QtWidgets.QVBoxLayout(self.dialog)
        message = QtWidgets.QLabel()
        message.setText("Choose names for the cloned shots")
        layout.addWidget(message)

        self.error_message = QtWidgets.QLabel()
        self.error_message.setStyleSheet("color: {}".format(color.ERROR_COLOR))
        layout.addWidget(self.error_message)

        objects.sort(key=lambda x: x.name())
        self.shots_to_clone = objects

        for obj in objects:
            hlayout = QtWidgets.QHBoxLayout()
            layout.addLayout(hlayout)

            label = QtWidgets.QLabel()
            label.setToolTip("Cloned shot")
            label.setText(obj.name())
            hlayout.addWidget(label)

            pixmap = resources.get_pixmap("icons.flow", "arrow")
            pixmap = pixmap.scaled(18, 18, QtCore.Qt.KeepAspectRatio)
            arrow = QtWidgets.QLabel()
            arrow.setPixmap(pixmap)

            hlayout.addWidget(arrow)

            line_edit = QtWidgets.QLineEdit()
            line_edit.textChanged.connect(self.check_names)
            line_edit.setText(obj.name())
            self.line_edits.append(line_edit)
            hlayout.addWidget(line_edit)

        hlayout = QtWidgets.QHBoxLayout()
        layout.addLayout(hlayout)

        cancel_button = QtWidgets.QPushButton()
        cancel_button.setText("Cancel")
        cancel_button.clicked.connect(self.cancel)

        clone_button = QtWidgets.QPushButton()
        clone_button.setText("Clone")
        clone_button.setStyleSheet("background-color: {}".format(color.VALID_COLOR))
        clone_button.clicked.connect(self.clone_shots)

        hlayout.addWidget(cancel_button)
        hlayout.addWidget(clone_button)

        self.check_names()

        self.dialog.show()
        self.dialog.setFixedSize(self.dialog.size())

    def check_names(self):
        """
        Checks if the names given don't clash with existing names in the destination shots' map
        """
        from smks_studio.utils import color
        for line_edit in self.line_edits:
            if line_edit.text() in self._shots.mapped_names():
                line_edit.setStyleSheet("QLineEdit{{"
                                        "border-color: {};"
                                        "}}"
                                        "QToolTip{{"
                                        "color: #dc3545;"
                                        "}}".format(color.ERROR_COLOR))
                line_edit.setToolTip("Name {} already exists".format(line_edit.text()))
            else:
                line_edit.setStyleSheet("QLineEdit{"
                                        ""
                                        "}")

                line_edit.setToolTip("Name of the new shot")

    def clone_shots(self):
        """
        Triggered when pressing the clone button
        Clones the shots
        If a name is clashing, displays an error message and skip cloning.
        """
        valid_names = True
        for line_edit in self.line_edits:
            if line_edit.text() in self._shots.mapped_names():
                print(line_edit.text())
                valid_names = False

        if not valid_names:
            print(valid_names)
            self.error_message.setText("ERROR: Some names already exist")

        else:
            self.error_message.clear()
            for shot, line_edit in zip(self.shots_to_clone, self.line_edits):
                shot_name = line_edit.text()
                self._shots.clone_shot(shot, shot_name)

            self.dialog.close()

    def cancel(self):
        """
        Triggered when pressing cancel
        Closes the clone window
        """
        self.dialog.close()


class CloneShotAction(SmksAction):
    """
    Clones a shot by duplicating it's casting, tasks, works and inputs
    """
    ICON = "dna"
    _shot = flow.Parent()
    _shots = flow.Parent(2)
    shot_name = flow.Param("")
    OK = "Duplicate"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This will duplicate shot '{}' and its content\n\n"
                         "Please choose a name for the new shot".format(self._shot.name()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return

        self._shots.clone_shot(self._shot, self.shot_name.get())

class ShotRemoveFromMapAction(GenericRemoveFromMapAction):
    remove_shot_in_prod_tracker = flow.Param(True, SendToProdTrackerValue).ui(
        hidden=False,
        tooltip="Ensure shot exists "
                "in production tracker.")

    def run(self, button):
        if self.remove_shot_in_prod_tracker.get():
            self._item.delete_shot_in_prod_tracker()
        super().run(button)


class Shot(EntityWithMontage):
    # Matching dict to synchro kitsu tasks name with kabaret tasks type

    TASKS_ORDER = {
        LayoutTask: 20,
        CameraTask: 1,
        AnimTask: 40,
        ConfoAnimTask: 50,
        GroomShotTask: 53,
        FXTask: 54,
        MayaConfoRenderTask: 55,
        BlenderLightingTask: 60,
        MayaLightingTask: 60,
        CompTask: 70,
        PolishTask: 85,
    }

    SHOT_TYPE = 'Shot'
    SHOT_SHORT_TYPE = ''
    FOLDER = ''
    TYPENAME = 'Shot'

    _shots = flow.Parent()
    _sequence = flow.Parent(2)
    _film = flow.Parent(4)

    sources = flow.Child(ShotSourcesFolder)
    montage = flow.Child(Montage)  # type: Montage
    casting = flow.Child(ShotCasting).ui(show_filter=True)
    tasks = flow.Child(ShotTasks).ui(inline_view=True, default_height=100, expanded=True)
    explore = flow.Child(ExploreEditAction)
    connect = flow.Child(ConnectToProdTrackerAction)
    remove_task = None
    remove = flow.Child(ShotRemoveFromMapAction)
    update_all_inputs = flow.Child(UpdateAllInputs)
    related_shots = flow.Child(ShotsFromRelatedSequence).ui(expanded=True)
    clone_shot = flow.Child(CloneShotAction)

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenShotProdTracker).ui(
            tooltip="Open the shot in the current production tracker")
        _sync_from_prod_tracker = flow.Child(UpdateShotFromProdTracker).ui(
            tooltip="Update tasks status, montage, and casting of the shot from production tracker"
        )

    def __init__(self, parent, name):
        super(Shot, self).__init__(parent, name)
        settings = self.root().project().settings
        lighting_task_type = settings.get_lighting_task_type()

        self.task_types = {
            # "Layout": LayoutTask, Didn't work for shot now
            # "Confo_Layout": ConfoLayoutTask, Also the same for this one
            "Camera": CameraTask,
            "Animation": AnimTask,
            "Confo Anim": ConfoAnimTask,
            "Groom": GroomShotTask,
            "Confo Render": MayaConfoRenderTask,
            "Lighting": lighting_task_type,
            "Compositing": CompTask,
            "Polish": PolishTask,
            "FX": FXTask
        }

        self.reset_tasks_types()

    def get_task_order(self, task):
        return self.TASKS_ORDER.get(task.__class__, 50) + (1 if 'confo' in task.name().lower() else 0)

    def scene_description_id_matching(self, for_asset_parent=None):
        """
        :return: a dict of (item_child_namespace -> item_real_namespace) for each casting item
        """
        if isinstance(for_asset_parent, CastingItem):
            for_asset_parent = for_asset_parent.casted.get()

        id_matching = dict()
        for item in self.casting.mapped_items():
            if for_asset_parent:
                parent = item.parent.get()
                if isinstance(parent, CastingItem):
                    parent = parent.casted.get()
                if not parent or parent.name() != for_asset_parent.name():
                    continue
            child_id = item.child_id.get()
            asset_name, id = self.casting.split_namespace(item.name())
            if child_id:
                id_matching[self.casting.make_namespace(asset_name, child_id)] = item.name()
        print("ID matching", id_matching)
        return id_matching

    def get_casting(self):
        return self.casting

    def get_sequence(self):
        return self._sequence

    def get_shots(self):
        return self._shots

    def get_film(self):
        return self._film

    def get_casting_info(self, base_casting=None):
        '''
        Return a dict of:
             casted_id -> [bank, asset_type, name, index, namespace, for_anim]

        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_casting_info(base_casting)

    def get_shots_info(self, base_casting=None):
        '''
        Returns a list of:
            {'name': str, 'first': int, 'last': int, 'casting': <casting_info>, 'anim_scene':str}
        where <casting_info> is the same format as returned by self.get_casting_info()

        Used by some clients with client.cmds.Projects.call()
        '''
        ret = []
        for shot in self.get_sequence_shots():
            ret.append(
                {
                    'name': shot.name(),
                    'first': shot.montage.first.get(),
                    'last': shot.montage.last.get(),
                    'casting': shot.get_casting_info(base_casting),
                    'cameras': shot.get_cameras(),
                    'anim_scene': shot.path(),
                }
            )
        return ret

    def set_shots_info(self, info):
        '''
        Update some Montage objectslib.
        the 'infos' argument must match the return value of self.get_shots_info()
        (the anim_scene key is not used and can be missing)
        '''
        logger = logging.getLogger('kabaret.smks_studio')
        errors = []
        assets = self.root().project().assets

        for shot_info in info:
            shot_name = shot_info.get('name')
            try:
                shot = self._shots.get_mapped(shot_name)
            except flow.MissingChildError:
                shot = self._shots.add(shot_name)
            if 'first' in shot_info:
                shot.montage.first.set(shot_info['first'])
            if 'last' in shot_info:
                shot.montage.last.set(shot_info['last'])

            current_casting_namespaces = shot.casting.mapped_names()
            casted_infos = shot_info.get('casting', [])
            for namespace, item in casted_infos.items():
                if namespace not in current_casting_namespaces:
                    bank_name, asset_type, asset_name, cast_id, namespace, for_anim_scene = item
                    asset = None
                    try:
                        asset = assets.get_mapped(asset_name)
                    except:
                        pass
                    if asset:
                        try:
                            shot.casting.add_asset(asset, cast_id)
                        except ValueError:
                            pass
                    else:
                        errors.append('Error Gettting %s asset %s/%s' % (asset_type, bank_name, asset_name))

            for ns in current_casting_namespaces:
                if ns not in casted_infos:
                    shot.casting.remove(ns)
            shot.casting.touch()

        if errors:
            logger.error("Following errors occurred:\n - " + '\n - '.join(errors))

    def casting_modified(self, items, type):
        from .shot_task import ShotProductTask
        for task in self.tasks.mapped_items():
            if isinstance(task, ShotProductTask):
                if task.enabled_casting_actor_types():
                    to_add = []
                    for item in items:
                        # if type == 'add':   # disable this, too costly
                        #     to_add.append(item)
                        if type == 'remove' and task.inputs.has_mapped_name(item):
                            task.inputs.remove(item)
                    task.inputs.add_input_from_casting_items(to_add)

    def update_task_from_prod_tracker(self):
        """
        Update tasks of the current shot
        """
        pass

    def update_casting_from_prod_tracker(self):
        """
        Todo: Get the casting from the sequences
        """
        from smks_studio.flow.common.prod_trackers import InvalidIDError
        from smks_studio.flow.common.task import STATUS_CANCELLED

        id = self._prod_tracker_id.get()

        if not id:
            return

        try:
            prod_tracker = self.root().project().production_tracker_client()
        except Exception:
            return

        try:
            casting = prod_tracker.get_shot_casting(id)
        except InvalidIDError:
            self._prod_tracker_id.set(0)
            return
        logger = logging.getLogger("kabaret.smks_studio.burrow")
        added = []

        if casting:
            current_casting = dict()  # dict of (asset_name -> [countdown, max]
            for item in self.casting.mapped_items():
                asset_name = item.asset.get().name()
                count = current_casting.get(asset_name, [0, 0])
                if not item.parent.get():
                    count[0] += 1
                count[1] = max(count[1], item.cast_id.get())
                current_casting[asset_name] = count

            for asset_name, asset_id in casting:
                try:
                    asset = self.root().project().assets.get_mapped(asset_name)
                except flow.MappedNameError:
                    logger.warning("Cannot find asset %s" % asset_name)
                    continue
                asset.status.update_from_prod_tracker()
                if asset.status.get() != STATUS_CANCELLED:
                    if not asset_name in current_casting:
                        current_casting[asset_name] = [0, 0]
                    if not current_casting[asset_name][0]:
                        current_casting[asset_name][1] += 1
                        cast_id = current_casting[asset_name][1]

                        self.casting.add_asset(asset, cast_id=cast_id, origin='Prod Tracker', notify=False)
                        added.append(dict(asset=asset, cast_id=cast_id))
                    else:
                        current_casting[asset_name][0] -= 1
                else:
                    if asset_name in current_casting:
                        self.casting.remove_asset(asset_name)
                        current_casting[asset_name] = [0, 0]

        for item in self.casting.mapped_items():
            item.import_sub_casting(only_missing=True)

        self.casting.notify_modification(added, 'add')
        for shot in self.get_sequence_shots():
            if not len(shot.casting):
                shot.casting.add_casting(self.casting)

    def update_montage_from_prod_tracker(self):
        """
        Todo: Make it work again with this base
        self._prod_tracker_id.get_shot()

        for i, prod_tracker_shot in enumerate(prod_tracker_shots):
            if self.update_montage.get():
                pass
                if shot.get('data'):
            data = shot.get('data', dict())
            frames = data.get('frames')
            if frames:
                frames = int(frames)
                shot['nb_frames'] = frames
                timecode = frames_to_timecode(frames, self._shots.get_settings().image.frame_rate.get(),
                                              milliseconds=False)
                timecode = "%smin %ss %sf" % (timecode[1], timecode[2], timecode[3])
                prod_tracker.update_shot_metadata(shot, duration=timecode)
            if self.update_montage.get():
                data = shot["data"]
            if data:
                frame_in, frame_out = data.get("frame_in"), data.get("frame_out")
                if frame_in is not None:
                    shot_object.montage.first.set(frame_in)
                if frame_out is not None:
                    shot_object.montage.last.set(frame_out)
        """
        pass

    def update_from_prod_tracker(self):
        from smks_studio.flow.common.prod_trackers import InvalidIDError

        id = self._prod_tracker_id.get()
        if not id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                # Todo: Adjust the nomenclature easily with the Prod
                film_name = self._film.name()
                sequence_name = film_name + "_" + self.name().split('_')[0]
                shot_name = self.name().split('_')[1]
                id = prod_tracker.find_shot_id(sequence_name=sequence_name, shot_name=shot_name)
            except InvalidIDError:
                return
            else:
                self._prod_tracker_id.set(id)

        super(Shot, self).update_from_prod_tracker()
        self.status.set(self.get_task("Shot_Status").status.get())
        self.reset_tasks_types()
        self.tasks.reset_task_order()

    def find_casting_camera(self):
        """
        find a camera within the shot casting
        :rtype: CastingItem|None
        """
        from smks_studio.flow.burrow.project.asset import CameraAsset

        for casting_item in self.casting.mapped_items():
            asset = casting_item.asset.get()
            if isinstance(asset, CameraAsset):
                return casting_item
        return None

    def get_cameras(self):
        """
        get a list of maya pattern which help to find the shot camera(s)
        """
        if not self._film.settings.global_settings.use_one_cam_per_sequence.get():
            cameras = ["*{}*:CM*".format(self.name()),
                       "*{}*:*:CM*".format(self.name()),
                       "*{}*:supa_cam*".format(self.name())
                       ]
        else:
            cameras = ["CM_{}:camShape".format(self._sequence.name()),  # for Maya
                       "CM_{}:cameraShape".format(self._sequence.name()),  # for Maya
                       "CM_{}:cam".format(self._sequence.name()),  # for Blender
                       "CM_{}:camera".format(self._sequence.name()),  # for Blender
                       "CM_{}_cameraShape".format(self._sequence.name())]  # for Houdini

        casting_camera = self.find_casting_camera()
        if casting_camera:
            cameras.append("::{}:*Shape".format(casting_camera.namespace.get()))
        camera_task = self.get_task_of_type(CameraTask)
        if camera_task:
            registered_cams = camera_task.scene_cameras.get()
            cameras += [
               "*%s*:%s" % (self.name(), camera.split(':')[-1]) for camera in registered_cams  # maya cam
            ] + [
               "%s" % (camera.split(':')[-1]) for camera in registered_cams  # blender cam
            ]
        return cameras

    def reset_tasks_types(self):
        """
        Use TASK_TYPES dict to redefine task types
        """
        for name in self.tasks.mapped_names():
            type = self.task_types.get(name, None)
            if type is not None:
                self.tasks.change_type(name, type)
        self.tasks.mapped_items()  # call reordering

    def available_task_types(self):
        return self.task_types

    def path_dirname(self):
        return os.path.join(super(Shot, self).path_dirname(), self.FOLDER)

    def is_sequence(self):
        return False

    def title(self):
        return self.name()

    def files_prefix(self):
        return "{}_{}".format(self._sequence.files_prefix(), self.name())

    def get_settings(self):
        return self._film.settings

    def get_settings_dict(self):
        settings = self.root().project().settings.as_dict()
        settings.update(self._film.settings.as_dict())
        return settings

    def get_image_settings(self):
        return self._film.settings.image

    def get_resolution(self):
        settings = self._shots.settings.image
        return settings.width.get(), settings.height.get()

    def get_sequence_shots(self, get_sorted=True):
        seq_shot_list = []

        seq_shot_name = self.name().replace('ACT', 'Act').replace('SEQ', 'Seq')

        for shot in self._shots.mapped_names():
            if shot.startswith(seq_shot_name) and shot != self.name():
                seq_shot_list.append(self._shots.get_mapped(shot))

        if get_sorted:
            return sorted(seq_shot_list, key=lambda shot: shot.montage.first.get())

        return seq_shot_list

    def get_sequence_shots_name(self):
        seq_shot_list = []

        seq_shot_name = self.name().replace('ACT', 'Act').replace('SEQ', 'Seq')

        for shot in self._shots.mapped_names():
            if shot.startswith(seq_shot_name) and shot != self.name():
                seq_shot_list.append(shot)

        return seq_shot_list

    def get_sounds(self):
        extra_folder = self.sources.path()
        sounds_list = []
        for root, dirs, files in os.walk(extra_folder):
            if 'anim' not in os.path.relpath(root, extra_folder).lower():
                continue
            if os.path.basename(root).startswith('.'):
                continue
            for f in files:
                if 'Humans_Rabbids' in f and '_16b' not in f:
                    return ['/'.join([root, f])]
                if f.endswith('.wav') and '_16b' not in f:
                    sounds_list.append('/'.join([root, f]))
        return sounds_list

    def get_all_sounds(self):
        extra_folder = self.sources.path()
        sounds_list = []
        for root, dirs, files in os.walk(extra_folder):
            if 'anim' not in os.path.relpath(root, extra_folder).lower():
                continue
            if os.path.basename(root).startswith('.'):
                continue
            for f in files:
                if f.endswith('.wav') and '_16b' not in f:
                    sounds_list.append('/'.join([root, f]))
        return sounds_list

    def get_camera_product(self):
        shot_camera_task = self.get_task_of_type(CameraTask, create=True)
        camera_product = None
        for out in shot_camera_task.outputs.mapped_items():
            input_path = out.get_direct_read_path()
            if not input_path.endswith('.ma'):
                continue
            camera_product = out
        return camera_product

    def load_shot_sounds_in_maya(self):
        import maya.cmds as cmds
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        shot_in, shot_out = self.montage.get_scene_range()

        for sound in cmds.ls(type="audio"):
            cmds.delete(sound)

        for sound in self.get_all_sounds():
            try:
                sound = sound.replace('\\', '/')
                sound_name = sound.split('/')[-1].split('.wav')[0]
                maya_utils.add_sound(make_smart_path(sound), sound_name, shot_in)
            except:
                continue

    def is_master_shot(self):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        prod_id = self._prod_tracker_id.get()

        if not prod_id:
            logging.getLogger('smks.kabaret.initialize').warning(
                "%s is not connected to Prod Tracker, we act like this shot isn't a master shot" % self.name())
            return False
        shot = prod_tracker.get_shot(prod_id)

        master_shot = False
        try:
            master_shot = shot["data"].get("zzz-master-shot") == 'Yes'
        except KeyError:
            pass
        return master_shot

    def get_keyshot_task_product(self, task):
        """
        Get the keyshot product of the shot.
        It will return nothing if the shot is a keyshot himself (except if it is override) or no information
        is found.
        :param task: 
        :return: Keyshot product of asked task
        """
        keyshot = self.get_keyshot()
        if not keyshot or keyshot is self:
            return None
        try:
            key_task = keyshot.get_task(task.name())
        except Exception:
            logger = logging.getLogger("kabaret.smks_studio.shot")
            logger.warning("Cannot get {} task of Keyshot {} {} {}".format(task.name(),
                                                                           keyshot._film.name(),
                                                                           keyshot._sequence.name(),
                                                                           keyshot.name()))
            return None
        return key_task.default_product()

    def get_keyshot(self):
        """
        Get the first keyshot in the current sequence of the shot
        or get the explicit keyshot that are given by the prodtracker.
        :return: Shot of the keyshot or itself if it has no keyshot
        :rtype: `Shot`
        """
        from smks_studio.flow.common.prod_trackers import InvalidIDError

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.kitsu")
        prod_id = self._prod_tracker_id.get()

        if not prod_id:
            prod_id = prod_tracker.find_shot_id(sequence_name=self._sequence.name(),
                                                shot_name=self.name(),
                                                episode_name=self._film.name())
            self._prod_tracker_id.set(prod_id)

        try:
            keyshot_name = prod_tracker.find_shot_keyshot(prod_id)
        except InvalidIDError:
            keyshot_name = None

        if keyshot_name is None:  # If no information has been found or the shot is a Keyshot
            return self

        if len(keyshot_name.split(":")) > 1:
            # Todo: Split the name to get shot_name, sequence_name, episode_name
            pass
        else:
            try:
                keyshot = self._shots.get_mapped(keyshot_name)
            except flow.MappedNameError:
                logger.warning("Cannot find Keyshot %s in the asset manager" % keyshot_name)
            else:
                return keyshot
            
    def delete_shot_in_prod_tracker(self):
        prod_tracker = self.root().project().production_tracker_client()
        shot = prod_tracker.get_shot(self.get_prod_tracker_id())
        prod_tracker.remove_shot(shot)

    def connect_to_prod_tracker(self, update_children=True):
        """
        Connects the shot to prod tracker
        :param bool update_children: If True, also updates the tasks of the shot
        """
        from smks_studio.utils.time import frames_to_timecode
        prod_tracker = self.root().project().production_tracker_client()

        film_name = self.get_film().name()
        sequence_name = self.get_sequence().name()

        # Add metadata
        frame_count = self.montage.nb_frames.get()
        start_frame = self.montage.first.get()
        last_frame = self.montage.last.get()
        frame_rate = self.get_settings().image.frame_rate.get()
        timecode = frames_to_timecode(frame_count, frame_rate, milliseconds=False)
        metadata = dict(
            seq_in=start_frame,
            seq_out=last_frame,
            frame_in=start_frame,
            frame_out=last_frame,
            shot_in=self.montage.get_scene_range()[0],
            shot_out=self.montage.get_scene_range()[1],
            duration="%02dmin %02ds %02df" % timecode[1:],
            fps=frame_rate
        )

        shot = prod_tracker.ensure_shot_exists(film_name, sequence_name, self.name(), **metadata)
        self.set_prod_tracker_id(shot["id"])

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug(f"Successfully connected shot '{self.name()}' to prod tracker")

        if update_children:
            # Also connect all tasks of asset
            for task in self.tasks.mapped_items():
                try:
                    task.connect_to_prod_tracker()
                except NotImplementedError as e:
                    self.logger.debug("Cannot connect {} to prod tracker: {}".format(task.name(), str(e)))

        casting_dict = {}  # group id with number of occurrences
        for item in self.casting.mapped_items():
            item_id = item.casted.get().get_prod_tracker_id()
            if item_id != 0:
                if item_id in casting_dict:
                    casting_dict[item_id] = casting_dict[item_id] + 1
                else:
                    casting_dict[item_id] = 1

        casting_kitsu = []  # format information for kitsu
        for key in casting_dict.keys():
            casting_kitsu.append({"asset_id": key, "nb_occurences": casting_dict[key]})

        try:
            prod_tracker.set_casting(shot, casting_kitsu)
        except Exception as e:
            self.logger.debug(e)

        self.touch()


class GoToSettings(flow.Action):
    _shots = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._shots.settings.oid())


class ConnectShotsToProdTracker(ProdTrackerAction):
    """
    Will connect all shots to prod tracker
    """

    _shots = flow.Parent()  # Mapped items of shots
    _sequence = flow.Parent(2)  # Sequence object
    _films = flow.Parent(5)  # Mapped items of films

    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"

    def run(self, button):

        if button is self.CANCEL:
            return

        for shot in self._shots.mapped_items():
            try:
                shot.connect_to_prod_tracker()
            except Exception:
                import traceback
                self.logger.debug(traceback.format_exc())
                self.logger.warning("Cannot update shot {} in kitsu".format(shot.name()))

        self._shots.touch()


class GlobalSettings(SmksObject):
    """
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Preroll: Frames count for the preroll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Bake Samples: inter frame value (e.g. 0,5 = bake one more frame between two frame (1 - 1,5 - 2 - 2,5...))
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    shots_start_frame = flow.Param(1001)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.Param(1)
    simulation_preroll = flow.Param(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())


class ShotsSettings(Settings):
    global_settings = flow.Child(GlobalSettings).ui(label="Global")

    def set_settings(self, settings):
        super(ShotsSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        # self.lighting_render.set_settings(settings.lighting_render)
        # self.compo_render.set_settings(settings.compo_render)

    def as_dict(self):
        result_dict = super(ShotsSettings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        # result_dict.update(self.lighting_render.as_dict())
        # result_dict.update(self.compo_render.as_dict())
        return result_dict


class ToggleSequenceAction(flow.Action):
    _tasks = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._tasks._show_sequences.set(not self._tasks._show_sequences.get())
        self._tasks.touch()

    def _fill_ui(self, ui):
        ui['label'] = "Show Sequences" if not self._tasks._show_sequences.get() else "Hide Sequences"
        ui['icon'] = "show" if not self._tasks._show_sequences.get() else "hide"


class UbiPrevizAlembicIngest(BlenderAlembicBaked):

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()

        job.set_progress(0, 100, "Open Scene")

        bpy.ops.wm.open_mainfile(filepath=source_path)

        for collection in bpy.data.collections:
            collection.hide_render = False
            collection.hide_select = False
            collection.hide_viewport = False

        job.set_progress(25, 100, "Export")
        meshes = utils.list_meshes("*", get_hierarchy=True)
        worker.message("Exporting %d meshes" % len(meshes))
        utils.remove_all_modifiers(meshes)

        utils.export_alembic(self.file.working_path(), meshes, scale=10)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export Alembic from %s" % os.path.basename(source_path), job.do_validate.get())


class UbiPrevizMayaBaked(MayaAlembicBaked):
    TYPENAME = 'Bake Retimed'

    def type_name(cls):
        return "Bake Retimed"

    def pre_make_product(self):
        for product in self._task.outputs.mapped_items():
            if isinstance(product, UbiPrevizAlembicIngest):
                self.main_source.set(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import bake
        self.file.add_to_versioning()

        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        product_path = self.file.path()
        shots_start_frame = self._task.get_settings().global_settings.shots_start_frame.get()

        job.set_progress(0, 100, "Open Scene")

        maya_utils.open_new_scene(product_path, self.get_maya_settings(), worker.message)
        new_nodes = maya_utils.import_file(source_path)

        job.set_progress(50, 100, "Configure")
        for node in cmds.ls(new_nodes, type="AlembicNode"):
            cmds.setAttr("%s.offset" % node, shots_start_frame - cmds.getAttr("%s.startFrame" % node))

        job.set_progress(75, 100, "Publish")
        # maya_utils.save_scene(product_path, messager=worker.message)
        bake.export_alembic_cache(product_path, messager=worker.message)
        if job.do_publish.get():
            self.file.do_publish("Export Alembic from %s" % os.path.basename(source_path), job.do_validate.get())


class UbiPrevizGPUIngest(MayaAlembicGPUCache):

    def type_name(cls):
        return "Ubi GPU Cache"

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya.bake import export_gpu_cache
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        source.file.pull_to_local()
        self.file.pull_empty()
        product_file = self.file.working_path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_new_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.file.working_path())
        first, last = self._asset.montage.get_scene_range()

        for node in maya_utils.ls(type="AlembicNode"):
            cmds.setAttr("%s.offset" % node, first - cmds.getAttr("%s.startFrame" % node))

        maya_utils.set_range(first, last, worker.message)

        worker.set_progress(1, 2, 'Baking Scene.')
        export_gpu_cache(product_file, messager=worker.message)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())


class BABTaskChoice(flow.values.ChoiceValue):
    CHOICES = ['Animation', 'Lighting', 'Compositing']


class SequencesChoices(SmksMultiChoice):
    _shots = flow.Parent(2)

    def unfiltered_choices(self):
        return [shot for shot in self._shots.mapped_names() if 'Sh' not in shot]


class WhichBABsToSend(WhichToSend):
    _make_bab = flow.Parent()

    BOTH = 'Both BAB'
    CHOICES = [WhichToSend.NONE, WhichToSend.BURNED,
               WhichToSend.RAW, BOTH]


class MakeBABsAction(SmksAction):
    _shots = flow.Parent()

    ICON = 'sequence'

    DEFAULT_MESSAGE = 'Make BABs for sequences:'
    OK = 'Davy want it !'

    task = flow.Param(BABTaskChoice.CHOICES[0], BABTaskChoice)
    sequences = flow.Param([], SequencesChoices).ui(default_height=120)

    burnin_options = flow.Param([], BurninOptions).watched()
    make_raw_n_burned_bab = flow.BoolParam(False).ui(tooltip="If checked, two bab are made,"
                                                             " one with burnin and one without").watched()
    size_font = flow.Param(15)
    logo_ratio = flow.Param(0.05)

    conversion_preset = flow.Param("", ConversionPreset)

    # add _ at the end because send_to_prod_tracker was a boolean
    send_to_prod_tracker_ = flow.Param(WhichBABsToSend.NONE, WhichBABsToSend)
    change_status = flow.BoolParam(False)

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        threading.Thread(target=self.process).start()

    def child_value_changed(self, child_value):
        if child_value in (self.burnin_options, self.make_raw_n_burned_bab):
            self.send_to_prod_tracker_.touch()
            return
        return super(MakeBABsAction, self).child_value_changed(child_value)

    def process(self):
        task_name = self.task.get()
        preset = self.conversion_preset.get_preset()
        burn_in = self.burnin_options.get()
        both_bab = self.make_raw_n_burned_bab.get()
        send_to_prod_tracker = self.send_to_prod_tracker_.get()
        change_status = self.change_status.get()
        font, logo = self.size_font.get(), self.logo_ratio.get()

        for sequence in self.sequences.get():
            sequence = self._shots.get_mapped(sequence)
            task = sequence.get_task(task_name)
            if both_bab:
                if not burn_in:
                    burn_in = ['Range', 'Frame', 'Date', 'Version']
                task.bab.build(burn_in_options=None, size_font=font, logo_ratio=logo, conversion_preset=preset)
            task.bab.build(burn_in_options=burn_in, size_font=font, logo_ratio=logo, conversion_preset=preset)

            if both_bab or not burn_in:
                vs_system = self.root().project().versioning_system()
                burned_version = [ver for ver in task.bab.burned.get_valid_versions() if ver != 'HEAD'][-1]
                raw_version = [ver for ver in task.bab.get_valid_versions() if ver != 'HEAD'][-1]
                vs_system.add_version_to_version(task.bab, "MATCHING_BURNED_%s" % burned_version, "HEAD")
                vs_system.add_version_to_version(task.bab.burned, "MATCHING_RAW_%s" % raw_version, "HEAD")

            if send_to_prod_tracker != WhichToSend.NONE:
                if send_to_prod_tracker == WhichBABsToSend.BOTH:
                    task.bab.send_to_prod_tracker(change_status=change_status,
                                                  burned=False)
                    if task_name == "Compositing":
                        sequence.update_from_prod_tracker()
                        other_task = sequence.get_task("Ubi Delivery")
                    else:
                        other_task = None
                    task.bab.send_to_prod_tracker(change_status=change_status,
                                                  burned=True, other_task=other_task)
                else:
                    task.bab.send_to_prod_tracker(change_status=change_status,
                                                  burned=send_to_prod_tracker == WhichToSend.BURNED)


class AddShot(AddTask):
    """
    Add a shot to the current sequence. You can add several shots by separated them with space caracter.
    """

    ICON = 'add'
    _shots = flow.Parent()

    CANCEL, OK, OK_N_KEEP_GOING = "Cancel", "Add shot", "Add shot and keep going"

    task_type = flow.Param("", TaskTypes).ui(hidden=True)  # Override to hide the param because it's useless here
    task_name = flow.Param("SH0010").ui(label="Shot Name")  # Override to change the label
    connect_to_prod_tracker = indexed_relation(flow.Param(True, SendToProdTrackerValue), 10).ui(
        tooltip="Creates the shot in production tracker if it does not already exist")

    def get_buttons(self):
        """ Override of AddTask function : set the message suitable for shot
        :return: list of button name
        """
        self.message.set(
            "<div style='text-align: center' > Please enter the shot name  <br/> Separate with spaces to add several shots </div> ")
        return [self.CANCEL, self.OK, self.OK_N_KEEP_GOING]

    def get_shots(self):
        """
        :return: Return the flow map object of shots
        """
        return self._shots

    def get_label(self):
        return "shot"

    def run(self, button):
        if button is self.CANCEL:
            return
        shots = self.get_shots()
        shot_names = self.task_name.get()  # Get the user input(s)
        if shot_names:
            shot_names = shot_names.replace(';', ' ').replace('\n', ' ').split(
                ' ')  # Can be adapt to another arrangement
        else:
            shot_names = [self.task_type.get()]  # Default shot name

        for shot_name in shot_names:
            if shots.has_mapped_name(shot_name):
                self.set_warning_message("%s already exists" % shot_name)
                return self.get_result(close=False)
            else:
                shot = shots.add(shot_name)
            shots.touch()

            # Connect to prod tracker
            if self.connect_to_prod_tracker.get() and self.root().project().admin.production_tracker.is_enabled():
                shot.connect_to_prod_tracker()
        if button is self.OK_N_KEEP_GOING:
            return self.get_result(close=False)


class AddMultiShots(AddShot):
    ICON = 'multi_add'

    _shots = flow.Parent()

    task_name = flow.Param("").ui(hidden=True)  # Override to hide it

    first = flow.Param(1).watched()
    last = flow.Param(1).watched()
    first_frame = flow.Param(1).watched()
    duration = flow.Param(100).watched()
    step = flow.Param(1).watched()
    prefix = flow.Param('SH').watched()
    padding = flow.Param(4).watched()

    shot_names = flow.Computed()

    def allow_context(self, context):
        return True

    def get_shots(self):
        """
        :return: Return the flow map object of shots
        """
        return self._shots

    def child_value_changed(self, child_value):
        if child_value in (self.prefix, self.padding, self.first, self.last, self.step):
            self.shot_names.touch()

    def _compute_shot_names(self):
        try:
            first = self.first.get()
            last = self.last.get()
            step = self.step.get()
            padding = self.padding.get()
        except:
            raise ValueError('Could not get first, last, step and/or padding, please use integers!')
        prefix = self.prefix.get()
        return [
            # !!! str() because cannot use unicode in **kwargs :/
            str('%s%s' % (prefix, str(i).zfill(padding)))
            for i in range(first, last + 1, step)
        ]

    def compute_child_value(self, child_value):
        if child_value is self.shot_names:
            self.update_shot_names()
        else:
            super(AddMultiShots, self).compute_child_value(child_value)

    def update_shot_names(self):
        MAX_LEN = 100
        names = ', '.join(self._compute_shot_names())
        try:
            names[MAX_LEN]
        except IndexError:
            pass
        else:
            names = names[:MAX_LEN] + '...'
        self.shot_names.set(names)

    def get_buttons(self):
        self.message.set("Create new shots:")
        self.update_shot_names()
        return ['Create']

    def run(self, button):
        existing = set(self._shots.mapped_names())
        project = self.root().project()
        first, last, duration = self.first_frame.get(), 0, self.duration.get()

        project.assets.get_default_cam(create=True)  # ensure a default cam exists
        warnings = []

        for name in self._compute_shot_names():
            new_shot = None
            try:
                new_shot = self._shots.add(name)
            except ValueError:
                new_shot = self._shots.get_mapped(name)
            except Exception as err:
                warnings.append('Error creating shot %r: %s' % (name, err))

            if new_shot:
                last = first + duration
                new_shot.montage.first.set(first)
                new_shot.montage.last.set(last)
                first = last + 1
                self.message.set('Shot %r created.' % name)

        if warnings:
            logging.getLogger("kabaret.smks_studio.shots").warning("Errors occurred during shot creation:\n-{}".format(
                '\n-'.join(warnings)
            ))

        self._shots.touch()
        return self.get_result()


class ReceiveStrangerShotAction(SmksAction):
    _shots = flow.Parent()
    shot_name = flow.Param()

    def needs_dialog(self):
        return True


class Shots(Tasks):
    ICON = 'sequence'
    TYPENAME = "Bank Production"
    FOLDER = 'SHOTS'

    BURNIN_OPTIONS = [
        "Range", "Frame",
        "Version", "Date",
        'User',
        "Camera", "Lens",
    ]
    _sequence = flow.Parent()
    settings = flow.Child(ShotsSettings)
    edit_settings = flow.Child(GoToSettings)
    connect_to_prod_tracker_action = flow.Child(ConnectShotsToProdTracker).ui(label="Connect Shots to Prod Tracker")
    import_timeline_action = flow.Child(ImportTimelineFileAction).ui(label="Import Timeline File...")

    _clone_shot = flow.Child(CloneShotConnectAction)
    add_task = flow.Child(AddShot).ui(label="Add Shot")  # Override of AddTask to use the proper adding action
    add_multi_shots = flow.Child(AddMultiShots)

    with flow.group("BAB"):
        make_babs = flow.Child(MakeBABsAction)

    with flow.group("filter"):
        toggle_show_sequence = flow.Child(ToggleSequenceAction)
        _show_sequences = flow.Param(None, UserValue).ui(hidden=True)

    @classmethod
    def mapped_type(cls):
        return Shot

    def available_task_types(self):
        return {
            Shot.TYPENAME: Shot,
        }

    def clone_shot(self, shot, name):
        """
        Clones the given shot by duplicating its casting, tasks, works and inputs in a new shot with the given name
        :param Shot shot: shot to clone
        :param str name: name of the new shot
        """
        from smks_studio.flow.common.task import Task

        shots = self
        duplicated_shot = shots.add(name)

        # Clone casting
        duplicated_shot.casting.add_casting(shot.casting)

        # Clone tasks and inputs
        for task in shot.tasks.mapped_items():
            if not isinstance(task, Task) or isinstance(task, Shot):
                continue
            duplicated_task = duplicated_shot.tasks.add(task.name(), type(task))
            print(task)
            for ipt in task.inputs.mapped_items():
                duplicated_task.inputs.add_input_from_input(ipt)

            for work in task.works.mapped_items():
                if os.path.exists(work.file.path()):
                    # remove existing works first
                    duplicated_task.works.clear()

                    # create task
                    duplicated_work_name = work.basename.get().replace(shot.name(), duplicated_shot.name())
                    duplicated_work = duplicated_task.works.add(
                        duplicated_work_name, type(work))

                    duplicated_work.file.inject(work.file.path())

        shots.touch()

    def get_settings(self):
        return self.settings

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            ui['expanded'] = True
            return

        shot_departments = (UserDepartments.MOD, UserDepartments.SHADING, UserDepartments.SETUP)
        ui['expanded'] = any(dpt in current_user['departments'] for dpt in shot_departments)

    def rows_extra_filters(self):
        return dict(show_sequences=self._show_sequences.get())

    def _filter_item(self, item_name, filters, extra_filters):
        # TODO: having a StringSet to filtering sequences
        if not extra_filters["show_sequences"] and 'Sh' not in item_name:  # TWEAK for filtering quickly
            item = super(Shots, self)._filter_item(item_name, filters, extra_filters)
            if item and item.is_sequence():
                return None
        else:
            item = super(Shots, self)._filter_item(item_name, filters, extra_filters)
        return item

    def columns(self):
        return ["Title", "Scene Range", "Montage", "Status", "Connected"]

    def _fill_row_cells(self, row, shot):
        from smks_studio.utils import color
        super(Shots, self)._fill_row_cells(row, shot)
        first_scene, last_scene = shot.montage.get_scene_range()
        first_montage, last_montage = shot.montage.get_range()
        row["Scene Range"] = "{} -> {}".format(first_scene, last_scene)
        row["Montage"] = "{} -> {}".format(first_montage, last_montage)
        if shot.is_connected():
            message = "<font color={}>Yes<font/>".format(color.VALID_COLOR)
        else:
            message = "<font color={}>No<font/>".format(color.SECONDARY_COLOR)

        row["Connected"] = message

    def get_shot_from_filename(self, shots, file_name):
        """
        :rtype: Shot
        """
        shot_names = file_name.rsplit(".", 1)[0].split('_')
        shot_name = '_'.join(shot_names[:3])
        if len(shot_names) > 3 and len(shot_names[3]) == 1 and shot_names[3].upper():
            shot_name += '_' + shot_names[3]
        if shot_name not in shots:
            try:
                shots[shot_name] = self.get_mapped(shot_name)
            except flow.MappedNameError:
                shots[shot_name] = None
        return shots[shot_name]

    def get_sequence_from_filename(self, sequences, file_name):
        seq_name = file_name.rsplit(".", 1)[0].split("_", 3)
        seq_name = ("_".join(seq_name[:2]))
        if seq_name not in sequences:
            try:
                sequence = self.get_mapped(seq_name.upper())
            except flow.MappedNameError:
                sequence = None
            try:
                shots = [shot for shot in self.mapped_names() if shot.startswith(seq_name) and shot != seq_name]
            except flow.MappedNameError:
                sequences[seq_name] = (sequence, [])
            else:
                sequences[seq_name] = (sequence, [self.get_mapped(shot) for shot in shots])
        return sequences[seq_name]


    def import_timeline_file(self, file, nomenclature_template, update_prod_tracker=False):
        import opentimelineio as otio
        from smks_studio.flow.common.settings.timeline import parse_clip_nomenclature
        timeline = otio.adapters.read_from_file(
            filepath=file,
            adapter_name="cmx_3600"
        )

        prod_tracker = None
        if update_prod_tracker:
            prod_tracker = self.root().project().production_tracker_client()

        sequence = self._sequence
        sequence_id = sequence.get_prod_tracker_id()

        shot_count = 0
        for track in timeline.video_tracks():
            for i, clip in enumerate(track):
                if isinstance(clip, otio.schema.Clip):
                    shot = self.get_sequence().ingest_clip(
                        timeline,
                        clip,
                        parse_clip_nomenclature(nomenclature_template, clip.name.split(".")[0]),
                        update_prod_tracker
                    )
                    if shot:
                        shot_count += 1

            if prod_tracker and sequence_id:
                prod_tracker.update_shot_metadata(sequence_id, **{"2-shot-count": shot_count})
            self.touch()

    def get_sequence(self):
        return self._sequence
