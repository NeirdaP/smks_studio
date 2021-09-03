"""
Crowd FX module (Golaem)
"""
import os
import tempfile
import shutil

from kabaret import flow
from smks_kabaret.flow import SmksMap, SmksAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


from .fx_task import FXTask
from .crowd_scene import CrowdFXScene


class OpenCrowdFXSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class InitCrowdFXSceneActionShortcut(ActionMirror):
    ICON = "maya"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdFXContext(MayaContext):

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class ExportCrowdCacheAction(RunJobAction):
    ICON = 'add'
    _cache_folder = flow.Parent()
    _task = flow.Parent(2)
    CANCEL, OK = 'Cancel', 'Export'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if os.path.exists(self._cache_folder.path()):
            self.message.set("Crowd Cache already exists. \nExport anyway?")
            return [self.CANCEL, self.OK]
        self.message.set("Export Crowd Cache")
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._task.cache_jobs

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button == self.CANCEL:
            return

        jobs = self._get_jobs(button)
        if isinstance(jobs, SingleRunningJobs):
            if jobs.locked() and not jobs.ALLOW_MULTIPLE_RUNNING:
                if self.force.get():
                    self._get_jobs(button).unlock(1)
                else:
                    if not self._confirmed:
                        self._confirmed = True
                        self.message.set("<font color='orange'><b>WARNING:</b> a job is already running</font>"
                                         "<br/> if you know what you are doing, confirm submission:")
                        return self.get_result(close=False)
                    else:
                        self._get_jobs(button).unlock(6)
        job = self._get_jobs(button).create_job(show_console=self.show_console.get())
        self._configure_job(job, button)
        job.submit()
        self._get_jobs(button).touch()
        print("OOOOOOOOOOOOOOOOOOOOOOOOOOOOO")
        print("UUUUUUUUUUUUUUUUUUUUUUUUUU")
        print(self._task.cache_jobs.running_job)

        try:
            print("AAAAAAAAAAAAAAAAAAAAAAAAAAAA")
            print(self._cache_folder.get_temp_cache_folder())
            print(self.get_cache_folder())

            shutil.copytree(self._cache_folder.get_temp_cache_folder(), self.get_cache_folder(), dirs_exist_ok=True)
            shutil.rmtree(self.get_temp_cache_folder())
        except Exception as e:
            print("Errors occured while copying files: \n{}".format(e))

    def get_temp_cache_folder(self):
        return self._cache_folder.get_temp_cache_folder()

    def get_cache_folder(self):
        return self._cache_folder.path().replace("\\", "/")


class ExportCrowdCacheJob(MayaLocalJob):

    _task = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._task.scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        crowd_fx_scene = self.get_crowd_fx_scene()
        crowd_cache_folder = self._task.crowd_cache
        maya_settings = self.get_maya_settings()

        crowd_cache_folder.add_to_versioning()
        crowd_cache_folder.create_new_version("", True, message="Crowd Cache Export")
        worker.set_log_filename(self.get_log_filename())

        NB_STEPS = 4

        worker.set_progress(1, NB_STEPS, 'Open crowd FX scene')
        utils.open_scene(crowd_fx_scene, maya_settings, worker.message)

        worker.set_progress(2, NB_STEPS, 'Exporting cache files')
        self._task.crowd_cache.export_files()

        worker.set_progress(3, NB_STEPS, 'Triggering Validation Pipeline.')
        crowd_cache_folder.do_validate_last_version()
        crowd_cache_folder.touch()
        self._task.touch()

        worker.set_progress(4, NB_STEPS, 'Done')

    def get_crowd_fx_scene(self):
        return self._task.scene.get_valid_filename().replace('\\', '/')

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class ExportCrowdCacheJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return ExportCrowdCacheJob


class GolaemCacheFolder(Folder):
    crowd_task = flow.Parent()
    export_crowd_cache = flow.Child(ExportCrowdCacheAction)

    def export_files(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        start_frame = int(utils.cmds.playbackOptions(q=True, min=True))
        end_frame = int(utils.cmds.playbackOptions(q=True, max=True))
        crowd_field_nodes = golaem.get_crowd_field_nodes()

        if crowd_field_nodes:
            temp_cache_folder = self.get_temp_cache_folder()
            for crowd_field_node in crowd_field_nodes:
                utils.ensure_golaem_loaded()
                utils.cmds.glmBatchCrowdSimulationExporter(startFrame=start_frame,
                                                           endFrame=end_frame,
                                                           crowdFieldNode=crowd_field_nodes[0],
                                                           scExpName="{}_{}_golaem_cache".format(self.crowd_task.name(),
                                                                                                 crowd_field_node),
                                                           scExpOutDir=temp_cache_folder,
                                                           exportFromCache=False)

        else:
            raise Exception("Can't export simulation cache, no crowd field found in the scene")

    def get_temp_cache_folder(self):
        return "{}/{}".format(tempfile.gettempdir(), self.name()).replace("\\", "/")


class CrowdFX(FXTask):

    scene = flow.Child(CrowdFXScene)
    init_scene = flow.Child(InitCrowdFXSceneActionShortcut).ui(hidden=True)
    open_scene = flow.Child(OpenCrowdFXSceneActionShortcut).ui(hidden=True)
    crowd_cache = flow.Child(GolaemCacheFolder)
    cache_jobs = flow.Child(ExportCrowdCacheJobs).ui(hidden=True)
    maya_tools = flow.Child(CrowdFXContext).ui(hidden=True)

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        super(CrowdFX, self).on_validate(rvs_file)

    def summary(self):
        return self.scene.summary()


class AddCrowdFXAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    crowd_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.crowd_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddCrowdFXAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.crowd_name.get())
        self._map.touch()


class CrowdFXMap(SmksMap, FolderMixin):
    ICON = 'golaem'

    add_crowd = flow.Child(AddCrowdFXAction)

    @classmethod
    def mapped_type(cls):
        return CrowdFX
