"""
Shot Module
"""
import logging
import os

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksDynamicMap
from smks_kabaret.flow import indexed_relation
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
from smks_studio.flow.common.settings.project_settings import Settings
from smks_studio.flow.common.task import OpenProdTracker, SetTaskStatusAction
from smks_studio.flow.common.task import SetCancelledAction, SetDoneAction, SetTodoAction, SetInProgressAction
from smks_studio.flow.common.task import TaskStatusValue
from smks_studio.flow.common.task import UpdateFromProdTracker, STATUS_DONE
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.common.task.tasks import CopyAssetsAction
from smks_studio.flow.common.task.tasks import Tasks, TasksGroupTask, AddTask, TaskTypes
from smks_studio.flow.burrow.project.shot.groom import GroomShotTask

from .anim import AnimTask
from .comp import CompTask
from .fx import FXTask
from .lighting import BlenderLightingTask, MayaLightingTask, MayaPreLightingTask, ConfoAnimTask
from .lighting import ConfoAnimTask
from .polish import PolishTask
from .shot_task import ShotProductTask, WhichToSend, BurninOptions
from ..entity import EntityWithMontage


class ShotTasks(Tasks):
    _shots = flow.Parent()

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


class ExtraResources(Browser):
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


class Shot(EntityWithMontage):
    # Matching dict to synchro kitsu tasks name with kabaret tasks type

    TASKS_ORDER = {
        LayoutTask: 20,
        CameraTask: 1,
        AnimTask: 40,
        ConfoAnimTask: 50,
        GroomShotTask: 53,
        MayaPreLightingTask: 55,
        BlenderLightingTask: 60,
        MayaLightingTask: 60,
        CompTask: 70,
        PolishTask: 85,
        FXTask: 65
    }

    SHOT_TYPE = 'Shot'
    SHOT_SHORT_TYPE = ''
    FOLDER = ''
    TYPENAME = 'Shot'

    _shots = flow.Parent()
    _sequence = flow.Parent(2)
    _film = flow.Parent(4)

    montage = flow.Child(Montage)  # type: Montage
    casting = flow.Child(ShotCasting).ui(show_filter=True)
    tasks = flow.Child(ShotTasks).ui(inline_view=True, default_height=130, expanded=True)
    explore = flow.Child(ExploreEditAction)
    connect = flow.Child(ConnectToProdTrackerAction)
    update_all_inputs = flow.Child(UpdateAllInputs)
    related_shots = flow.Child(ShotsFromRelatedSequence).ui(expanded=True)
    extra_resources = flow.Child(ExtraResources)
    clone_shot = flow.Child(CloneShotAction)

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenShotProdTracker).ui(
            tooltip="Open the shot in the current production tracker")
        _sync_from_prod_tracker = flow.Child(UpdateShotFromProdTracker).ui(
            tooltip="Update tasks status, montage, and casting of the shot from production tracker")

    def __init__(self, parent, name):
        super(Shot, self).__init__(parent, name)
        settings = self.root().project().settings
        lighting_task_type = settings.get_lighting_task_type()

        self.task_types = {
            # "Layout": LayoutTask, Didn't work for shot now
            # "Confo_Layout": ConfoLayoutTask, Also the same for this one
            "Camera": CameraTask,
            "Animation": AnimTask,
            "Confo_Anim": ConfoAnimTask,
            "Groom": GroomShotTask,
            "PreLighting": MayaPreLightingTask,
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
        logger = logging.getLogger('kabaret.organ')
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
            cameras.append("{}:*Shape".format(casting_camera.namespace.get()))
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

    def get_montage(self):
        return self.montage

    def set_montage(self, montage):
        self.montage.first.set(montage.first.get())
        self.montage.last.set(montage.last.get())

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def set_scene_range(self, first, last):
        self.montage.set_scene_range(first, last)

    def get_range_with_preroll(self):
        return self.montage.get_range_with_preroll()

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
        extra_folder = self.extra_resources.path()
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
        extra_folder = self.extra_resources.path()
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

    def connect_to_prod_tracker(self):
        prod_tracker = self.root().project().production_tracker_client()

        film_name = self.get_film().name()
        sequence_name = self.get_sequence().name()
        shot = prod_tracker.ensure_shot_exists(film_name, sequence_name, self.name())
        self.set_prod_tracker_id(shot["id"])

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug("Successfully connected shot '{}' to prod tracker".format(self.name()))
        # Also connect all tasks of asset
        for task in self.tasks.mapped_items():
            task.connect_to_prod_tracker()

        self.touch()

class GoToSettings(flow.Action):
    _shots = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._shots.settings.oid())


class SyncShotsFromProdTracker(ProdTrackerAction):
    """
    Will update the shots of the current sequence.
    Take the list of dict shots from the prod tracker, filter it to get only the sequence shots.
    Use the function of synchronize films from prod tracker.
    """

    _shots = flow.Parent()  # Mapped items of shots
    _sequence = flow.Parent(2)  # Sequence object
    _films = flow.Parent(5)  # Mapped items of films

    running = flow.BoolParam().ui(hidden=True)
    only_missing = flow.BoolParam(True)
    update_montage = flow.BoolParam(False)
    _update_castings = flow.BoolParam(False)
    _update_tasks_status = flow.BoolParam(False)
    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"

    def __init__(self, parent, name):
        super(SyncShotsFromProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self.running.get():
            self.message.set("Synchronizing is currently running")
            return [self.CANCEL]
        return super(SyncShotsFromProdTracker, self).get_buttons()

    def run(self, button):

        if button is self.CANCEL:
            return

        self.running.set(True)

        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_shots = prod_tracker.get_shots()
        current_sequence_name = self._sequence.name().title()

        prod_tracker_sequence_shots = []
        # Filter that get only shot of the current sequence (Sequence name inside the prod tracker shot's sequence name)
        # Todo: Maybe we need adapt the filter for futur changment
        for prod_tracker_shot in prod_tracker_shots:
            prod_tracker_sequence_name = prod_tracker_shot['sequence']['name'].title()
            if current_sequence_name in prod_tracker_sequence_name:
                prod_tracker_sequence_shots.append(prod_tracker_shot)

        #  Synchronize function param with the global function :
        # self._films.sync_films_from_prod_tracker.update_tasks_status.set(self.update_tasks_status.get())
        # self._films.sync_films_from_prod_tracker.update_castings.set(self.update_castings.get())
        # self._films.sync_films_from_prod_tracker.update_montage.set(self.update_montage.get())
        # self._films.sync_films_from_prod_tracker.running.set(self.running.get())
        # #  Using the global function of synchronizing
        # self._sync_process = threading.Thread(target=self._films.sync_films_from_prod_tracker.synchronize,
        #                                       args=[prod_tracker_sequence_shots])
        # self._sync_process.start()

        for shot_dict in prod_tracker_sequence_shots:
            shot_name = shot_dict['name']
            if shot_name.startswith('_'):
                continue
            try:
                shot = self._shots.get_mapped(shot_name)
            except flow.MappedNameError:
                shot = self._shots.add(shot_name)

            if self.update_montage.get():
                start_frame = int(shot.get_settings().global_settings.shots_start_frame.get())
                frame_out = int(shot_dict['data']['frame_out'])
                frame_in = int(shot_dict['data']['frame_in'])
                duration = frame_out - frame_in + 1
                shot.montage.first.set(start_frame)
                shot.montage.last.set(start_frame + duration - 1)

        self.running.set(False)
        logging.getLogger('kabaret.smks_studio.organ').info("Shots list frame range has been"
                                                            " updated from production tracker")
        self._shots.touch()

    def _fill_ui(self, ui):
        super(SyncShotsFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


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

    shots_start_frame = flow.Param(None)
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


class ImportTimelineFile(SmksAction):
    _shots = flow.Parent()

    timeline_file = flow.Param("").ui(editor='path', mode='r', filters="*.otio; *.edl; *.xml")
    update_prod_tracker = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Reset settings with new timeline file (*.otio, *.edl, *.xml)"
    OK = "Import"

    def run(self, button):
        if button is self.CANCEL:
            return

        self._shots.import_timeline_file(self.timeline_file.get(), self.update_prod_tracker.get())


class IngestUbisoftAction(SmksAction):
    _shots = flow.Parent()
    source_folder = flow.Param(r"\\192.168.1.203\ftpubisoftanima\ubisoft\From_Ubisoft\__TEST__UBI__") \
        .ui(editor="path", mode="d+")

    edit = flow.BoolParam()
    previz = flow.BoolParam()
    board = flow.BoolParam()
    sound = flow.BoolParam()
    camera = flow.BoolParam()

    DEFAULT_MESSAGE = "Update Shots from Ubisoft receptions"
    OK = 'Ingest'

    def __init__(self, parent, name):
        super(IngestUbisoftAction, self).__init__(parent, name)
        self._ingest_process = None

    def get_buttons(self):
        if self._ingest_process and self._ingest_process.is_alive():
            self.set_warning_message("An ingest process is already being processed !")
            return [self.CANCEL]
        return super(IngestUbisoftAction, self).get_buttons()

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        folders = self.source_folder.get().split(';')
        self._ingest_process = threading.Thread(target=self._shots.ingest_from_ubisoft,
                                                args=[folders],
                                                kwargs=dict(
                                                    ingest_edits=self.edit.get(),
                                                    ingest_sounds=self.sound.get(),
                                                    ingest_cameras=self.camera.get(),
                                                    ingest_previz=self.previz.get(),
                                                    ingest_boards=self.board.get()
                                                ))
        self._ingest_process.start()


class IngestAnimaAction(SmksAction):
    _shots = flow.Parent()
    source_folder = flow.Param(r"\\192.168.1.203\ftpubisoftanima\anima\From_Anima") \
        .ui(editor="path", mode="d+")
    maya_scenes = flow.BoolParam()
    blasts = flow.BoolParam()
    do_confo_anim = flow.BoolParam()
    make_maya_blast = flow.BoolParam()
    make_blender_blast = flow.BoolParam()

    DEFAULT_MESSAGE = "Update Shots from Anima receptions"
    OK = 'Ingest'

    def __init__(self, parent, name):
        super(IngestAnimaAction, self).__init__(parent, name)
        self._ingest_process = None

    def get_buttons(self):
        if self._ingest_process and self._ingest_process.is_alive():
            self.set_warning_message("An ingest process is already being processed !")
            return [self.CANCEL]
        return super(IngestAnimaAction, self).get_buttons()

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        folders = self.source_folder.get().split(';')
        self._ingest_process = threading.Thread(target=self._shots.ingest_from_anima,
                                                kwargs=dict(
                                                    source_folders=folders,
                                                    ingest_mayascenes=self.maya_scenes.get(),
                                                    ingest_blasts=self.blasts.get(),
                                                    ingest_do_confo_anim=self.do_confo_anim.get(),
                                                    make_blender_blast=self.make_blender_blast.get(),
                                                    make_blast=self.make_maya_blast.get()
                                                ))
        self._ingest_process.start()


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


class MakeUbiDelivery(CopyAssetsAction):
    _shots = flow.Parent()

    get_fx_render = flow.BoolParam(False)
    get_shot_exr_and_movies = flow.BoolParam(False)
    only_movies = flow.BoolParam(False)

    REPORT_HEADER = ["Name", "Sequence", "Shot", "Scene Work", "Casting/Dependencies"]

    def __init__(self, parent, name):
        super(MakeUbiDelivery, self).__init__(parent, name)

    # Override this function to have the proper informations
    def is_asset_delivery(self):
        return False

    def update_file(self, src, dst):
        import shutil
        from smks_studio.utils.file import file_modification_date

        if not os.path.isfile(dst):
            shutil.copyfile(src, dst)
            return False
        else:
            if file_modification_date(dst) + 50 < file_modification_date(src):
                shutil.copyfile(src, dst)
                return True
            return False

    def _init_files_to_copy(self, task, to_copy, logger, shot_name, json_data, scene_range):
        from smks_studio.flow.burrow.project.shot.comp import CompRenderProduct

        bool_exr_exist = False
        bool_movie_exist = False
        # get all pertinent files from task
        out = task.outputs.mapped_items()
        for output in out:
            if isinstance(output, CompRenderProduct):
                # path = output.get_direct_read_path()
                # path = path.replace(".VALID", "")
                name = output.file_path()

                if name.endswith("_OutputEXR"):
                    # Get list of valid version
                    list_versions = [output for output in output.get_valid_versions() if
                                     (("VALID" not in output) and ("HEAD" not in output) and ("WORK" not in output))]
                    if list_versions:
                        bool_exr_exist = True
                        list_versions_sorted = sorted(list_versions)
                        version = list_versions_sorted[-1]

                        # Add shot datas to json datas
                        json_data[shot_name] = []
                        json_data[shot_name].append({
                            "version": version,
                            "scene range": scene_range
                        })
                        if not self.only_movies.get():
                            # Add folder with exr files path to to_copy
                            to_copy.add(output.get_direct_read_path())
                    else:
                        logger.warning("Shot %s: OutputEXR Valid not found" % shot_name)

                elif name.endswith("_Output"):
                    # Get list of valid version
                    list_versions = [output for output in output.get_valid_versions() if
                                     (("VALID" not in output) and ("HEAD" not in output) and ("WORK" not in output))]
                    if list_versions:
                        bool_movie_exist = True
                        # Add video path to to_copy
                        to_copy.add(output.movie.get_direct_read_path())
                    else:
                        logger.warning("Shot %s: Movie Output Valid not found" % shot_name)

        if not (bool_exr_exist and bool_movie_exist):
            logger.warning("Shot %s : OutputEXR or Output folders not found" % shot_name)
            return False

        return True

    def _count_tree_files_number(self, folder):
        """
        :param (str) folder: folder where the search is going to be done
        :return: number of files inside all the tree structure
        """
        files_count = 0
        for root, dirs, files in os.walk(folder):
            files_count += len(files)
        return files_count

    def process(self, process_assets=True):
        from smks_studio.utils.file import copy_folder, UPDATE_IF_EXISTS
        import logging
        import os
        import json
        from smks_studio.flow.burrow.products.images.render import RenderProduct, BlenderLightingRenderProduct

        logger = logging.getLogger("kabaret.smks_studio")
        dst_folder = self.destination_folder.get()
        package_name = self.package_name.get()
        src_path = self.root().project().path()
        to_copy = set()

        if not os.path.isdir(dst_folder):
            os.makedirs(dst_folder)

        # Init CSV and HTML
        self.init_report(dst_folder, package_name)
        json_data = {}

        try:
            json_file = open(os.path.join(dst_folder, package_name) + '.json', 'r')
        except:
            pass
        else:
            json_data = json.load(json_file)
            json_file.close()

        with self.open_report_table(self.REPORT_HEADER):
            # travel all assets/shots selected by the user
            selected_shots = self.to_package.get()
            all_shots = self.to_package.unfiltered_choices()

            # check if sequence are selected and add the shot that are afiliate
            for i, shot_name in enumerate(self.to_package.get()):
                if not '_Sh' in shot_name:
                    # filter all shots from sequence "shot_name"
                    filter = str(shot_name).lower()
                    link_shots = [name for name in all_shots if filter in name.lower()]
                    selected_shots += link_shots
            selected_shots = list(set(selected_shots))
            max = len(selected_shots) * 10
            copy_progress_coef = 25.0 / max

            for i, shot_name in enumerate(selected_shots):
                # process the corresponding shot
                logger.info("shot copy %s %d/%d \nprogress:%s"
                            % (shot_name, i * 10 + 1, max, 10 * i * copy_progress_coef))

                shot = self._shots.get_mapped(shot_name)

                if self.get_shot_exr_and_movies.get():
                    try:
                        compo = shot.get_task("Compositing")
                    except flow.MappedNameError:
                        logger.warning("%s has no task 'Compositing'", shot_name)
                    else:
                        # Put in to_copy files to copy and add to json_data the number of the validate version
                        scene_range = shot.montage.get_scene_range()
                        bool_found_outputs = self._init_files_to_copy(
                            compo, to_copy, logger,
                            shot_name, json_data, scene_range
                        )

                if self.get_fx_render.get():
                    try:
                        fx = shot.get_task("FX")
                    except flow.MappedNameError:
                        pass
                    else:
                        types = (RenderProduct, BlenderLightingRenderProduct)
                        self._add_valid_objects_from_task(to_copy, tuple(types), fx)

        # Add datas in json file
        with open(os.path.join(dst_folder, package_name) + '.json', 'w') as json_file:
            json.dump(json_data, json_file, sort_keys=True, indent=2)

        self.csv_writer.writerow([])
        result = {}
        if to_copy:
            with self.open_report_table(["Delivered Files"]):
                copy_progress_coef = 75.0 / len(to_copy)
                # copy all files
                for j, src in enumerate(sorted(to_copy)):
                    if not src:
                        continue

                    # Find the good destination path
                    if '|' in src:
                        src, dst_basename = src.split('|')
                        if not os.path.exists(src):
                            logger.warning("%s is not found on the server", src)
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                        dst = os.path.join(os.path.dirname(dst), dst_basename)

                    else:
                        if not os.path.exists(src):
                            logger.warning("%s is not found on the server", src)
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))

                    # Log progress
                    result[src] = dst
                    # Ubisoft's nomenclature
                    dst = dst.replace('/', '\\').replace("SHOTS\\", "").replace(r"\s", r"\S").replace(
                        "OUTPUTS\\VERSIONS\\", "").replace("Render_Output", "").replace(".VALID", "")
                    # Remove '_' from movie
                    dst = dst.replace("Compositing_.", "Compositing.")

                    logger.info("File Copy %s -> %s \nprogress:%s"
                                % (src, dst, 25 + j * copy_progress_coef))

                    # Create or update direction folder and copy files inside
                    try:
                        os.makedirs(os.path.dirname(dst))
                    except OSError:
                        pass

                    try:
                        if os.path.isfile(src):
                            if self.update_file(src, dst):
                                shot_files_update = dst.split('\\')[-1]
                                logger.info("%s has been updated." % shot_files_update.replace(".mp4", ""))
                        else:
                            copy_folder(src, dst, if_exists_behavior=UPDATE_IF_EXISTS)
                            length_src = self._count_tree_files_number(src)
                            length_dst = self._count_tree_files_number(dst)
                            if length_dst != length_src:
                                logger.warning(
                                    "%s %d .exr frames are missing" % (dst.split('\\')[-1], length_src - length_dst))
                                copy_folder(src, dst, if_exists_behavior=UPDATE_IF_EXISTS)
                                length_src = self._count_tree_files_number(src)
                                length_dst = self._count_tree_files_number(dst)
                                if length_dst != length_src:
                                    logger.warning("Retry %s %d copy .exr but still missing frames :(" % (
                                        dst.split('\\')[-1], length_src - length_dst))
                                else:
                                    logger.info("%s .exr missing frames has been corrected" % (dst.split('\\')[-1]))
                    except Exception as e:
                        logger.error(str(e))
                    else:
                        self.add_report_row([dst])
        else:
            logger.warning("Nothing to copy !")

        logger.info("Shots Packaging\nPost Process")

        logging.getLogger("kabaret.smks_studio").info("Shots Packaging\nprogress:100")

        self.close_report()


class MakeAnimaDelivery(CopyAssetsAction):
    _shots = flow.Parent()

    with flow.group("Delivery options"):
        sounds = flow.BoolParam()
        movies = flow.BoolParam()
        assets = flow.BoolParam()
        anim = flow.BoolParam()
        cameras = flow.BoolParam()

    with flow.group("Post process"):
        # force_texturing = flow.BoolParam()
        force_relative_paths = flow.BoolParam()
        force_import_camera_from_ref = flow.BoolParam()
        validate_delivery = flow.BoolParam()
        # clean_dispensable_files = flow.BoolParam()
        # copy_movies = flow.BoolParam()

    REPORT_HEADER = ["Name", "Sequence", "Shot", "Scene Work", "Casting/Dependencies"]

    def __init__(self, parent, name):
        super(MakeAnimaDelivery, self).__init__(parent, name)

    def _add_camera_task(self, task, to_copy, asset_dependencies):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.asset.actors import ActorizationTask
        from ..asset import MayaAnimActor
        from smks_studio.flow.burrow.project.asset import SetTask

        # get all pertinent files from task
        for input in task.inputs.mapped_items():
            if isinstance(input, AssetActorInput):
                # if the input is an actor, get all actors types
                asset = input.asset.get()
                if not asset or isinstance(asset, SetTask):
                    continue
                asset_dependencies.add(asset)

                # add sub_tasks
                sub_task = asset.get_task_of_type(ActorizationTask)
                for output in sub_task.outputs.mapped_items():
                    if isinstance(output, MayaAnimActor):
                        to_copy.add(output.get_direct_read_path())

            else:
                to_copy.add(input.get_direct_read_path())

        # if type = MayaBlastProduct recup attribut movie
        for output in task.outputs.mapped_items():
            to_copy.add(output.get_direct_read_path())

    def _add_tasks_movies(self, task, to_copy):
        from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
        from smks_studio.utils.file import is_video

        # get all pertinent files from task
        for input in task.inputs.mapped_items():
            if is_video(input.get_direct_read_path() or ''):
                to_copy.add(input.get_direct_read_path())

        # if type = MayaBlastProduct recup attribut movie
        for output in task.outputs.mapped_items():
            if isinstance(output, MayaAnimBlastProduct):
                print('OUTPUT READ_PATH: ', output.get_direct_read_path())
                to_copy.add(output.get_direct_read_path())
                basename = os.path.basename(output.file_path())
                basename = basename.split('.', 1)[0]
                movie_path = output.movie.get_direct_read_path()
                if not os.path.isfile(movie_path):  # Tweak because of movie renaming
                    movie_path = os.path.join(os.path.dirname(output.get_direct_read_path()),
                                              'movie.VALID.mp4')
                to_copy.add(movie_path + '|%s.mp4' % basename)

    def update_file(self, src, dst):
        import shutil
        from smks_studio.utils.file import file_modification_date

        if file_modification_date(dst) + 50 < file_modification_date(src):
            shutil.copyfile(src, dst)

    def _add_anim_task(self, task, to_copy, asset_dependencies, copy_outputs=False):
        import logging
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.asset import SetTask
        from smks_studio.flow.burrow.project.asset.actors import ActorizationTask, MayaActor
        from smks_studio.flow.burrow.project.asset.texturing import TexturingTask
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.maya import mayapy_subprocess

        logger = logging.getLogger("kabaret.smks_studio")

        # get all pertinent files from task
        for input in task.inputs.mapped_items():
            if isinstance(input, AssetActorInput):
                if not self.assets.get():
                    continue
                # if the input is an actor, get all actors types
                asset = input.asset.get()
                if not asset or isinstance(asset, SetTask):
                    continue
                if asset in asset_dependencies:
                    continue
                asset_dependencies.add(asset)

                # add texturing
                texturing_task = asset.get_task_of_type(TexturingTask)
                if texturing_task:
                    for output in texturing_task.outputs.mapped_items():
                        if output.file.is_versioned():
                            to_copy.add(output.get_direct_read_path(None))
                        else:
                            to_copy.add(output.file_path())

                # add sub_tasks
                sub_task = asset.get_task_of_type(ActorizationTask)
                for output in sub_task.outputs.mapped_items():
                    if isinstance(output, MayaActor):
                        to_copy.add(output.get_direct_read_path())
            elif not isinstance(input, ProductRefInput):
                to_copy.add(input.get_direct_read_path())

        if self.anim.get():
            for work in task.works.mapped_items():
                print('WORK : ', work.file_path())
                if self.force_import_camera_from_ref.get():
                    env = self.root().project().get_environment('Maya')
                    script = "from smks_studio.flow.common.dcc_scripts.maya import utils;" \
                             "utils.open_scene(%r);" \
                             "utils.reap_references_for_pattern('CM_*');" \
                             "utils.clean_ref_nodes();" \
                             "utils.save_scene(%r)" % (work.file_path(), work.file_path())

                    mayapy_subprocess.execute_mayapy(env.get_mayapy(), script, env.get_env(None, False)).wait()
                to_copy.add(work.file_path())

            if copy_outputs:
                # if type = MayaBlastProduct recup attribut movie
                for output in task.outputs.mapped_items():
                    print('OUTPUT rp: ', output.get_direct_read_path())
                    print('OUTPUT fp: ', output.file_path())
                    to_copy.add(output.get_direct_read_path())
                    to_copy.add(output.file_path())

    def process(self, process_assets=True):
        import shutil
        import logging
        import os

        max = len(self.to_package.get()) * 10
        logger = logging.getLogger("kabaret.smks_studio")
        dst_folder = self.destination_folder.get()
        package_name = self.package_name.get()
        src_path = self.root().project().path()
        to_copy = set()

        if not os.path.isdir(dst_folder):
            os.makedirs(dst_folder)

        # Init CSV and HTML
        self.init_report(dst_folder, package_name)
        with self.open_report_table(self.REPORT_HEADER):
            # traval all assets/shots selected by the user
            copy_progress_coef = 25.0 / max
            project_path = self.root().project().path()
            dependencies = set()
            for i, shot_name in enumerate(self.to_package.get()):
                # process the corresponding shot
                logger.info("shot copy %s %d/%d \nprogress:%s"
                            % (shot_name, i * 10 + 1, max, 10 * i * copy_progress_coef))
                shot = self._shots.get_mapped(shot_name)
                camera_product = None
                camera = None

                # get camera files
                if self.cameras.get():
                    try:
                        camera = shot.get_task("Camera")
                    except flow.MappedNameError:
                        pass
                    else:
                        self._add_camera_task(camera, to_copy, dependencies)
                        camera_product = camera.default_product()
                        if camera_product:
                            dependencies.add(camera_product)

                try:
                    animation = shot.get_task("Animation")
                except flow.MappedNameError:
                    pass
                else:
                    self._add_anim_task(animation, to_copy, dependencies)

                if self.movies.get():
                    for task_name in ["Reference_S", "Layout"]:
                        try:
                            task = shot.get_task(task_name)
                        except flow.MappedNameError:
                            pass
                        else:
                            self._add_tasks_movies(task, to_copy)

                if self.sounds.get():
                    extra_folder = shot.extra_resources.path()
                    for root, dirs, files in os.walk(extra_folder):
                        if 'anim' not in os.path.relpath(root, extra_folder).lower():
                            continue
                        if os.path.basename(root).startswith('.'):
                            continue
                        for f in files:
                            if f.endswith('.wav') and '_16b' not in f:
                                to_copy.add(os.path.join(root, f))

        self.csv_writer.writerow([])
        result = {}
        if to_copy:
            with self.open_report_table(["Delivered Files"]):
                copy_progress_coef = 75.0 / len(to_copy)
                # copy all files
                for j, src in enumerate(sorted(to_copy)):
                    if not src:
                        continue
                    if '|' in src:
                        src, dst_basename = src.split('|')
                        if not os.path.exists(src):
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                        dst = os.path.join(os.path.dirname(dst), dst_basename)
                    else:
                        if not os.path.exists(src):
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                    result[src] = dst
                    logger.info("File Copy %s -> %s \nprogress:%s"
                                % (src, dst, 25 + j * copy_progress_coef))
                    try:
                        os.makedirs(os.path.dirname(dst))
                    except OSError:
                        pass
                    try:
                        if os.path.isfile(src):
                            self.update_file(src, dst)
                        else:
                            shutil.copytree(src, dst, copy_function=self.update_file)
                    except Exception as e:
                        print(e)
                    else:
                        self.add_report_row([dst])
        else:
            logger.warning("Nothing to copy !")

        logger.info("Shots Packaging\nPost Process")

        if self.force_relative_paths.get() is True:
            self.do_force_relative_paths()
        else:
            logging.getLogger("kabaret.smks_studio").info("No force relatives paths post process, continue.")

        if self.validate_delivery.get() is True:
            self.do_validate_delivery(dst_folder)
        else:
            logging.getLogger("kabaret.smks_studio").info("Not checking deliveries output.")
        self.close_report()

        logging.getLogger("kabaret.smks_studio").info("Shots Packaging\nprogress:100")

    def do_validate_delivery(self, rootpath):
        import smks_studio.flow.burrow.project.shot.delivery as delivery
        logs = delivery.validate_delivery(rootpath, self.anim.get(), self.assets.get())
        if logs:
            logging.getLogger("kabaret.smks_studio").warning(
                'Validate Delivery\nThere are some errors, check the file "errors.txt"!')
        else:
            logging.getLogger("kabaret.smks_studio").info("Validate Delivery\nNo error detected")
        filepath = os.path.join(rootpath, 'errors.txt')
        with open(filepath, 'w') as file_handler:
            for item in logs:
                file_handler.write("{}\n".format(item))

    def do_force_relative_paths(self):
        dst_folder = self.destination_folder.get()
        logging.getLogger("kabaret.smks_studio").info("Shots Packaging\nPost Process CLEAN PATHS IN MA FILES")
        for root, dirs, files in os.walk(dst_folder):
            for f in files:
                if not f.endswith('.ma'):
                    continue
                file_path = r'{0}\{1}'.format(root, f)
                with open(file_path, 'r') as read_stream:
                    lines = read_stream.read()
                    if 'Q:/RRSpecial' in str(lines):
                        with open(file_path, 'w') as write_stream:
                            write_stream.write(str(lines).replace('Q:/RRSpecial', '$PROJECT_PATH'))
        logging.getLogger("kabaret.smks_studio").info("Shots Packaging\nPost Process CLEAN PATHS IN MA FILES : DONE")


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
    ICON = 'add'

    _shots = flow.Parent()

    task_name = flow.Param("").ui(hidden=True)  # Override to hide it

    first = flow.Param(1).watched()
    last = flow.Param(1).watched()
    first_frame = flow.Param(1).watched()
    duration = flow.Param(100).watched()
    step = flow.Param(1).watched()
    prefix = flow.Param('P').watched()
    padding = flow.Param(3).watched()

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
    sync_from_prod_tracker = flow.Child(SyncShotsFromProdTracker).ui(label="Synchronize Shots From Prod Tracker")
    import_timeline_action = flow.Child(ImportTimelineFile).ui(label="Import Timeline File...")

    _clone_shot = flow.Child(CloneShotConnectAction)
    add_task = flow.Child(AddShot).ui(label="Add Shot")  # Override of AddTask to use the proper adding action
    add_multi_shots = flow.Child(AddMultiShots)

    with flow.group("Ingest"):
        ingest_ubisoft = flow.Child(IngestUbisoftAction)
        ingest_anima = flow.Child(IngestAnimaAction)

    with flow.group("BAB"):
        make_babs = flow.Child(MakeBABsAction)

    with flow.group("Delivery"):
        make_anima_delivery = flow.Child(MakeAnimaDelivery)
        make_ubi_delivery = flow.Child(MakeUbiDelivery)

    # copy_files_to = flow.Child(SmksAction).ui(hidden=True)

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

    def ingest_preview(self, shot, preview_file, range):
        import tempfile
        from smks_studio.flow.common.action.video import ConvertVideo
        try:
            references = shot.get_task("Reference S")
        except flow.MappedNameError:
            references = shot.add_task("Reference S", ProductTask)

        references.update_from_prod_tracker()

        file_basename = os.path.basename(preview_file)
        shot_preview = tempfile.NamedTemporaryFile(suffix=file_basename, delete=False).name
        ConvertVideo.convert(preview_file, shot_preview, "mp4",
                             frame_rate=self.settings.image.frame_rate.get(),
                             range=range)

        shot_preview2 = tempfile.NamedTemporaryFile(suffix=file_basename, delete=False).name
        ConvertVideo.convert(shot_preview, shot_preview2, "mp4",
                             frame_rate=self.settings.image.frame_rate.get(),
                             crop_height="ih-240")

        for input in references.inputs.mapped_items():
            if os.path.exists(input.path()):
                os.remove(input.path())

        references.inputs.clear()
        references.inputs.add_input_from_file(shot_preview, input_name=shot.name() + "WithInfo", copy=True)
        references.inputs.add_input_from_file(shot_preview2, input_name=shot.name(), copy=True)

        try:
            references._references
        except AttributeError:
            logging.getLogger("kabaret.smks_studio.ingest").debug("Cannot update %s" % references.oid())
            return

        # _references._references.clear_references(True)
        references._references.add_references_from_file([shot_preview], True,
                                                        True, status="Supervisor review")
        references._references.add_references_from_file([shot_preview2], True,
                                                        True, status="Supervisor review")

    def ingest_previz(self, file_path, basename, sequences, jobs):
        sequence = self.get_sequence_from_filename(sequences, basename)
        if sequence[0]:
            try:
                references = sequence[0].get_task("Previz")
            except flow.MappedNameError:
                references = sequence[0].add_task("Previz", ProductTask)

            try:
                layout = sequence[0].get_task("Layout")
            except flow.MappedNameError:
                layout = sequence[0].add_task("Layout", LayoutTask)

            input = references.inputs.add_input_from_file(file_path, "Ubi_Previz", copy=True)

            references.outputs.clear()
            product = references.outputs.add_product_from(input, UbiPrevizAlembicIngest)
            gpu_cache = references.outputs.add_product_from(product, UbiPrevizGPUIngest)
            timed_bake = references.outputs.add_product_from(product, UbiPrevizMayaBaked)
            # layout.inputs.add_input_from_product(timed_bake), previz is too heavy
            if not os.path.isfile(gpu_cache.get_direct_read_path()):
                jobs.append(product.generate(force=True, do_publish=True, do_validate=True))
                jobs[-1].wait(5)
            if not os.path.isfile(timed_bake.get_direct_read_path()):
                jobs.append(product.generate(force=True, do_publish=True, do_validate=True))
                jobs[-1].wait(5)
            return input.path()
        return "ERROR: Cannot find sequence for %s" % basename

    def ingest_camera(self, file_path, basename, shots, cam_shots):
        try:
            shot = self.get_shot_from_filename(shots, basename)
            if not shot:
                raise RuntimeError("No shot valid")
        except RuntimeError:
            return "ERROR: Cannot find shot for file %s" % basename
        else:
            try:
                cam_task = shot.get_task("Camera")
            except flow.MappedNameError:
                cam_task = shot.add_task("Camera", CameraTask)
            input = cam_task.inputs.add_input_from_file(file_path, copy=True)
            cam_shots.add(shot)
            return input.path()

    def ingest_sequence_preview(self, preview_file, basename, sequences, shots):
        sequence = self.get_sequence_from_filename(sequences, basename)
        handled = []
        if sequence[0] and sequence[0].name().lower() == basename.split('.', 1)[0].lower():
            self.ingest_preview(sequence[0], preview_file, range=None)
            handled.append("Update Kitsu: %s" % sequence[0].name())

            for shot in sequence[1]:
                try:
                    self.ingest_preview(shot, preview_file,
                                        range=(shot.montage.first.get(), shot.montage.last.get() + 1))
                except Exception:
                    handled.append("Cannot Update Kitsu for %s" % shot.name())
                else:
                    handled.append("Update Kitsu: %s" % shot.name())
        return handled

    def ingest_edit(self, seq_folder, edit_folder, prod_tracker):
        sequence = os.path.basename(seq_folder)
        file = ''
        timeline_file = None
        for file in os.listdir(edit_folder):
            if file.endswith(".xml"):
                timeline_file = os.path.join(edit_folder, file)
                break
        if timeline_file:
            self.import_timeline_file(timeline_file, True)
            return timeline_file, "Update shots montage"
        else:
            try:
                sequence = self.get_mapped(sequence)
            except flow.MappedNameError:
                sequence = self.add(sequence)

            seq_id = prod_tracker.add_shot(os.path.basename(os.path.dirname(seq_folder)), os.path.basename(seq_folder),
                                           tasks=["Shot Status", "Ingest S", "Reference S"])
            sequence._prod_tracker_id.set(seq_id)
            sequence.update_from_prod_tracker()
        return timeline_file, "ERROR: Cannot find timeline file for %s" % sequence

    def build_camera(self, cam_task, shot, jobs):
        from .anim import UbiCamWork
        cam_task.works.clear()
        cam_work = cam_task.works.add("", UbiCamWork)
        cam_task.outputs.clear()
        cam_product = cam_task.outputs.add("%s_Camera" % shot.name(), CameraMayaProduct)
        cam_product.main_source.set(cam_work)
        cam_product = cam_task.outputs.add("%s_Camera" % shot.name(), CameraBaked)
        cam_product.main_source.set(cam_work)
        jobs.append(cam_work.initialize(do_publish=True, do_validate=True))

    def ingest_from_anima(self, source_folders, ingest_mayascenes=True,
                          ingest_blasts=True, ingest_do_confo_anim=False,
                          make_blast=True, make_blender_blast=True):
        """For each folders specified as arguments it will traverse the hierarchy to find animation shots and:
        - import .ma scenes into Kabaret as a WORK anim
        - import SSAO blasts and blast image sequence in "Anim deliver" task with "REV TECH" status
        """
        import re

        logger = logging.getLogger('kabaret.smks_studio.ingest')
        logger.info('Start Ingest From Anima\nprogress:0')
        prodtracker = self.root().project().production_tracker_client()
        errors = []
        folders = {}
        for folder in source_folders:
            r = self.get_anim_folders(folder)
            if r:
                folders = dict(folders, **r)
        logger.info('Ingest - Folders detected: {}'.format([os.path.basename(i) for i in folders.keys()]))
        total = 1 + len(folders) * ingest_mayascenes + len(folders) * ingest_blasts + len(
            folders) * ingest_do_confo_anim
        step = 0

        for folder in folders:
            try:
                asset = os.path.basename(folder)
                regex = r'(Act\d*_Seq\d*)_(Sh.*)'
                capture = re.search(regex, asset)
                sequence_name, shot_name = capture.groups()
                shot = self.get_shot_from_filename({}, asset)
                if not shot:
                    logger.error('Ingest - Cannot find shot for file: {}'.format(asset))
                    continue
                try:
                    task = shot.get_task("Animation")
                except flow.MappedNameError:
                    task = shot.add_task("Animation", AnimTask)
                folders[folder] = task

                if ingest_blasts:
                    step += 1
                    logger.info("Ingest - Copy Blasts %s\nprogress:%d" % (asset, 100. * step / total))
                    self.ingest_blasts(sequence_name, shot_name, task, asset, folder)

                if ingest_mayascenes:
                    step += 1
                    logger.info("Ingest - Copy Maya Scenes %s\nprogress:%d" % (asset, 100. * step / total))
                    self.ingest_mayascenes(sequence_name, shot_name, task, shot, folder)

                if ingest_do_confo_anim:
                    self.export_anim(task, make_blender_blast=make_blender_blast)

                self.make_anima_blast(shot, task, make_blast)

                logger.info("Ingest - set 'Confo Anim' Status to WTS %s\nprogress:%d" % (asset, 100. * step / total))
                prodtracker.set_shot_task_status(sequence_name, shot_name, 'Confo anim',
                                                 'RND' if ingest_do_confo_anim else 'wts')
                logger.info('Ingest for {} finished'.format(asset))
            except Exception as e:
                import traceback
                err = traceback.format_exc()
                errors.append(asset)
                logger.error(
                    'Shot {} could not be ingested, <span style="color:red;font-weight:bold">ERROR</span>: {}'.format(
                        asset, err))
                error = '<span style="color:red;font-weight:bold">Shot could not be ingested. ERROR:</span><br>' + str(
                    err)
                tasks = ['Anima Delivery', 'Confo anim']
                for task in tasks:
                    task_id = self.get_shot_taskid(sequence_name, shot_name, task)
                    prodtracker.post_task_comment(task_id, error)
                    prodtracker.set_shot_task_status(sequence_name, shot_name, task, 'Hld')
        if errors:
            logger.error('Ingest finished with <span style="color:red;font-weight:bold">critical errors</span>. '
                         'These shots could not be ingested: {}\nprogress:100'.format(errors))
        else:
            logger.info("Ingest Anima Finished")
        logger.info('progress:100')

    def ingest_mayascenes(self, sequence_name, shot_name, task, shot, folder):
        """Import maya scenes in Kabaret"""
        import shutil
        from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

        logger = logging.getLogger("kabaret.smks_studio.ingest")
        work = task.works.mapped_items()[0]
        maya_folder = os.path.join(folder, 'Animation', 'WORKS')
        basename = os.path.basename(work.file_path())
        maya_scene = os.path.join(maya_folder, basename)

        def get_logs(product, job):
            warnings = critical = []
            if job:
                try:
                    job.wait(raise_error=True)
                    logs = job.get_log()  # We need that line to get the warnings
                    warnings = job.warnings.get()
                except Exception as e:
                    critical = e
            if critical:
                msg = '<span style="color:red;font-weight:bold">{} CRITICAL:</span><br>{}<br>'.format(product.TYPENAME,
                                                                                                      critical)
            elif warnings:
                msg = '<span style="color:orange;font-weight:bold">{} WARNINGS:</span><br>'.format(
                    product.TYPENAME) + '<br>'.join(warnings)
            else:
                msg = '<span style="color:green;font-weight:bold">{}: No warning detected</span>'.format(
                    product.TYPENAME)
            msg = msg + '<br><br>'
            return msg

        if os.path.isfile(maya_scene):
            logger.debug('Copy and publish maya scene: {}'.format(maya_scene))
            shutil.copyfile(maya_scene, work.file_path())
            work.file.do_publish('Ingest From Anima', also_validate=True)
            note = ''
            for product_type in [MayaSceneDescription]:
                product = task.outputs.get_product_of_type(product_type)
                if not product:
                    note = note + '<span style="color:orange;font-weight:bold">{}: No job found </span><br><br>'.format(
                        product_type.TYPENAME)
                    continue
                job = product.make_product_jobs.last_job()
                note = note + get_logs(product, job)
                if product_type.TYPENAME == 'AnimProduct':
                    job = product.synchro_casting_jobs.create_job()
                    job.submit()
                    note = note + get_logs(product, job)

            task_id = self.get_shot_taskid(sequence_name, shot_name, 'Confo anim')
            prodtracker = self.root().project().production_tracker_client()
            prodtracker.post_task_comment(task_id, note)
        else:
            logger.error('Cannot find Maya scene: {}'.format(maya_scene))

    def export_anim(self, task, make_blender_blast):
        task.export_anim_data.send_to_muster.set(True)
        task.export_anim_data.run_blast.set(make_blender_blast)
        task.export_anim_data.run('')

    def make_anima_blast(self, shot, task, generate_now=True):
        from smks_studio.flow.burrow.project.shot.anim.anim_ingest import AnimaAnimBlastProduct
        product = task.get_product_of_type(AnimaAnimBlastProduct, create=True, strict=True)
        if generate_now:
            job = product.generate(force=True, do_publish=True, do_validate=True,
                                   update_prod_tracker=False)
            job.wait()

    def get_shot_taskid(self, sequence_name, shot_name, task_name):
        prod_tracker = self.root().project().production_tracker_client()
        shot_id = prod_tracker.find_shot_id(sequence_name, shot_name)
        tasks = prod_tracker.get_shot_tasks(shot_id)
        for task in tasks:
            if task['task_type_name'] == task_name:
                return task['id']

    def ingest_blasts(self, sequence_name, shot_name, task, asset, folder):
        """Import color blast then SSAO blast in Kabaret"""
        import errno
        import shutil
        from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
        logger = logging.getLogger('kabaret.smks_studio.ingest')

        blasts_folder = os.path.join(folder, 'Animation', 'OUTPUTS')
        blasts = [os.path.join(blasts_folder, f) for f in os.listdir(blasts_folder) if f.endswith('.mp4')]
        blasts = sorted(blasts)  # SSAO blast need to be before the color one
        if len(blasts) < 2:
            logger.error('Some blasts are missing for shot "{}"'.format(asset))
        self.add_previews_to_kitsu(sequence_name, shot_name, blasts, task_name='Anima Delivery', is_main_preview=True,
                                   status='REV TECH', force=True)

        product = task.outputs.get_product_of_type(MayaAnimBlastProduct, strict=True, create=True)
        try:
            os.makedirs(os.path.dirname(product.movie.path()))  # ??? Dossier pas cree par Kabaret ?
        except OSError as exception:
            if exception.errno != errno.EEXIST:
                raise
        img_seq_dest = product.file_path()
        try:
            os.makedirs(img_seq_dest)
        except OSError:
            pass
        img_seq_source = os.path.join(folder, 'Animation', 'OUTPUTS', os.path.split(folder)[1] + '-Blast')
        logger.debug('Copy Image Sequence blasts from {} to {}'.format(img_seq_source, img_seq_dest))

        for file in os.listdir(img_seq_source):
            shutil.copyfile(os.path.join(img_seq_source, file), os.path.join(img_seq_dest, file))

        product.auto_send_to_prod_tracker.set(False)
        product.folder.do_publish("Anima Delivery", True)

    def add_previews_to_kitsu(self, sequence_name, shot_name, previews, task_name, is_main_preview=False, status=None,
                              force=False):
        # Add blasts to Kitsu
        logger = logging.getLogger('kabaret.smks_studio.ingest')
        prod_tracker = self.root().project().production_tracker_client()
        shot_id = prod_tracker.find_shot_id(sequence_name, shot_name)
        tasks = prod_tracker.get_shot_tasks(shot_id)
        for task in tasks:
            if task['task_type_name'] == task_name:
                task_id = task['id']
        try:
            prod_tracker.add_previews(task_id, previews, is_main_preview=is_main_preview, status=status, force=force)
            logger.debug('Added previews to {} for shot {}_{}'.format(task_name, sequence_name, shot_name))
        except NameError:
            logger.error('Cannot update previews for {}_{} {}'.format(sequence_name, shot_name, task_name))

    def ingest_do_confo_anim(self, task):
        logger = logging.getLogger("kabaret.smks_studio.ingest")
        for output in task.outputs.mapped_items():
            logger.info('Waiting on task for Confo Anim')
            output.make_product_jobs.wait_current_job()
            logger.info('Starting Confo Anim.')
            output.file.do_validate_last_version()

    def get_anim_folders(self, folder):
        logger = logging.getLogger("kabaret.smks_studio.ingest")
        anim_folders = {}
        folder = folder.replace('\n', '').strip()
        if not os.path.isdir(folder):
            logger.warning("%s is not a valid folder" % folder)
            return
        basename = os.path.basename(folder)
        if basename.startswith('Act') and 'Seq' in basename:
            anim_folders[folder] = dict()
        for root, folders, files in os.walk(folder):
            for folder in folders:
                if folder.startswith('Act') and 'Seq' in folder and 'Blast' not in folder:
                    anim_folders[os.path.join(root, folder)] = dict()
        return anim_folders

    def ingest_from_ubisoft(self, source_folders, ingest_edits=True, ingest_boards=True, ingest_cameras=True,
                            ingest_previz=True, ingest_sounds=True, wait_jobs=False):
        import tempfile
        from smks_studio.utils.file import file_size

        if not isinstance(source_folders, list):
            source_folders = [source_folders]

        seq_folders = dict()
        steps = 1
        step = 0

        shots = dict()
        sequences = dict()
        sequence_ingested = dict()
        prod_tracker = self.root().project().production_tracker_client()
        jobs = []

        logger = logging.getLogger("kabaret.smks_studio.shot_ingest")

        logger.info("Search sequences\nprogress:0")

        seq_folders = {}
        for folder in source_folders:
            r = self.get_anim_folders(source_folders)
            if r:
                seq_folders = dict(seq_folders, **r)

        for seq_folder in seq_folders:
            for sub_root, sub_folders, sub_files in os.walk(seq_folder):
                seq_folders[seq_folder][sub_root] = sub_files
                steps += len(sub_files)
            step += 1

        for seq_folder, folders in seq_folders.items():
            handled = dict()
            logger.info("Ingest %s\nprogress:%d" % (os.path.basename(seq_folder), 100 * step / steps))

            edit_folder = os.path.join(seq_folder, "Edit")
            if ingest_edits and os.path.isdir(edit_folder):
                logger.info("Ingest %s XML Edit\nprogress:%d" % (os.path.basename(seq_folder), 100 * step / steps))
                timeline_file, result = self.ingest_edit(seq_folder, edit_folder, prod_tracker)
                handled[timeline_file] = [result]

            sequence = None
            cam_shots = set()
            for root, files in folders.items():
                for file in sorted(files):
                    step += 1
                    logger.info("Ingest %s\nprogress:%d" % (file, 100 * step / steps))
                    file_path = os.path.join(root, file)
                    handled[file_path] = []
                    if ingest_cameras and "camera" in root.lower():
                        handled[file_path] = [self.ingest_camera(file_path, file, shots, cam_shots)]
                    elif ingest_boards and "edit" in root.lower() and file.endswith(".mp4"):
                        handled[file_path] = self.ingest_sequence_preview(file_path, file, sequences, shots)
                    elif file.endswith(".xml"):
                        sequence = self.get_sequence_from_filename(sequences,
                                                                   os.path.basename(os.path.dirname(root)))
                        if sequence[0]:
                            try:
                                references = sequence[0].get_task("Reference S")
                            except flow.MappedNameError:
                                references = sequence[0].add_task("Reference S", ProductTask)
                            input = references.inputs.add_input_from_file(os.path.join(root, file), "Ubi_Montage",
                                                                          copy=True)
                            if file not in handled:
                                handled[file_path] = [input.path()]
                    elif ingest_sounds and file.endswith(".wav") or file.endswith(".mp3"):
                        shot = self.get_shot_from_filename(shots, file)
                        if shot:
                            if file_size(file_path) > 1000:
                                path = shot.extra_resources.copy_file_here(file_path, "ANIM_SOUNDS")
                                handled[file_path] = [path]
                            else:
                                handled[file_path] = []
                    elif ingest_previz and file.endswith(".blend"):
                        if "PVZ" in file:
                            handled[file_path] = [self.ingest_previz(file_path, file, sequences, jobs)]
            if ingest_cameras:
                for shot in cam_shots:
                    cam_task = shot.get_task("Camera")
                    if len(cam_task.inputs.mapped_names()) < 2:
                        if "Camera" not in handled:
                            handled["Camera"] = []
                        handled["Camera"].append("ERROR: missing one or more camera files for %s" % shot.name())
                        continue
                    self.build_camera(cam_task, shot, jobs)
                    jobs[-1].wait(5)

            if sequence and sequence[0]:
                seq_name = sequence[0].name().upper()
                if seq_name not in sequence_ingested:
                    sequence_ingested[seq_name] = []
                sequence_ingested[seq_name].append(handled)

        for sequence, handled_list in sequence_ingested.items():
            if not sequence or not handled_list:
                continue
            messages = []

            try:
                sequence = self.get_mapped(sequence)
            except flow.MappedNameError:
                sequence = self.add(sequence)

            try:
                ingest_task = sequence.get_task("Ingest_S")
            except flow.MappedNameError:
                continue

            sequence_id = ingest_task._prod_tracker_id.get()

            if not sequence_id:
                continue

            has_camera = False
            has_sound = False
            has_xml = False
            has_previz = False

            source_folder = os.path.dirname(source_folders[0])

            for handled in handled_list:
                for ubi_file, result in handled.items():
                    if ingest_edits or "Edit" in ubi_file and ubi_file.endswith(".xml"):
                        has_xml = True
                    if ingest_cameras or "camera" in ubi_file.lower() and ubi_file.endswith(".abc"):
                        has_camera = True
                    if ingest_sounds or "sound" in ubi_file.lower() and ubi_file.endswith(".wav"):
                        has_sound = True
                    if ingest_previz or "PVZ" in ubi_file and ubi_file.endswith(".blend"):
                        has_previz = True

                    if result:
                        handled_files = "\n\t * " + "\n\t * ".join([
                            "<span style=\"color:#ef5566\">%s</span>" % file
                            if "ERROR" in file else file
                            for file in result
                        ])
                        try:
                            rel_path = os.path.relpath(ubi_file, source_folder)
                        except ValueError:
                            rel_path = os.path.basename(source_folder)
                        messages.append(" * %s -> %s" % (rel_path, handled_files))
                    else:
                        messages.append(" * <span style=\"color:orange\">%s</span>" % ubi_file)

            if not has_previz:
                messages.append("<span style=\"color:#ef5566\">Cannot find previz</span>")
            if not has_xml:
                messages.append("<span style=\"color:#ef5566\">Cannot find timeline xml</span>")
            if not has_camera:
                messages.append("<span style=\"color:#ef5566\">Cannot find camera</span>")
            if not has_sound:
                messages.append("<span style=\"color:#ef5566\">Cannot find sounds</span>")
            errors = []
            attachments = []
            for info in handled_list:
                if '#ef5566' in info:
                    errors.append(info)
            if errors:
                error_file = os.path.join(tempfile.gettempdir(), "%s_errors.md" % sequence.name())
                with open(error_file, 'w') as fp:
                    fp.write('\n'.join(errors))

                attachments.append(error_file)

            prod_tracker.post_task_comment(
                sequence_id,
                "Ingest processed with folder %s into %s\n\nfile handled:\n\n%s" % (
                    source_folder,
                    sequence.path(),
                    '\n'.join(reversed(sorted(messages, key=lambda x: "#ef5566" in x)))
                ),
                "Supervisor review",
                attachments=attachments
            )

        logger.info("Ingest ended\nprogress: 100")
        logger.info("Ingest ended")

    def import_timeline_file(self, file, update_prod_tracker=False):
        import opentimelineio as otio

        from smks_studio.utils.time import frames_to_timecode

        tl = otio.adapters.read_from_file(file)

        prod_tracker = None
        if update_prod_tracker:
            prod_tracker = self.root().project().production_tracker_client()

        seq_id = 0
        seq_name = tl.name.lower()
        if '_seq' not in seq_name.lower():
            seq_name = os.path.basename(os.path.dirname(os.path.dirname(file)))
            if '_seq' not in seq_name.lower():
                return
        seq_name = seq_name.upper()
        film, seq_name = seq_name.split('_')[:2]
        name = '%s_%s' % (film, seq_name)
        try:
            seq = self.get_mapped(name)
        except flow.MappedNameError:
            seq = self.add(name)

        if update_prod_tracker:
            duration = tl.duration()
            timecode = frames_to_timecode(duration.value, duration.rate, milliseconds=False)
            seq_id = prod_tracker.add_shot(film, seq_name,
                                           tasks=["Shot Status", "Ingest S", "Reference S"],
                                           frame_in=0, frame_out=duration.value,
                                           duration="%02dmin %02ds %02df" % timecode[1:],
                                           frames=duration.value)
            seq.montage.last.set(duration.value)
            seq._prod_tracker_id.set(seq_id)
            # seq.update_from_prod_tracker()

        shot_count = 0
        for track in tl.video_tracks():
            for i, item in enumerate(track):
                if isinstance(item, otio.schema.Clip):
                    name = item.name.rsplit('.', 1)[0]
                    names = name.split('_')
                    act_name, seq_name = names[0], names[1]
                    shot_name = ''

                    if len(names) >= 3:
                        seq_name = '%s_%s' % (act_name, seq_name)
                        shot_name = '_'.join(names[2:])

                    try:
                        shot = self.get_mapped(name)
                    except flow.MappedNameError:
                        shot = self.add(name)

                    range = tl.range_of_child(item)
                    range = (range.start_time.value, range.end_time_inclusive().value)
                    shot.montage.first.set(range[0])
                    shot.montage.last.set(range[1])
                    if prod_tracker:
                        if not shot_name:
                            shot_name = seq_name
                            seq_name = act_name
                        duration = item.duration()
                        timecode = frames_to_timecode(duration.value, duration.rate, milliseconds=False)
                        data = dict(
                            seq_in=range[0],
                            seq_out=range[1],
                            frame_in=range[0],
                            frame_out=range[1],
                            shot_in=shot.montage.get_scene_range()[0],
                            shot_out=shot.montage.get_scene_range()[1],
                            duration="%02dmin %02ds %02df" % timecode[1:],
                            frames=duration.value
                        )
                        data["1-edit-order"] = i + 1
                        shot._prod_tracker_id.set(prod_tracker.add_shot(seq_name, shot_name, **data))
                        # shot.update_from_prod_tracker()
                        shot.touch()
                        shot_count += 1
            if prod_tracker and seq_id:
                prod_tracker.update_shot_metadata(seq_id, **{"2-shot-count": shot_count})
            self.touch()

    def get_sequence(self):
        return self._sequence
