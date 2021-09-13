"""
Crowd anim module
"""
import os

from kabaret import flow
from smks_kabaret.flow import SmksMap, SmksAction
from smks_studio.flow.organ.project.bank.asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.golaem import GolaemMotion
from smks_studio.flow.common.file.path import FolderMixin
from smks_kabaret.flow import SmksDynamicMap


class InitializeCrowdAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitializeCrowdAnimAction(RunJobAction):
    ICON = 'init-file'
    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Anim scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Anim')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdAnimJob(MayaLocalJob):
    _task = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._task.scene.add_to_versioning()
        crowd_anim_scene = self._scene.filename.get()
        for_crowd_scene = self.get_for_crowd_scene()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 2

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd Anim Scene.')
        utils.open_new_scene(crowd_anim_scene, maya_settings)
        utils.add_reference(for_crowd_scene)

        worker.set_progress(2, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_anim_scene, worker.message)
        self._task.scene.do_publish("Init With For Crowd", False)

        self._task.scene.touch()
        self._task.touch()

    def get_for_crowd_scene(self):
        return self._task.asset.for_crowd.for_crowd_scene.get_valid_filename().replace('\\', '/')

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitCrowdAnimJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdAnimJob


class CrowdAnimMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCrowdAnimAction)
    init_jobs = flow.Child(InitCrowdAnimJobs).ui(hidden=True)


class AddMotionAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    motion_name = flow.SessionParam("")
    start_frame = flow.IntParam(1)
    end_frame = flow.IntParam(100)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.motion_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddMotionAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.motion_name.get())
        self._map.get_mapped(self.motion_name.get()).set_start_frame(self.start_frame.get())
        self._map.get_mapped(self.motion_name.get()).set_end_frame(self.end_frame.get())
        self._map.touch()


class GolaemMotionGroup(SmksMap, FolderMixin):
    ICON = "golaem_black"

    add_motion = flow.Child(AddMotionAction)

    @classmethod
    def mapped_type(cls):
        return GolaemMotion

    def columns(self):
        return ["Name", "Type", "Start Frame", "End Frame", "Summary"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.file_type()
        row["Start Frame"] = item.get_start_frame()
        row["End Frame"] = item.get_end_frame()
        row["Summary"] = item.summary()


class GolaemMotionDynamicGroup(SmksDynamicMap):
    ICON = "golaem_black"
    _context = flow.Parent(2)

    def mapped_names(self, page_num=0, page_size=None):
        return self._context.task.golaem_motions.mapped_names(page_num=page_num, page_size=page_size)

    def get_mapped(self, name):
        return self._context.task.golaem_motions.get_mapped(name)


class OpenMotionManagerAction(flow.Action):
    ICON = "anim"
    _context = flow.Parent()
    motions = flow.Child(GolaemMotionDynamicGroup).ui(expanded=True)

    def get_buttons(self):
        return None

    def needs_dialog(self):
        return True

    def allow_context(self, context):
        return True

    def run(self, button):
        pass

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class CrowdAnimMayaContext(MayaContext):
    task = flow.Parent().ui(hidden=True)
    motion_manager = flow.Child(OpenMotionManagerAction)


class InitializeCrowdAnimShortcut(ActionMirror):
    ICON = "maya"
    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeCrowdAnimShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.initialize)


class OpenSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.maya_edit)


class CrowdAnim(AssetTask):

    ICON = "anim"

    asset = flow.Parent(1).ui(hidden=True)
    scene = flow.Child(CrowdAnimMayaScene)
    open_scene_shortcut = flow.Child(OpenSceneActionShortcut).ui(label="Open Scene")
    init_shortcut = flow.Child(InitializeCrowdAnimShortcut)
    tools = flow.Child(CrowdAnimMayaContext).ui(hidden=True)
    golaem_motions = flow.Child(GolaemMotionGroup)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.ANIM]

    def summary(self):
        return self.scene.summary()
    """
    def on_validate(self, rvs_file):

        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        else:
            init_job = self.asset.for_crowd.for_crowd_scene.init_jobs.create_job()
            init_job.submit()

        return super(CrowdAnim, self).on_validate(rvs_file)
    """
    def get_context_node(self):
        return self.tools





