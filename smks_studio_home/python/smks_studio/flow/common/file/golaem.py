"""
Golaem Module
"""
import os

import kabaret.flow as flow

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


class InitGolaemFileAction(RunJobAction):
    validate = flow.BoolParam()
    ICON = "init-file"
    _file = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._file.path()):
            self.message.set('Golaem Character file exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Golaem Character')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._file.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        job.validate.set(self.validate.get())


class InitGolaemFileJob(MayaLocalJob):
    validate = flow.BoolParam(True)
    _task = flow.Parent(3)
    _golaem_file = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._task.asset.for_crowd.for_crowd_scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        for_crowd_scene = self.get_for_crowd_scene()
        also_validate = self.validate.get()
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())

        NB_STEPS = 4
        self._golaem_file.add_to_versioning()
        self._golaem_file.lock()

        worker.set_progress(1, NB_STEPS, 'Open For Crowd')
        utils.open_scene(for_crowd_scene, maya_settings, worker.message)

        worker.set_progress(2, NB_STEPS, 'Loading Goalem ')

        worker.set_progress(3, NB_STEPS, 'Exporting File')
        self._golaem_file.export_file()

        worker.set_progress(4, NB_STEPS, 'Triggering Validation Pipeline.')

        self._golaem_file.do_publish('Updated from For Crowd', also_validate)

        self._golaem_file.touch()
        self._task.touch()

    def get_for_crowd_scene(self):
        return self._task.asset.for_crowd.for_crowd_scene.get_valid_filename().replace('\\', '/')

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitGolaemFileJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitGolaemFileJob


class GolaemFile(File):
    ICON = "golaem_black"
    task = flow.Parent()
    asset = flow.Parent(2)
    initialize = flow.Child(InitGolaemFileAction)
    init_jobs = flow.Child(InitGolaemFileJobs).ui(hidden=True)

    def path_extension(self):
        """
        Overide this by returning your golaem file extension (ex: return "gcha")
        """
        return

    def path_basename(self):
        return "{}_{}.{}".format(self.asset.name(), self.file_name(), self.path_extension())

    def file_name(self):
        """
        Override this by returning file name you want
        (without name of asset it is added automatically in
        path_basename()"
        """
        return "golaem_file"

    def export_file(self):
        """
        Function to override, called by initialize jobs
        This is where you call the golaem functions to export files
        :return:
        """
        pass

    def lock_file(self):
        content = open(self.path(), "r")
        str_content = content.read()
        file = open(self.path(), "w+")
        file.write(str_content)


class GolaemChar(GolaemFile):

    _for_crowd = flow.Parent()

    def path_extension(self):
        return "gcha"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        utils.ensure_golaem_loaded()

        gcha_path = self.path().replace("\\", "/")
        self.add_to_versioning()
        try:
            utils.cmds.glmExportCharacter(cf=gcha_path, rjn=self.get_root_joint())
        except Exception as e:
            raise Exception("Error occurred, if error is 'Maya command error', make sure root joint '{}' "
                            "exists in the scene \n Error: \n {}" .format(self.get_root_joint(), e))

        # lock file
        self.lock_file()

    def file_name(self):
        return "golaem_character"

    def get_root_joint(self):
        return "crowd_root_jnt"

    def link_geo(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        gcg_path = self.get_gcg_path()
        golaem.link_gcg_to_gcha(self.path(), gcg_path)

    def get_gcg_path(self):
        return self._for_crowd.golaem_character.get_valid_filename().replace("\\", "/")


class GolaemMod(GolaemFile):

    def path_extension(self):
        return "gcg"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        utils.ensure_golaem_loaded()

        gcha_file = self.get_gcha_file()
        gcg_path = self.get_gcg_file_path()
        gcha_path = self.get_gcha_file_path()

        if not os.path.exists(gcha_path):
            raise Exception("Export GCHA first before exporting GCG file")

        gcha_properties = utils.cmds.glmCharacterMaker(script=True,
                                                       f=gcha_path,
                                                       queryProperties="Character")

        geo_linked = False
        if gcha_properties:
            for p in gcha_properties[0].split(";"):
                if "geometry" in p:
                    if p.split(":")[-1]:
                        geo_linked = True

        if not geo_linked:
            golaem.export_gcg(gcha_path, gcg_path)
            gcha_file.do_publish("Updated GCHA with geo properties", True)

        self.lock_file()

    def file_name(self):
        return "golaem_model"

    def get_gcg_file_path(self):
        return self.path().replace("\\", "/")

    def get_gcha_file_path(self):
        return self.task.golaem_character.get_valid_filename().replace("\\", "/")

    def get_gcha_file(self):
        return self.task.golaem_character


class GolaemMotion(GolaemFile):
    ICON = "anim"
    _task = flow.Parent()
    start_frame = flow.IntParam(1)
    end_frame = flow.IntParam(100)

    def path_extension(self):
        return "gmo"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        utils.ensure_golaem_loaded()

        root_jnt = self.get_root_joint()
        gmo_path = self.get_gmo_path()
        gcha_path = self.get_gcha_path()

        if not os.path.exists(gcha_path):
            raise Exception("No GCHA found, cant export GMO file")

        golaem.export_gmo(gmo_path, gcha_path, root_jnt)
        self.lock_file()

    def file_name(self):
        return "golaem_motion"

    def file_type(self):
        return "Golaem Motion"

    def get_gmo_path(self):
        return self.path().replace("\\", "/")

    def get_gcha_path(self):
        return self._task.asset.for_crowd.golaem_character.get_valid_filename().replace("\\", "/")

    def get_root_joint(self):
        return self._task.asset.for_crowd.golaem_character.get_root_joint()

    def set_start_frame(self, start_frame):
        self.start_frame.set(start_frame)

    def set_end_frame(self, end_frame):
        self.end_frame.set(end_frame)

    def get_start_frame(self):
        return self.start_frame.get()

    def get_end_frame(self):
        return self.end_frame.get()



