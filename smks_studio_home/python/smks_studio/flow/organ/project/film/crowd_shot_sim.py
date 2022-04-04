"""
Crowd Fx in shots
"""
import logging
import os
from kabaret import flow

from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.file.golaem_cache import GolaemCacheFolder, ExportCrowdCacheJobs, ExportCrowdCacheAction
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.golaem import GolaemLayout
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.organ.task import Task
from smks_studio.flow.organ.project.bank.crowd_asset_sim_map import CrowdAssetSimMap
from smks_studio.flow.organ.project.casting import FXCasting
from smks_studio.flow.organ.project.shared.crowd import CrowdSimulationContext


class InitCrowdShotSimSceneAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    validate = flow.BoolParam(True)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Simulation scene already exists.\nInitialize anyway?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Simulation')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        job.validate.set(self.validate.get())


class InitCrowdShotSimSceneJob(MayaLocalJob):

    _task = flow.Parent(3)
    _scene = flow.Parent(2)
    validate = flow.BoolParam()

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        self._task.scene.add_to_versioning()

        maya_settings = self.get_maya_settings()
        crowd_fx_scene_path = self.get_for_crowd_fx_scene_path()

        glm_chars, shader_scenes, names = self.get_glm_infos()
        bg_mods = self.get_background_mods()

        NB_STEPS = 4

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd FX Scene.')
        utils.open_new_scene(crowd_fx_scene_path, maya_settings)

        worker.set_progress(2, NB_STEPS, 'Importing Golaem Character Files.')

        for char, scene, name in zip(glm_chars, shader_scenes, names):
            golaem.create_glm_entity(gcha=char, shader_file=scene, name=name)

        worker.set_progress(3, NB_STEPS, 'Importing Background.')
        for bg in bg_mods:
            utils.add_reference(bg)

        worker.set_progress(4, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_fx_scene_path, worker.message)
        self._task.scene.do_publish("Initialized", False)

        self._task.scene.touch()
        self._task.touch()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()

    def get_for_crowd_fx_scene_path(self):
        return self._scene.path().replace('\\', '/')

    def get_glm_infos(self):
        glm_chars = []
        shader_scenes = []
        asset_names = []

        for i in self._task.get_casting().mapped_items():
            gcha_path = i.asset.get().crowd.get_valid_gcha_path()
            shader_scene = i.asset.get().mod.scene.get_valid_filename().replace("\\", "/")
            asset_name = i.asset.get().name()

            if os.path.exists(gcha_path):
                glm_chars.append(gcha_path)
                shader_scenes.append(shader_scene)
                asset_names.append(asset_name)

        return glm_chars, shader_scenes, asset_names

    def get_background_mods(self):
        from smks_studio.flow.organ.project.bank.asset import Set
        bg_scenes = []
        for i in self._task.get_casting().mapped_items():
            if type(i.asset.get()) == Set:
                mod = i.asset.get().mod.scene.get_valid_filename().replace("\\", "/")
                if os.path.exists(mod):
                    bg_scenes.append(mod)
                else:
                    logging.getLogger("kabaret.smks_studio").warning("No mod scene found at '{}'".format(mod))
        return bg_scenes


class InitCrowdShotSimSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdShotSimSceneJob


class CrowdShotSimScene(MayaScene):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    task = flow.Parent().ui(hidden=True)
    initialize = flow.Child(InitCrowdShotSimSceneAction)  # type: InitCrowdShotSimSceneAction
    init_jobs = flow.Child(InitCrowdShotSimSceneJobs).ui(hidden=True)

    def path_basename(self):
        return "{}{}.{}".format(self.task.shot.get_task_file_prefix(), self.task.name(), self.path_extension())


class OpenCrowdShotSimSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdShotSimSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class InitCrowdShotSimSceneActionShortcut(ActionMirror):
    ICON = "maya"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdShotSimSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdShotSimContext(MayaContext):

    task = flow.Parent().ui(hidden=True)
    export_cache = flow.Child(ExportCrowdCacheAction)  # type: ExportCrowdCacheAction

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdShotSim(Task):
    """
    Used to create a Crowd Simulation in a Shot
    Contains the golaem cache and layout of the simulation.
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=3"
    ICON = "crowd"
    shot = flow.Parent(3).ui(hidden=True)

    casting = flow.Child(FXCasting)  # type: FXCasting
    scene = flow.Child(CrowdShotSimScene)  # type: CrowdShotSimScene
    init_scene = flow.Child(InitCrowdShotSimSceneActionShortcut).ui(hidden=True)
    open_scene = flow.Child(OpenCrowdShotSimSceneActionShortcut).ui(hidden=True)
    crowd_cache = flow.Child(GolaemCacheFolder)  # type: GolaemCacheFolder
    crowd_layout = flow.Child(GolaemLayout)  # type: GolaemLayout
    cache_jobs = flow.Child(ExportCrowdCacheJobs).ui(hidden=True)
    tools = flow.Child(CrowdSimulationContext).ui(hidden=True)

    def __init__(self, parent, name):
        super(CrowdShotSim, self).__init__(parent, name)
        if len(self.casting.mapped_names()) == 0:
            try:
                self.casting.add_casting(self.get_shot().casting)
            except AttributeError as e:
                logging.getLogger("kabaret.smks_studio.fx").debug("%r has no casting (%s)" % (self.get_shot(), e))

    def get_shot(self):
        return self.shot

    def get_asset(self):
        """
        Used by Layout files in shots for correct naming
        named get_asset to be compatible with CrowdAssetSim
        :return: Shot
        """
        return self.shot

    def get_casting(self):
        return self.casting

    def get_context_node(self):
        return self.tools

    def type(self):
        return "Crowd Simulation"

    def on_validate(self, rvs_file):
        super(CrowdShotSim, self).on_validate(rvs_file)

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


class CrowdShotSimMap(CrowdAssetSimMap):
    """
    Map that contains the Crowd Simulations of the Shot
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=3"
    @classmethod
    def mapped_type(cls):
        return CrowdShotSim

    def _fill_ui(self, ui):
        pass


class ShotGolaemLayout(GolaemLayout):

    """
    Golaem Layout file used in Shot Simualtions
    """
    # The origin attribute is to track where the layout originally comes from when copying them in shots
    # it is used in the list of layouts in the CrowdPolish task, in a column named "Origin"
    # if _origin is None, it will return the name of the shot, you can set the origin with set_origin().
    _origin = flow.Param(None)
    _parent = flow.Parent()

    def path_basename(self):
        ext = self.path_extension()

        return "{}_golaem_layout.{}".format(self.name(), ext)

    def set_origin(self, origin):
        """
        Sets the origin of the layout,
        Used when copying layouts in shot, to have a visual display where they come from.
        :param origin: str, name of the asset or shot where the layout comes from
        """
        self._origin.set(origin)

    def get_origin(self):
        """
        Gets the origin of the layout
        :return: str or None, origin of the layout
        """
        return self._origin.get()


