"""
Golaem Module
"""
import os

import kabaret.flow as flow

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction, OrganLocalJob


class InitGolaemFileAction(RunJobAction):
    validate = flow.BoolParam()
    ICON = "init-file"
    _file = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._file.path()):
            self.message.set('{} file already exists.\nInitialize anyway?'.format(self._file.file_type()))
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize {}'.format(self._file.file_type()))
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
        return "Maya", self._task.asset.crowd.crowd_setup.scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        scene = self.get_scene()
        also_validate = self.validate.get()
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())

        NB_STEPS = 4
        self._golaem_file.add_to_versioning()
        self._golaem_file.lock()

        worker.set_progress(1, NB_STEPS, 'Open Scene')
        utils.open_scene(scene, maya_settings, worker.message)

        worker.set_progress(2, NB_STEPS, 'Loading Goalem ')

        worker.set_progress(3, NB_STEPS, 'Exporting File')
        self._golaem_file.export_file()

        worker.set_progress(4, NB_STEPS, 'Triggering Validation Pipeline.')

        self._golaem_file.do_publish('Updated', also_validate)

        self._golaem_file.touch()
        self._task.touch()

    def get_scene(self):
        return self._golaem_file.get_scene().replace('\\', '/')

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitGolaemFileJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitGolaemFileJob


class InitGolaemMotionAction(InitGolaemFileAction):

    ICON = "anim"


class GolaemFile(File):
    """
    Base Golaem File Class
    Initialisation will open the scene given by the get_scene() method
    Initialisation job will execute the export_file() method before saving
    Override path_extension() and file_name() methods to give it the name and extension you want
    """
    HELP_LINK = "https://golaem.com/content/doc/golaem-crowd-documentation/file-formats_0"
    ICON = "golaem_black"
    task = flow.Parent().ui(hidden=True)
    asset = flow.Parent(3).ui(hidden=True)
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
        with open(self.path(), "r") as f:
            str_content = f.read()
        with open(self.path(), "w") as f:
            f.write(str_content)

    def get_scene(self):
        """
        Override this function with the path of the scene needed to export the files
        :return:
        """
        return self.asset.crowd.crowd_setup.scene.get_valid_filename()

    def file_type(self):
        """
        Override this by returning the name of the type of the file
        Used when displaying file type, or in confirmation dialogue
        :return:
        """
        return "Golaem File"


class GolaemChar(GolaemFile):
    """
    Golaem Character File, created in Crowd Setup and used in Crowd simulations
    """
    ICON = "golaem_character"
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

    @staticmethod
    def get_root_joint():
        return "crowd_root_jnt"

    def file_type(self):
        return "Golaem Character"

    def link_geo(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        gcg_path = self.get_gcg_path()
        golaem.link_gcg_to_gcha(self.path(), gcg_path)

    def get_gcg_path(self):
        return self._for_crowd.golaem_character.get_valid_filename().replace("\\", "/")


class GolaemMod(GolaemFile):
    """
    Golaem Model File, created in Crowd Setup and used in Crowd Simulations
    """
    ICON = "glm_export_gcg"

    def path_extension(self):
        return "gcg"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        utils.ensure_golaem_loaded()
        self.add_to_versioning()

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

    def file_type(self):
        return "Golaem Model"

    def get_gcg_file_path(self):
        return self.path().replace("\\", "/")

    def get_gcha_file_path(self):
        return self.task.golaem_character.get_valid_filename().replace("\\", "/")

    def get_gcha_file(self):
        return self.task.golaem_character


class GolaemMotion(GolaemFile):
    """
    Golaem Motion File, Created in Crowd Animations, and used in Crowd Simulations
    """
    ICON = "glm_motion"
    asset = flow.Parent(3)
    initialize = flow.Child(InitGolaemMotionAction).ui(label="Export Motion")
    _task = flow.Parent()

    def path_extension(self):
        return "gmo"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        self.add_to_versioning()
        utils.ensure_golaem_loaded()

        root_jnt = self.get_root_joint()
        gmo_path = self.get_gmo_path()
        gcha_path = self.get_gcha_path()

        if not os.path.exists(gcha_path):
            raise Exception("No GCHA found, cant export GMO file")

        golaem.export_gmo(gmo_path, gcha_path, root_jnt)
        self.lock_file()

    def path_basename(self):
        return "{}_{}_{}.{}".format(self.asset.name(), self._task.name(), self.file_name(), self.path_extension())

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

    def get_scene(self):
        return self._task.scene.get_valid_filename()


class InitGolaemLayoutAction(RunJobAction):
    ICON = "init-file"

    validate = flow.BoolParam(True)

    _file = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._file.path()):
            self.message.set('{} file already exists.\nInitialize anyway?'.format(self._file.file_type()))
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize {}'.format(self._file.file_type()))
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._file.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        job.validate.set(self.validate.get())


class InitGolaemLayoutJob(OrganLocalJob):
    _layout = flow.Parent(2)
    validate = flow.BoolParam()

    def run_job(self, worker):
        self._layout.export_file()
        self._layout.do_publish("Initialized", self.validate.get())


class InitGolaemLayoutJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitGolaemLayoutJob


class GolaemLayout(GolaemFile):
    """
    Crowd Layout File, Created in Crowd Simulations, and used in Crowd Simulations and Crowd Polish
    """
    ICON = "crowd_layout"
    asset = flow.Parent(4)
    initialize = flow.Child(InitGolaemLayoutAction)
    init_jobs = flow.Child(InitGolaemLayoutJobs).ui(hidden=True)

    _task = flow.Parent()

    def path_extension(self):
        return "gscl"

    def file_name(self):
        return "golaem_layout"

    def path_basename(self):
        return "{}_{}.{}".format(self._task.name(), self.file_name(), self.path_extension())

    def export_file(self):
        self.add_to_versioning()
        with open(self.path(), "w") as fp:
            fp.write("{\"layoutFileVersion\": 1}")
        #self.do_publish("Initialized", True)

    def file_type(self):
        return "Golaem Layout"


class GolaemMotionMapping(GolaemFile):
    ICON = "golaem_mapping"
    """
    Golaem Motion Mapping File
    Used to map an animation made with a rig to a different one
    Created in Crowd Setup and used in Crowd Animations
    """

    def path_extension(self):
        return "gmm"

    def file_name(self):
        return "golaem_motion_mapping"

    def file_type(self):
        return "Golaem Motion Mapping"

    def export_file(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        self.add_to_versioning()
        utils.ensure_golaem_loaded()

        gcha = self.get_gcha_file_path()

        if not os.path.exists(gcha):
            raise Exception("No Golaem Character File found for this asset.\n"
                            "Can't export Motion Mapping File")

        gmo = self.get_gmo_file_path()

        if not gmo:
            raise Exception("No Golaem Motion File found for this asset.\n"
                            "Can't export Motion Mapping File")

        golaem.export_motion_mapping(self.path(), gcha, gmo)
        self.lock_file()

    def get_gcha_file_path(self):
        return self.asset.crowd.crowd_setup.golaem_character.get_valid_filename().replace("\\", "/")

    def get_gmo_file_path(self):
        crowd_anim_map = self.asset.crowd.crowd_anims
        task = crowd_anim_map.mapped_items(page_size=1)
        if task:
            motion_path = task[0].golaem_motion.get_valid_filename()
            if os.path.exists(motion_path):
                return motion_path
            else:
                return None
        else:
            return None









