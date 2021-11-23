import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction
from smks_studio.flow.common.action.edit_action import ExploreEditAction

from smks_studio.flow.common.file.path import FolderMixin

from smks_studio.flow.burrow.project.shot import Shots, ShotCasting, ShotTasks, ShotStatus, LayoutTask, CameraTask, \
    AnimTask, ConfoAnimTask, LightingTask, CompTask
from smks_studio.flow.burrow.project.shot import Montage
from smks_studio.flow.common.task import OpenProdTracker, UpdateFromProdTracker
from smks_studio.flow.common.task.tasks import Tasks, TasksGroupTask
from smks_studio.utils.flow_utils import ActionMirror


class RemoveThisSequenceAction(SmksAction):
    SHOW_IN_PARENT_INLINE = False

    _sequence = flow.Parent()
    _sequences = flow.Parent(2)

    confirm = flow.Param('')

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.confirm.set('')
        self.message.set('NO UNDO!, please confirm by entering "CONFIRM" in the confirm field.')
        return ['Ok', 'Cancel']

    def run(self, button):
        if button == 'Cancel':
            return self.get_result(close=True)

        if self.confirm.get() != 'CONFIRM':
            self.message.set('Please enter "CONFIRM" in the confirm field!')
            self.confirm.set('')
            return self.get_result(close=False)

        if button == 'Ok':
            seqs = self._sequences  # store it because the relation will no longer be valid after remove!
            seqs.remove(self._sequence.name())
            seqs.touch()

class SyncSequenceFromProdTracker(ActionMirror):
    """
    Mirror Action that will use synchronize function of sync shots from prod tracker
    """
    _sequence = flow.Parent()

    only_missing = flow.BoolParam(True)
    update_montage = flow.BoolParam(False)
    update_castings = flow.BoolParam(False)
    update_tasks_status = flow.BoolParam(False)
    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"

    def allow_context(self, context):
        False

    def __init__(self, parent, name):
        super(SyncSequenceFromProdTracker, self).__init__(parent, name)
        self.set_mirrored_action(self._sequence.shots._sync_from_prod_tracker)

    def _fill_ui(self, ui):
        super(SyncSequenceFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON

    def run(self, button):
        self._mirrored._sequence = self._sequence
        self._mirrored.only_missing.set(self.only_missing.get())
        self._mirrored.update_montage.set(self.update_montage.get())
        self._mirrored.update_castings.set(self.update_castings.get())
        self._mirrored.update_tasks_status.set(self.update_tasks_status.get())
        return super(SyncSequenceFromProdTracker, self).run(button)


class Sequence(TasksGroupTask):

    TYPENAME = "Sequence"
    TASK_TYPES = {
        "Layout": LayoutTask,
        "Confo_Layout": LayoutTask,
        "Camera": CameraTask,
        "Animation": AnimTask,
        "Confo_anim": ConfoAnimTask,
        "Lighting": LightingTask,
        "Compositing": CompTask
    }
    SHOT_TYPE = 'Shot'
    SHOT_SHORT_TYPE = ''
    ICON = 'sequence'
    FOLDER = ''

    # Todo: Set the proper link
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    film = flow.Parent(2).ui(hidden=True)
    sequence = flow.Param("").ui(hidden=True)
    shot = flow.Param("").ui(hidden=True)

    casting = flow.Child(ShotCasting).ui(show_filter=True)
    tasks = flow.Child(ShotTasks).ui(inline_view=True, default_height=130, expanded=True)
    shots = flow.Child(Shots).ui(expanded=True, default_height=300)

    with flow.group("Seq Actions"):
        remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)

    index = flow.Param(0).ui(hidden=True)
    montage = flow.Child(Montage)
    status = flow.Child(ShotStatus)

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenProdTracker).ui(hidden=True)
        _sync_from_prod_tracker = flow.Child(SyncSequenceFromProdTracker)

    explore = flow.Child(ExploreEditAction)

    def get_settings(self):
        return self.film.get_settings()

    def available_task_types(self):
        return self.TASK_TYPES

    def files_prefix(self):
        return '%s_%s' % (self.film.name(), self.name())

    def get_sequence_shots(self, get_sorted=True):
        shots = self.shots.mapped_items()
        if get_sorted:
            shots = sorted(shots, key=lambda shot: shot.montage.first.get())
        return shots

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        camera_task = self.get_task_of_type(CameraTask)
        return ["*%s*:CM*" % self.name(), "*%s*:*:CM*" % self.name(), "*%s*:supa_cam*" % self.name(),
                "*%s*:camera*" % self.name()]


class CreateSequenceAction(SmksAction):
    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param('SEQ0001')

    OK = 'Create'
    DEFAULT_MESSAGE = "Create a new sequence:"

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()

        buttons = super(CreateSequenceAction, self).get_buttons()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a sequence !</b></orange>")
        return buttons

    def run(self, button):
        seq_name = str(self.sequence_name.get())  # cannot use unicode in **kwargs :/
        new_seq = self._sequences.add(seq_name)
        project = self.root().project()

        self.message.set('Sequence %r created.' % (seq_name,))
        self._sequences.touch()



class Sequences(SmksMap, FolderMixin):

    ICON = 'sequence'
    project = flow.Parent()
    FOLDER = 'SHOTS'
    film = flow.Parent()

    create_sequence = flow.Child(CreateSequenceAction)

    @classmethod
    def mapped_type(cls):
        return Sequence

    def columns(self):
        return ['Name']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return

        film_departments = (UserDepartments.ANIM, UserDepartments.LIGHTING, UserDepartments.FX)
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in film_departments)

    def path_basename(self):
        return super(Sequences, self).path_basename().upper()