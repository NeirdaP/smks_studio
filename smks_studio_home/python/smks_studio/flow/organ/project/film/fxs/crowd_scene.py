"""
Crowd scene module (Golaem)
"""
import os

from kabaret import flow
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.common.jobs.local_job import RunJobAction
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs

from smks_studio.flow.common.file.golaem import GolaemLayout

from .fx_task import MayaFXScene


class InitCrowdFXSceneAction(RunJobAction):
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


class InitCrowdFXSceneJob(MayaLocalJob):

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
        settings = self._task.get_settings().fxs
        duration = settings.crowd_simu_duration.get()
        units = settings.crowd_units.get_maya_value()

        NB_STEPS = 3

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd FX Scene.')
        utils.open_new_scene(crowd_fx_scene_path, maya_settings, messager=worker.message)
        utils.set_range(1, 1+duration, messager=worker.message)

        worker.set_progress(2, NB_STEPS, 'Importing Golaem Character Files.')

        entities = []
        for char, scene, name in zip(glm_chars, shader_scenes, names):
            entities.append(golaem.create_glm_entity(gcha=char, shader_file=scene, name=name))

        utils.cmds.setAttr("crowd_manager_shape.crowdUnit", units)
        worker.set_progress(3, NB_STEPS, 'Save & Publish.')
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


class InitCrowdFXSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdFXSceneJob


class CrowdFXScene(MayaFXScene):

    initialize = flow.Child(InitCrowdFXSceneAction)
    init_jobs = flow.Child(InitCrowdFXSceneJobs).ui(hidden=True)


class InitCrowdLayoutFXSceneJob(MayaLocalJob):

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


class InitCrowdLayoutFXSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdLayoutFXSceneJob


class CrowdLayoutFX(MayaFXScene):

    layout = flow.Child(GolaemLayout)

    initialize = flow.Child(InitCrowdFXSceneAction)
    init_jobs = flow.Child(InitCrowdLayoutFXSceneJobs).ui(hidden=True)
