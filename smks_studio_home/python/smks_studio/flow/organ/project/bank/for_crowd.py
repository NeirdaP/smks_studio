"""
For Crowd (Golaem) Module
"""
import os
import logging

import kabaret.flow as flow

from smks_studio.flow.organ.project.bank.asset_task import AssetTask
from smks_studio.flow.organ.project.bank.asset_task import MayaTaskScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.utils.flow_utils import ActionMirror

from .crowd_setup import CrowdSetupMayaContext
from smks_studio.flow.common.file.golaem import GolaemChar
from smks_studio.flow.common.file.golaem import GolaemMod
from smks_studio.flow.common.file.golaem import GolaemMotionMapping


class BuildActorJob(MayaLocalJob):
    validate = flow.BoolParam(True).ui(hidden=True)
    _task = flow.Parent(3)

    def get_environment_namespace(self):
        return "Maya", self._task.asset.fx_setup.crowd_setup.scene.get_environment_namespace()

    def run_job(self, worker):
        for_crowd_scene = self.get_for_crowd_scene()
        crowd_scene = self.get_crowd_scene()
        also_validate = self.validate.get()
        after_reap_script = self.get_after_reap_script()

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        self._task.build_actor(worker, maya_settings, crowd_scene,
                               for_crowd_scene, after_reap_script,
                               also_validate)
        self._task.for_crowd_scene.touch()
        self._task.touch()

    def get_after_reap_script(self):
        script = self._task.asset.bank.get_for_anim_script()
        if script and os.path.isfile(script):
            try:
                with open(script):
                    return script
            except Exception as e:
                logging.getLogger('kabaret.smks_studio.organ').warning("Error: %r\nCan't read %r" % (str(e), script))
        else:
            logging.getLogger('kabaret.smks_studio.organ').info("No hook executed")
        return ''

    def get_for_crowd_scene(self):
        return self._task.for_crowd_scene.filename.get()

    def get_crowd_scene(self):
        return self._task.asset.fx_setup.crowd_setup.scene.filename.get()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class BuildGolaemFilesJob(MayaLocalJob):

    _task = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._task.asset.fx_setup.crowd_setup.scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        golaem_char = self.get_golaem_char()
        golaem_model = self.get_golaem_model()
        for_crowd_scene_path = self.get_for_crowd_scene_path()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 3

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, "Opening For Crowd Scene.")
        utils.open_scene(for_crowd_scene_path, maya_settings)

        worker.set_progress(2, NB_STEPS, "Publishing GCHA file.")
        golaem_char.lock_file()
        golaem_char.do_publish("Published from For Crowd", True)
        golaem_char.touch()

        worker.set_progress(3, NB_STEPS, "Exporting GCG file.")
        golaem_model.export_file()
        golaem_model.do_publish("Published from For Crowd", True)
        golaem_model.touch()

        self._task.touch()

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()

    def get_golaem_char(self):
        return self._task.golaem_character

    def get_golaem_model(self):
        return self._task.golaem_model

    def get_for_crowd_scene_path(self):
        return self._task.for_crowd_scene.get_valid_filename().replace("\\", "/")


class BuildActorJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return BuildActorJob


class BuildGolaemFilesJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return BuildGolaemFilesJob


class InitForCrowdAction(RunJobAction):
    ICON = 'init-file'
    validate = flow.BoolParam(True)
    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('For Crowd scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize For Crowd')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        job.validate.set(self.validate.get())


class OpenSceneAction(ActionMirror):
    ICON = "maya"

    _for_crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._for_crowd.for_crowd_scene.maya_edit)


class InitForCrowdActionShortcut(ActionMirror):
    ICON = "init-file"
    validate = flow.BoolParam(False)
    _for_crowd = flow.Parent()

    def __init__(self, parent, name):
        super(InitForCrowdActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._for_crowd.for_crowd_scene.initialize)


class ForCrowdScene(MayaTaskScene):

    asset = flow.Parent(2).ui(hidden=True)
    initialize = flow.Child(InitForCrowdAction)
    init_jobs = flow.Child(BuildActorJobs).ui(hidden=True)


class ForCrowdMayaContext(CrowdSetupMayaContext):
    asset = flow.Parent(2)


class ForCrowd(AssetTask):
    ICON = "golaem_black"
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    for_crowd_scene = flow.Child(ForCrowdScene)
    open_for_crowd = flow.Child(OpenSceneAction)
    init_shortcut = flow.Child(InitForCrowdActionShortcut)
    build_golaem_files_jobs = flow.Child(BuildGolaemFilesJobs)
    tools = flow.Child(ForCrowdMayaContext).ui(hidden=True)

    with flow.group("Golaem Files"):
        golaem_character = flow.Child(GolaemChar)
        golaem_model = flow.Child(GolaemMod)
        golaem_mapping = flow.Child(GolaemMotionMapping)

    def env_namespace(self):
        return "Crowd"

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP]

    def make_for_crowd(self, worker, for_crowd_scene, after_reap_script):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        utils.reap_references(worker.message)
        if after_reap_script:
            worker.message("Executing Hook %s" % after_reap_script)
            _globals = globals()
            _globals["__path__"] = dir(after_reap_script)
            exec(open(after_reap_script).read(), {"flow_for_crowd": self}, _globals)
        else:
            worker.message("/!\\ No HOOK /!\\ ")

        utils.unlock_all(worker.message)
        utils.save_scene(for_crowd_scene, worker.message)

    def build_actor(self, worker, maya_settings, crowd_scene,
                    for_crowd_scene, after_reap_script,
                    also_validate
                    ):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import golaem

        NB_STEPS = 3

        worker.set_progress(1, NB_STEPS, 'Open Crowd')

        self.for_crowd_scene.add_to_versioning()

        utils.open_scene(crowd_scene, maya_settings, worker.message)
        golaem.remove_character_maker_locators()
        utils.save_scene(for_crowd_scene, worker.message)

        worker.set_progress(2, NB_STEPS, 'Update For Crowd')

        self.make_for_crowd(worker, for_crowd_scene, after_reap_script)

        # This must be called to trigger next jobs in the pipeline:
        worker.set_progress(3, NB_STEPS, 'Triggering Validation Pipeline.')
        self.for_crowd_scene.do_publish('Updated from Anim', also_validate)

    def summary(self):
        return self.for_crowd_scene.summary()

    def get_context_node(self):
        return self.tools

    def on_validate(self, rvs_file):

        if rvs_file is self.for_crowd_scene:

            build_golaem_files_jobs = self.build_golaem_files_jobs.create_job()
            build_golaem_files_jobs.submit()
        
        return super(ForCrowd, self).on_validate(rvs_file)



