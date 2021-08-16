"""
Crowd (Golaem) Module
"""

import os

import kabaret.flow as flow
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob


class InitializeCrowdAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd From')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        print(self._scene.init_jobs)
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass
    """
    def run(self, button):
        if button == self.CANCEL:
            return

        if os.path.exists(self._scene.path()) and button != self.OK_FORCE:
            return

        else:
            super(InitializeCrowdAction, self).run(button)
    """

class InitCrowdSetupJob(MayaLocalJob):
    _crowd = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):
        print("SAUCISSE")
        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._crowd.scene.add_to_versioning()
        crowd_scene = self._crowd.scene.filename.get()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 2

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing CFX Setup Scene.')
        utils.open_new_scene(crowd_scene, maya_settings)
        worker.set_progress(2, NB_STEPS, 'Save & Publish.')
        utils.save_scene()
        self._crowd.scene.do_publish("Init With Mod Ref", False)

        self._crowd.scene.touch()
        self._crowd.touch()

    def get_maya_settings(self):
        return self._crowd.get_settings().get_maya_settings_dict()


class InitCrowdSetupJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdSetupJob


class CrowdMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCrowdAction)
    init_jobs = flow.Child(InitCrowdSetupJobs).ui(hidden=True)


class CrowdSetup(AssetTask):

    ICON = "golaem"

    asset = flow.Parent(2).ui(hidden=True)
    #initialize = flow.Child(InitializeCrowdAction)
    scene = flow.Child(CrowdMayaScene)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.SIMU]

    def summary(self):
        return self.scene.summary()
