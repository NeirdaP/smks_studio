"""
Anim Module
"""

# lib imports
import os

import kabaret.flow as flow
from smks_kabaret.flow import SmksAction

# kabaret.flow.objects imports
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


class InitAnimWithForAnimJob(MayaLocalJob):
    _anim = flow.Parent(2)
    _project = flow.Parent(6)

    def get_environment_namespace(self):
        return "Maya", self._anim.scene.get_environment_namespace()

    def get_for_anim_scene(self):
        from .shad_anim import ShadAnim
        return self._anim.asset.tasks.get_task_of_type(ShadAnim).scene.get_valid_filename()

    def get_maya_settings(self):
        return self._project.get_settings()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        anim_scene = self._anim.scene
        for_anim_scene = self.get_for_anim_scene()

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        worker.message('INIT ANIM:')

        nb_steps = 3
        step = 0

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing scene.')

        anim_scene.add_to_versioning()
        rigging_anim.init_anim(maya_settings, for_anim_scene, anim_scene.path(), worker.message)

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing scene.')
        anim_scene.do_publish('Initialized', False)


class InitAnimWithForAnimJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitAnimWithForAnimJob


class OpenSceneAction(ActionMirror):
    ICON = "maya_anim"
    SHOW_IN_PARENT_INLINE = True

    _anim_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._anim_parent.scene.maya_edit)


class InitializeAnimAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()
    _anim = flow.Parent(2)
    _tasks = flow.Parent(3)

    validate = flow.BoolParam(False)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Anim scene already exists.\nConfirm initialization ?"')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Anim')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._anim.init_with_for_anim_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button == self.CANCEL:
            return

        if os.path.exists(self._scene.path()) and button != self.OK_FORCE:
            return
        super(InitializeAnimAction, self).run(button)
        self._anim.touch()
        return self.get_result(goto=self._anim.oid())


class AnimMayaTaskScene(MayaTaskScene):

    ICON = 'maya_anim'
    initialize = flow.Child(InitializeAnimAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    CANCEL, OK = 'Cancel', 'Ok'

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class ClearOutputs(SmksAction):

    _outputs = flow.Parent()

    DEFAULT_MESSAGE = 'Are you sure you want to clear all outputs'
    OK = 'Clear'

    def run(self, button):
        if button is self.CANCEL:
            return
        self._outputs.fbx.clear()
        self._outputs.obj.clear()
        self._outputs.anim.clear()
        self._outputs.touch()


class AnimUnitTest(MayaLocalJob):

    _anim = flow.Parent()

    def run_job(self, worker):
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        # from smks_studio.flow.common.dcc_scripts.maya import unit_test

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.eggo.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._anim.path()
        maya_module.open_scene(scene_path, self._anim.get_maya_settings_dict(), print_message)
        # unit_test.make_anim_test_scene()  # TODO: create anim test in init file of maya unit tests

        self._anim.supa_save.publish_message.set('UNIT TEST')
        self._anim.tools.supa_save.validate.set(True)
        self._anim.tools.supa_save.run(self._anim.tools.supa_save.OK)


class Anim(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"
    ICON = 'anim'

    asset = flow.Parent(2)

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_anim = flow.Child(OpenSceneAction).ui(default=True)

    scene = flow.Child(AnimMayaTaskScene)
    publish = flow.Child(PublishAll)

    # TODO: choose maya tools
    # tools = flow.Child(MayaContextTools).ui(hidden=True)

    init_with_for_anim_jobs = flow.Child(InitAnimWithForAnimJobs).ui(hidden=True)

    log = flow.Child(EventLog).ui(hidden=True)
    _unit_test = flow.Child(AnimUnitTest)

    def on_validate(self, rvs_file):
        if rvs_file is self.scene:
            self.outputs.make_outputs_group.submit.set_all_outputs()
            job = self.outputs.make_outputs_group.jobs.create_job()
            job.submit()
            self.outputs.make_outputs_group.jobs.touch()

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug('Initialization')
        self.initialize.run(InitializeAnimAction.RESET)

        logger.debug('Building')
        self._unit_test.submit().wait()

    def get_work_file(self):
        return self.scene
