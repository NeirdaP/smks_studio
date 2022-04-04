"""
Crowd Setup (Golaem) Module
"""

import os

import kabaret.flow as flow
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.organ.project.shared.crowd import CrowdSetupContext

from smks_studio.flow.common.file.golaem import GolaemChar, GolaemMod, GolaemMotionMapping

from . for_crowd import ForCrowd


class OpenSceneAction(ActionMirror):
    """
    Open scene button shortcut, to open a scene it from the task
    """
    ICON = "maya"

    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.maya_edit)


class InitializeCrowdActionShortcut(ActionMirror):
    """
    Initialize button shortcut, to initialize a scene from the task
    """
    ICON = "maya"
    _crowd = flow.Parent()
    
    def __init__(self, parent, name):
        super(InitializeCrowdActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.initialize)


class InitializeCrowdSetupAction(RunJobAction):
    """
    Button to initialize Crowd Setup scene
    """
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Setup scene already exists.\nInitialize anyway?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Setup')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdSetupJob(MayaLocalJob):
    """
    Job that initialize Crowd Setup scene
    Import in reference the crowd anim scene of the asset
    """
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
        utils.open_new_scene(crowd_scene, maya_settings)
        utils.add_reference(for_anim_scene, namespace=":")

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
    """
    Initialize Crowd Setup Jobs
    """

    @classmethod
    def mapped_type(cls):
        return InitCrowdSetupJob


class CrowdSetupMayaScene(MayaTaskScene):
    """
    Crowd Setup Scene
    Imports in reference For Anim scene when initialized
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-setup?authuser=3"
    initialize = flow.Child(InitializeCrowdSetupAction)  # type: InitializeCrowdSetupAction
    init_jobs = flow.Child(InitCrowdSetupJobs).ui(hidden=True)


class CrowdSetup(AssetTask):
    """
    Crowd Setup Task
    Containing:
    - Crowd Setup scene
    - Golaem Character (gcha)
    - Golaem Model (gcg)
    - Golaem Motion Mapping (gmm)
    - For Crowd scene
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-setup?authuser=3"
    ICON = "crowd_setup"

    asset = flow.Parent(2).ui(hidden=True)
    scene = flow.Child(CrowdSetupMayaScene)  # type: CrowdSetupMayaScene
    for_crowd = flow.Child(ForCrowd)  # type: ForCrowd
    with flow.group("Golaem Files"):
        golaem_character = flow.Child(GolaemChar)  # type: GolaemChar
        golaem_model = flow.Child(GolaemMod)  # type: GolaemMod
        golaem_mapping = flow.Child(GolaemMotionMapping)  # type: GolaemMotionMapping

    open_scene_shortcut = flow.Child(OpenSceneAction).ui(label="Open Scene")
    init_shortcut = flow.Child(InitializeCrowdActionShortcut)  # type: InitializeCrowdActionShortcut
    tools = flow.Child(CrowdSetupContext).ui(hidden=True)

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.SIMU]

    def _fill_ui(self, ui):
        from smks_studio.flow.organ.project.bank.asset import Char
        ui["hidden"] = type(self.asset) is not Char

    def summary(self):
        return self.scene.summary()

    def get_context_node(self):
        return self.tools

    def get_gcha(self):
        """
        Gets the Golaem Character of the asset
        :return: Golaem Character (flow.common.file.golaem.GolaemChar)
        """
        return self.golaem_character

    def get_gcg(self):
        """
        Gets the Golaem Model of the asset
        :return: Golaem Model (flow.common.file.golaem.GolaemMod)
        """
        return self.golaem_model

    def get_gmm(self):
        """
        Gets the Golaem Motion mapping of the asset
        :return: Golaem Motion mapping (flow.common.file.golaem.GolaemMotionMapping)
        """
        return self.golaem_mapping

    def get_valid_for_crowd_scene(self):
        """
        Gets For Crowd valid file path of the asset
        :return: For Crowd valid file path (str)
        """
        return self.for_crowd.scene.get_valid_filename()

    def on_validate(self, rvs_file):
        super(CrowdSetup, self).on_validate(rvs_file)

        if rvs_file is self.scene:

            # create for crowd scene
            init_job = self.for_crowd.scene.init_jobs.create_job(force=True)
            init_job.submit()

            # validate golaem character file (gcha)
            gcha = self.get_gcha()
            if gcha.can_publish()[0]:
                gcha.do_publish("Published from Crowd Setup Validation", True)
            else:
                gcha.do_validate_last_version()
            gcha.touch()

            # validate golaem model file (gcg)
            gcg = self.get_gcg()
            if gcg.can_publish()[0]:
                gcg.do_publish("Published from Crowd Setup Validation", True)
            else:
                gcg.do_validate_last_version()
            gcg.touch()

            # validate golaem motion mapping (gmm)

            gmm = self.get_gmm()
            if gmm.can_publish()[0]:
                gmm.do_publish("Published from Crowd Setup Validation", True)
            else:
                gmm.do_validate_last_version()
            gmm.touch()

            self.touch()



