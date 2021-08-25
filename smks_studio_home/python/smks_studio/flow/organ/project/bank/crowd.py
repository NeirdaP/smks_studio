"""
Crowd (Golaem) Module
"""

import os

import kabaret.flow as flow
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.action.maya_client_actions import MayaContext


class OpenSceneAction(ActionMirror):
    ICON = "maya"

    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.maya_edit)


class InitializeCrowdActionShortcut(ActionMirror):
    ICON = "maya"
    _crowd = flow.Parent()
    
    def __init__(self, parent, name):
        super(InitializeCrowdActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.initialize)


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


class InitCrowdSetupJob(MayaLocalJob):
    _crowd = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._crowd.scene.add_to_versioning()
        crowd_scene = self._crowd.scene.filename.get()
        for_anim_scene = self.get_for_anim_scene()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 2

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd Setup Scene.')
        utils.open_scene(for_anim_scene, maya_settings)

        worker.set_progress(2, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_scene, worker.message)
        self._crowd.scene.do_publish("Init With For Anim", False)

        self._crowd.scene.touch()
        self._crowd.touch()

    def get_maya_settings(self):
        return self._crowd.get_settings().get_maya_settings_dict()

    def get_for_anim_scene(self):
        return self._crowd.asset.shad_anim.for_anim_scene.get_valid_filename().replace('\\', '/')


class InitCrowdSetupJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdSetupJob


class CrowdMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCrowdAction)
    init_jobs = flow.Child(InitCrowdSetupJobs).ui(hidden=True)


class InitGolaemCharAction(flow.Action):

    _context = flow.Parent()
    CANCEL, OK = "Cancel", "Initialize"

    def needs_dialog(self):

        gcha_file_path = self.get_gcha_file().path().replace("\\", "/")

        return os.path.exists(gcha_file_path)

    def get_buttons(self):
        if os.path.exists(self.get_gcha_file().path().replace("\\", "/")):
            self.message.set("Golaem Character File (GCHA) already exists.\nConfirm initialization")
            return [self.CANCEL, self.OK]

        else:
            return

    def run(self, button):
        import maya.cmds as cmds
        if button == self.CANCEL:
            return
        if button == self.OK:
            gcha_file = self.get_gcha_file()
            gcha_file_path = gcha_file.path().replace("\\", "/")

            gcha_file.export_file()

            cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class OpenGolaemCharAction(flow.Action):

    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds

        gcha_file = self.get_gcha_file()
        gcha_file_path = gcha_file.path().replace("\\", "/")

        if not os.path.exists(gcha_file_path) or os.stat(gcha_file_path).st_size == 0:
            gcha_file.export_file()
            gcha_file.add_to_versioning()

        cmds.glmCharacterMaker(f=gcha_file_path)

    def get_gcha_file(self):
        return self._context.asset.for_crowd.golaem_character


class CrowdMayaContext(MayaContext):

    asset = flow.Parent(3)

    init_glm_char = flow.Child(InitGolaemCharAction)
    open_glm_char = flow.Child(OpenGolaemCharAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdSetup(AssetTask):

    ICON = "golaem"

    asset = flow.Parent(2).ui(hidden=True)
    scene = flow.Child(CrowdMayaScene)
    open_scene_shortcut = flow.Child(OpenSceneAction).ui(label="Open Scene")
    init_shortcut = flow.Child(InitializeCrowdActionShortcut)
    tools = flow.Child(CrowdMayaContext).ui(hidden=True)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.SIMU]

    def summary(self):
        return self.scene.summary()

    def on_validate(self, rvs_file):

        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        else:
            init_job = self.asset.for_crowd.for_crowd_scene.init_jobs.create_job()
            init_job.submit()

        return super(CrowdSetup, self).on_validate(rvs_file)

    def get_context_node(self):
        return self.tools


