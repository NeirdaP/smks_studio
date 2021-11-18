import os
import shutil
import tempfile

from kabaret import flow

from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.jobs.local_job import RunJobAction, MayaLocalJob, SingleRunningJobs


class CrowdFields(flow.values.MultiChoiceValue):
    ICON = "glm_population_tool"

    def choices(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        crowd_fields = golaem.get_crowd_field_nodes()
        return crowd_fields


class ExportCrowdCacheAction(flow.Action):
    """
    Exports the cache of the Crowd Simulation
    """
    ICON = "export_crowd_cache"
    _context = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Export Crowd simulation?")
        return ["Cancel", "Export"]

    def run(self, button):
        if button == "Cancel":
            return
        crowd_cache = self.get_crowd_cache()
        crowd_cache.export_files()

    def get_crowd_cache(self):
        return self._context.task.crowd_cache


class ImportCrowdCacheAction(flow.Action):
    """
    Imports the cache of the Crowd Simulation
    Raises an error if no cache found
    """
    ICON = "crowd_cache"
    _context = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Import Crowd Simulation?")
        return ["Cancel", "Import"]

    def run(self, button):
        if button == "Cancel":
            return

        crowd_cache = self.get_crowd_cache()
        crowd_cache.import_simulation_cache()

    def get_crowd_cache(self):
        return self._context.task.crowd_cache


class ExportCrowdCacheJobAction(RunJobAction):
    ICON = 'export_crowd_cache'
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

        worker.set_log_filename(self.get_log_filename())

        NB_STEPS = 4

        worker.set_progress(1, NB_STEPS, 'Open crowd FX scene')
        utils.open_scene(crowd_fx_scene, maya_settings, worker.message)

        worker.set_progress(2, NB_STEPS, 'Exporting cache files')
        self._task.crowd_cache.export_files(import_it=False)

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

    """
    Golaem Cache Folder
    Created in Crowd Simulations, and used in Crowd Simulations and Crowd Polish
    """
    HELP_LINK = "https://golaem.com/content/doc/golaem-crowd-documentation/file-formats_0"
    ICON = "crowd_cache"
    crowd_sim = flow.Parent()
    export_crowd_cache = flow.Child(ExportCrowdCacheJobAction)

    def export_files(self, import_it=True):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        start_frame = int(utils.cmds.playbackOptions(q=True, min=True))
        end_frame = int(utils.cmds.playbackOptions(q=True, max=True))
        crowd_fields = golaem.get_crowd_field_nodes()

        self.export_simulations(crowd_fields,
                                start_frame=start_frame,
                                end_frame=end_frame,
                                import_it=import_it)

    def export_simulations(self, crowd_fields, start_frame=None, end_frame=None, import_it=True):
        """
        Export simulations (and terrains if they exists)
        If `import_it` is True, a SimulationCacheProxy will be created with the exported simulation.
        A new layout will be created for this cache

        :param str crowd_fields: crowd field names to export
        :param int start_frame: simulation start frame
        :param int end_frame: simulation start frame
        :param import_it: import the cache after exporting it
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem

        utils.ensure_golaem_loaded()

        # check license
        if golaem.has_ple_license():
            raise Exception("Golaem PLE license found when exporting cache.\n"
                            "This will cause some textures to be missing when rendering")

        elif golaem.is_saved_with_ple():
            raise Exception("Scene is saved with Golaem PLE License.\n"
                            "This will cause some textures to be missing when rendering")

        self.add_to_versioning()
        self.create_new_version("", True, message="Crowd Cache Export")

        if not start_frame:
            start_frame = int(utils.cmds.playbackOptions(q=True, min=True))
        if not end_frame:
            end_frame = int(utils.cmds.playbackOptions(q=True, max=True))

        if not crowd_fields:
            raise Exception("Can't export simulation cache, no crowd field found in the scene")

        temp_cache_folder = tempfile.mkdtemp(prefix="crowd_cache_")
        export_folder = os.path.join(temp_cache_folder, "export").replace("\\", "/")

        # export simulation in local
        # (Can't export directly on the server,
        # Golaem tries to edit the files when created and since it's in a versioned folder
        # it doesn't have permissions)
        utils.cmds.glmBatchCrowdSimulationExporter(startFrame=start_frame,
                                                   endFrame=end_frame,
                                                   crowdFieldNode=crowd_fields,
                                                   scExpName="{}_golaem_cache".format(self.crowd_sim.name()),
                                                   scExpOutDir=export_folder,
                                                   exportFromCache=False)
        # export terrains in local
        golaem.export_all_terrains(export_dir=export_folder, file_prefix=self.crowd_sim.name())

        # copy files from local directory to server
        # TODO: use smks_studio.utils.file.copy_folder
        for file in os.listdir(export_folder):
            file_path = os.path.join(export_folder, file)
            utils.print_message("Copying file {} to {}".format(file_path, os.path.join(self.path(), file)))
            if os.path.isfile(file_path):
                shutil.copyfile(file_path, os.path.join(self.path(), file))

        # remove local files
        shutil.rmtree(temp_cache_folder)

        # edit golaem cache lib with new location of caches
        golaem.edit_gscb(self.get_gscb_file_path(), self.path().replace("\\", "/"), start_frame, end_frame)

        # import cache in scene

        if import_it:
            self.import_simulation_cache()

    def import_simulation_cache(self):
        """
        Import all simulations found in the cache folder
        Raises an error if no crowd caches are found
        :return: the SimCacheLib object
        """
        import glob
        from smks_studio.flow.common.dcc_scripts.maya import golaem

        if not glob.glob(os.path.join(self.path(), "*.gscb")):
            raise OSError("Can't import simulation, no caches found.\n Export your simulation first")
        crowd_layout = self.crowd_sim.crowd_layout
        cache_lib = golaem.import_simulation_cache(cache_folder_path=self.path().replace("\\", "/"),
                                               layout_path=crowd_layout.path())

        # create layout if does not already exist
        if not os.path.exists(crowd_layout.path()):
            crowd_layout.initialize_file()

        return cache_lib

    def get_gscb_file_path(self):
        return "{}/{}_golaem_cache.gscb".format(self.get_direct_write_path(in_repo=True).replace("\\", "/"),
                                                self.crowd_sim.name())

    def get_valid_gscb_file_path(self):
        return "{}/{}_golaem_cache.gscb".format(self.get_direct_write_path(in_repo=True).replace("\\", "/"),
                                                self.crowd_sim.name())

    def validate_gscb(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        golaem.edit_gscb(self.get_valid_gscb_file_path(), self.get_valid_filename().replace("\\", "/"))