import os
from kabaret import flow
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, MayaLocalJob, RunJobAction
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.organ.project.shared.crowd import CrowdContext
from smks_studio.flow.organ.task import Task
from . crowd_polish import CrowdPolishScene


class InitCrowdForLightingSceneAction(RunJobAction):
    ICON = 'init-file'
    scene = flow.Parent().ui(hidden=True)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self.scene.path()):
            self.message.set('Crowd For Lighting scene already exists.\nInitialize anyway?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize For Lighting')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self.scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdForLightingSceneShortcut(ActionMirror):
    ICON = "init-file"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdForLightingSceneShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class InitCrowdForLightingSceneJob(MayaLocalJob):
    _task = flow.Parent(3)
    scene = flow.Parent(2).ui(hidden=True)

    def get_environment_namespace(self):
        return "Maya", self.scene.get_environment_namespace()

    def run_job(self, worker):

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem

        self._task.scene.add_to_versioning()
        crowd_for_lighting_path = self.get_crowd_for_lighting_path()
        crowd_polish_path = self.get_crowd_polish_path()

        NB_STEPS = 6
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, "Initializing Crowd For Lighting scene.")
        utils.open_new_scene(crowd_for_lighting_path, self.get_maya_settings(), messager=worker.message)

        worker.set_progress(2, NB_STEPS, "Importing Crowd Polish.")
        utils.import_file(crowd_polish_path, namespace=":", messager=worker.message)

        worker.set_progress(3, NB_STEPS, "Removing references.")
        utils.remove_all_references(messager=worker.message)

        # replace paths with VALID paths

        for cache_proxy in utils.cmds.ls(type="SimulationCacheProxy"):

            # cache
            cache_dir_plug = "{}.inputCacheDir".format(cache_proxy)
            cache_path = utils.cmds.getAttr(cache_dir_plug)
            valid_cache_path = self.get_valid_path(cache_path)
            utils.cmds.setAttr(cache_dir_plug, valid_cache_path, type="string")

            # layout
            layout_path_plug = "{}.layoutFiles[0].path".format(cache_proxy)
            layout_lock_plug = "{}.layoutFiles[0].locked".format(cache_proxy)
            layout_path = utils.cmds.getAttr(layout_path_plug)
            valid_layout_path = self.get_valid_path(layout_path)
            utils.cmds.setAttr(layout_path_plug, valid_layout_path, type="string")

            # lock layout
            utils.cmds.setAttr(layout_lock_plug, True)

        worker.set_progress(4, NB_STEPS, "Saving scene.")
        utils.save_scene(crowd_for_lighting_path, messager=worker.message)

        worker.set_progress(5, NB_STEPS, "Publish")
        self.scene.do_publish("Initialized", True)
        self.scene.touch()
        self._task.touch()

        worker.set_progress(6, NB_STEPS, "Done")

    @staticmethod
    def get_valid_path(path):
        """
        Gets the valid version of the file/folder given
        :param path: str, work path
        :return: str, valid path, (VALID=)
        """
        if "VALID=" in path:
            return path

        path = path.replace("\\", "/")
        file_name = path.split("/")[-1]
        valid_file_name = "VALID={}".format(file_name)
        valid_file_path = "{}/{}".format("/".join(path.split("/")[:-1]), valid_file_name)

        return valid_file_path

    def get_crowd_for_lighting_path(self):
        return self.scene.path().replace("\\", "/")

    def get_crowd_polish_path(self):
        return self._task.shot.crowd.crowd_polish.scene.path().replace("\\", "/")

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitCrowdForLightingSceneJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdForLightingSceneJob


class CrowdForLightingScene(CrowdPolishScene):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    shot = flow.Parent(3)
    initialize = flow.Child(InitCrowdForLightingSceneAction)  # type: InitCrowdForLightingSceneAction
    init_jobs = flow.Child(InitCrowdForLightingSceneJobs).ui(hidden=True)


class OpenCrowdForLightingSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdForLightingSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class CrowdForLightingContext(CrowdContext):
    pass


class CrowdForLighting(Task):
    """
    Cleaned version of the Crowd Polish (like the for_anim for the setup)
    It will remove the cameras and bakes imported in the Crowd Polish, to only keep the Crowd Caches in the scene.
    Scene that will be imported in the lighting of the shot
    """
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd/crowd-simulation?authuser=1"
    ICON = 'crowd_for_lighting'

    shot = flow.Parent(2).ui(hidden=True)

    initialize = flow.Child(InitCrowdForLightingSceneShortcut)  # type: InitCrowdForLightingSceneShortcut
    open = flow.Child(OpenCrowdForLightingSceneActionShortcut)  # type: OpenCrowdForLightingSceneActionShortcut
    scene = flow.Child(CrowdForLightingScene)  # type: CrowdForLightingScene

    _tools = flow.Child(CrowdForLightingContext)  # type: CrowdForLightingContext

    def get_settings(self):
        return self.shot.get_settings()

    def get_context_node(self):
        return self._tools

    def summary(self):
        return self.scene.summary()
