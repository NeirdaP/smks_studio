"""
Crowd Fx in shots
"""
import logging
import os
from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.file.golaem_cache import GolaemCacheFolder, ExportCrowdCacheJobs, ExportCrowdCacheAction
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.golaem import GolaemLayout
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.organ.task import Task
from smks_studio.flow.organ.project.bank.crowd_asset_fx_map import CrowdAssetFXMap
from smks_studio.flow.organ.project.casting import FXCasting


class InitCrowdShotFXSceneAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd FX scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd FX')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdShotFXSceneJob(MayaLocalJob):

    _task = flow.Parent(3)
    _scene = flow.Parent(2)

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

        for i in self._task.casting.mapped_items():
            gcha_path = i.asset.get().for_crowd.golaem_character.get_valid_filename().replace("\\", "/")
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
        for i in self._task.casting.mapped_items():
            if type(i.asset.get()) == Set:
                mod = i.asset.get().mod.scene.get_valid_filename().replace("\\", "/")
                if os.path.exists(mod):
                    bg_scenes.append(mod)
                else:
                    raise Warning("No mod scene found at '{}'".format(mod))
        return bg_scenes


class InitCrowdShotFXSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdShotFXSceneJob


class CrowdShotFXScene(MayaScene):

    task = flow.Parent().ui(hidden=True)
    initialize = flow.Child(InitCrowdShotFXSceneAction)
    init_jobs = flow.Child(InitCrowdShotFXSceneJobs).ui(hidden=True)

    def path_basename(self):
        return "{}{}.{}".format(self.task.shot.get_task_file_prefix(), self.task.name(), self.path_extension())


class OpenCrowdShotFXSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdShotFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class InitCrowdShotFXSceneActionShortcut(ActionMirror):
    ICON = "maya"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdShotFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdShotFXContext(MayaContext):

    task = flow.Parent().ui(hidden=True)
    export_cache = flow.Child(ExportCrowdCacheAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdShotFX(Task):
    shot = flow.Parent(4).ui(hidden=True)

    casting = flow.Child(FXCasting)
    scene = flow.Child(CrowdShotFXScene)
    init_scene = flow.Child(InitCrowdShotFXSceneActionShortcut).ui(hidden=True)
    open_scene = flow.Child(OpenCrowdShotFXSceneActionShortcut).ui(hidden=True)
    crowd_cache = flow.Child(GolaemCacheFolder)
    cache_jobs = flow.Child(ExportCrowdCacheJobs).ui(hidden=True)
    tools = flow.Child(CrowdShotFXContext)

    def __init__(self, parent, name):
        super(CrowdShotFX, self).__init__(parent, name)
        if len(self.casting.mapped_names()) == 0:
            try:
                self.casting.add_casting(self.get_shot().casting)
            except AttributeError as e:
                logging.getLogger("kabaret.smks_studio.fx").debug("%r has no casting (%s)" % (self.get_shot(), e))

    def get_shot(self):
        return self.shot

    def get_casting(self):
        return self.casting

    def get_context_node(self):
        return self.tools


class CrowdShotFXMap(CrowdAssetFXMap):

    @classmethod
    def mapped_type(cls):
        return CrowdShotFX


class InitCrowdLayoutFXSceneJob(MayaLocalJob):

    _task = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._task.scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem

        scene = self._task.scene
        scene.add_to_versioning()

        maya_settings = self.get_maya_settings()
        crowd_fx_scene_path = scene.path().replace('\\', '/')

        settings = self._task.get_settings().fxs
        duration = settings.crowd_simu_duration.get()
        units = settings.crowd_units.get_maya_value()

        NB_STEPS = 3

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd FX Scene.')
        utils.open_new_scene(crowd_fx_scene_path, maya_settings, messager=worker.message)
        utils.ensure_golaem_loaded()

        # ...

        worker.set_progress(3, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_fx_scene_path, worker.message)
        scene.do_publish("Initialized", False)

        self._task.scene.touch()
        self._task.touch()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()

    def get_glm_infos(self):
        glm_chars = []
        shader_scenes = []
        asset_names = []

        for i in self._task.casting.mapped_items():
            gcha_path = i.asset.get().for_crowd.golaem_character.get_valid_filename().replace("\\", "/")
            shader_scene = i.asset.get().mod.scene.get_valid_filename().replace("\\", "/")
            asset_name = i.asset.get().name()

            if os.path.exists(gcha_path):
                glm_chars.append(gcha_path)
                shader_scenes.append(shader_scene)
                asset_names.append(asset_name)

        return glm_chars, shader_scenes, asset_names


class InitCrowdLayoutFXSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdLayoutFXSceneJob


class CrowdLayoutFXScene(CrowdShotFXScene):
    pass


class OpenCacheLibrary(SmksAction):

    _layout_group = flow.Parent(2)

    def run(self, button):
        import tempfile
        import glob
        from smks_studio.flow.common.dcc_scripts.maya import utils

        utils.ensure_golaem_loaded()

        try:
            from glm.simCacheLib import simCacheLibWindowMayaWrapper
            from glm.simCacheLib import simCacheLibWindow
            from glm.simCacheLib import simCacheLib
            from glm import qtUtils as qtutils
        except ImportError:
            logging.getLogger("kabaret.smks_studio.maya").error("Cannot import Golaem utils ! Please check if "
                                                                "Golaem is correctly loaded")

        print(simCacheLib.__file__)

        window = simCacheLibWindow.SimCacheLibWindow(simCacheLibWindowMayaWrapper.SimCacheLibWindowMayaWrapper())
        window.show()

        lib_file = tempfile.NamedTemporaryFile(suffix=".gscb", delete=False).name.replace('\\', '/')

        cache_lib = simCacheLib.SimCacheLib()
        errors = []
        for cache in self._layout_group.get_crowd_caches():
            print(cache)
            cache_folder_path = cache.get_direct_read_path()
            cache_files = glob.glob(os.path.join(cache_folder_path, "*.gscb"))
            for cache_file in cache_files:
                try:
                    cache_lib.importLibFile(cache_file)
                except Exception as error:
                    errors.append((cache_file, error))
        cache_lib.writeLibFile(lib_file)
        window.openInNewTab(lib_file)


class CrowdLayoutTool(MayaContext):
    open_cache_library = flow.Child(OpenCacheLibrary)


class OpenLayoutSceneShortcut(ActionMirror):
    _layout = flow.Parent()

    def __init__(self, parent, name):
        super(OpenLayoutSceneShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._layout.scene.maya_edit)


class CrowdLayoutFX(SmksObject, FolderMixin):

    ICON = 'golaem'

    shot = flow.Parent(3).ui(hidden=True)

    open = flow.Child(OpenLayoutSceneShortcut)

    _layout_tool = flow.Child(CrowdLayoutTool)

    scene = flow.Child(CrowdLayoutFXScene)
    layout = flow.Child(GolaemLayout)

    initialize = flow.Child(InitCrowdShotFXSceneAction)
    init_jobs = flow.Child(InitCrowdLayoutFXSceneJobs).ui(hidden=True)

    def get_crowd_caches(self):
        caches = self._mng.parent.get_crowd_caches()
        for item in self.shot.casting.mapped_items():
            caches += item.asset.get().get_crowd_caches()
        return caches

    def get_settings(self):
        return self.shot.get_settings()

    def get_context_node(self):
        return self._layout_tool
