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


class ExportCrowdCacheAction(flow.Action):
    ICON = "init_character_file"
    _context = flow.Parent()
    CANCEL, OK = "Cancel", "Export"

    def needs_dialog(self):

        gscb_file_path = self.get_gscb_file_path()

        return os.path.exists(gscb_file_path)

    def get_buttons(self):
        if os.path.exists(self.get_gscb_file_path()):
            self.message.set("Golaem Cache Files already exist.\nConfirm Export")
            return [self.CANCEL, self.OK]

        else:
            return

    def run(self, button):

        if button == self.CANCEL:
            return
        if button == self.OK:
            crowd_cache = self.get_crowd_cache()
            crowd_cache.create_new_version("", True, message="Crowd Cache Export")
            crowd_cache.export_files()

    def get_crowd_cache(self):
        return self._context.task.crowd_cache

    def get_gscb_file_path(self):
        return self._context.task.crowd_cache.get_gscb_file_path()


class CrowdFXContext(MayaContext):

    task = flow.Parent()
    export_cache = flow.Child(ExportCrowdCacheAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class ExportCrowdCacheJobAction(RunJobAction):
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
        self._task.crowd_cache.validate_gscb()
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
    export_crowd_cache = flow.Child(ExportCrowdCacheJobAction)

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
                                                           crowdFieldNode=crowd_field_node,
                                                           scExpName="{}_golaem_cache".format(self.crowd_task.name()),
                                                           scExpOutDir=temp_cache_folder,
                                                           exportFromCache=False)

            for file in os.listdir(temp_cache_folder):
                file_path = os.path.join(temp_cache_folder, file)
                utils.print_message("Copying file {} to {}".format(file_path, os.path.join(self.path(), file)))
                if os.path.isfile(file_path):
                    shutil.copyfile(file_path, os.path.join(self.path(), file))

            shutil.rmtree(temp_cache_folder)
            golaem.edit_gscb(self.get_gscb_file_path(), self.path().replace("\\", "/"), start_frame, end_frame)

        else:
            raise Exception("Can't export simulation cache, no crowd field found in the scene")

    def get_temp_cache_folder(self):
        return "{}/{}".format(tempfile.gettempdir(), self.name()).replace("\\", "/")

    def get_gscb_file_path(self):
        return "{}/{}_golaem_cache.gscb".format(self.path().replace("\\", "/"), self.crowd_task.name())

    def get_valid_gscb_file_path(self):
        return "{}/{}_golaem_cache.gscb".format(self.get_valid_filename().replace("\\", "/"), self.crowd_task.name())

    def validate_gscb(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        golaem.edit_gscb(self.get_valid_gscb_file_path(), self.get_valid_filename().replace("\\", "/"))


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
