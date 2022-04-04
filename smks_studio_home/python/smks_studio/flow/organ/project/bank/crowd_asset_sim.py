"""
Crowd FX module (Golaem)
"""
import os

from kabaret import flow
from smks_studio.utils.flow_utils import ActionMirror

from smks_kabaret.flow import SmksObject
from smks_studio.flow.common.file.golaem_cache import ExportCrowdCacheJobs, GolaemCacheFolder, ExportCrowdCacheAction
from smks_studio.flow.common.file.golaem import GolaemLayout
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.organ.project.casting import Casting
from smks_studio.flow.organ.project.shared.crowd import CrowdSimulationContext

from smks_studio.flow.organ.task import Task


class InitCrowdAssetSimSceneAction(RunJobAction):
    ICON = 'init-file'
    scene = flow.Parent().ui(hidden=True)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self.scene.path()):
            self.message.set('Crowd FX scene already exists.\nInitialize anyway?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd FX')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self.scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdAssetSimSceneJob(MayaLocalJob):

    _task = flow.Parent(3)
    scene = flow.Parent(2).ui(hidden=True)

    def get_environment_namespace(self):
        return "Maya", self.scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        self._task.scene.add_to_versioning()

        utils.ensure_golaem_loaded()
        maya_settings = self.get_maya_settings()
        crowd_fx_scene_path = self.get_for_crowd_fx_scene_path()

        glm_chars, shader_scenes, names = self.get_glm_infos()
        mod_path = self._task.asset.mod.scene.get_valid_filename()
        settings = self._task.get_settings().fxs
        duration = settings.crowd_simu_duration.get()
        units = settings.crowd_units.get_maya_value()

        NB_STEPS = 4

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd FX Scene.')
        utils.open_new_scene(crowd_fx_scene_path, maya_settings)
        utils.set_range(1, 1+duration, messager=worker.message)

        worker.set_progress(2, NB_STEPS, 'Importing Golaem Character Files.')

        for char, scene, name in zip(glm_chars, shader_scenes, names):
            golaem.create_glm_entity(gcha=char, shader_file=scene, name=name)
        utils.cmds.setAttr("{}.crowdUnit".format(golaem.get_crowd_manager()), units)

        worker.set_progress(3, NB_STEPS, 'Importing Background.')
        utils.add_reference(mod_path)

        worker.set_progress(4, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_fx_scene_path, worker.message)
        self._task.scene.do_publish("Initialized", False)

        self._task.scene.touch()
        self._task.touch()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()

    def get_for_crowd_fx_scene_path(self):
        return self.scene.path().replace('\\', '/')

    def get_glm_infos(self):
        glm_chars = []
        shader_scenes = []
        asset_names = []

        for i in self._task.casting.mapped_items():
            gcha_path = i.asset.get().crowd.get_valid_gcha_path()
            shader_scene = i.asset.get().mod.scene.get_valid_filename().replace("\\", "/")
            asset_name = i.asset.get().name()

            if os.path.exists(gcha_path):
                glm_chars.append(gcha_path)
                shader_scenes.append(shader_scene)
                asset_names.append(asset_name)

        return glm_chars, shader_scenes, asset_names


class InitCrowdAssetSimSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdAssetSimSceneJob


class CrowdAssetSimScene(MayaScene):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    asset = flow.Parent(4).ui(hidden=True)
    map = flow.Parent(2).ui(hidden=True)
    task = flow.Parent().ui(hidden=True)
    initialize = flow.Child(InitCrowdAssetSimSceneAction)  # type: InitCrowdAssetSimSceneAction
    init_jobs = flow.Child(InitCrowdAssetSimSceneJobs).ui(hidden=True)

    def path_basename(self):
        return "{}-{}.{}".format(self.asset.name(), self.task.name(), self.path_extension())


class OpenCrowdAssetSimSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdAssetSimSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class InitCrowdAssetSimSceneActionShortcut(ActionMirror):
    ICON = "maya"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdAssetSimSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdAssetSimContext(MayaContext):

    """
    Tools for Crowd Simulations in Assets
    """
    task = flow.Parent().ui(hidden=True)
    export_cache = flow.Child(ExportCrowdCacheAction)  # type: ExportCrowdCacheAction

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdAssetSim(Task):

    """
    Used to create a Crowd Simulation in a Set asset
    Contains the golaem cache and layout of the simulation.
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    ICON = "crowd"

    assets = flow.Parent(4).ui(hidden=True)
    asset = flow.Parent(3).ui(hidden=True)
    casting = flow.Child(Casting)  # type: Casting
    scene = flow.Child(CrowdAssetSimScene)  # type: CrowdAssetSimScene
    init_scene = flow.Child(InitCrowdAssetSimSceneActionShortcut).ui(hidden=True)
    open_scene = flow.Child(OpenCrowdAssetSimSceneActionShortcut).ui(hidden=True)
    crowd_cache = flow.Child(GolaemCacheFolder)  # type: GolaemCacheFolder
    crowd_layout = flow.Child(GolaemLayout)  # type: GolaemLayout
    cache_jobs = flow.Child(ExportCrowdCacheJobs).ui(hidden=True)
    maya_tools = flow.Child(CrowdSimulationContext).ui(hidden=True)

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        super(CrowdAssetSim, self).on_validate(rvs_file)

        if rvs_file == self.scene:

            # Validate layout file
            if self.crowd_layout.can_publish()[0]:
                self.crowd_layout.do_publish("Published from Crowd Simulation validation", True)
            else:
                self.crowd_layout.do_validate_last_version()
            self.crowd_layout.touch()

            # Validate cache folder
            self.crowd_cache.do_validate_last_version()
            self.crowd_cache.touch()

            self.touch()

    def summary(self):
        return self.scene.summary()

    def type(self):
        return "Crowd Simulation"

    def get_asset(self):
        return self.asset



