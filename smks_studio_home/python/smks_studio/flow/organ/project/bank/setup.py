"""
Setup Module
"""

import os
import logging

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import (
    MayaContext, OpenLibraryBrowserAction,
    SupaSaveClientAction, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction
)
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from ...objectslib import cases

from ...utils.python import get_call_script
from ...utils.flow_utils import OnValidateOptions, ActionMirror, PublishAll

# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module


def init_setup(worker, log_filename, maya_settings, setup_scene, mod_scene):
    import os
    from smks_studio.flow.organ.organ_procs import assets as assets_module
    from smks_studio.flow.organ.organ_procs import utils as utils

    worker.set_log_filename(log_filename)

    worker.message('INIT SETUP:')
    worker.message('    scene exists: %r' % (os.path.exists(setup_scene),))

    nb_steps = 3
    step = 0

    step += 1
    worker.set_progress(step, nb_steps, 'Initializing Lighting scene.')
    assets_module.init_setup_scene_with_mod(
        maya_settings, setup_scene,
        mod_scene, worker.message
    )

    step += 1
    worker.set_progress(step, nb_steps, 'Publishing Lighting Scene.')
    utils.publish_file(setup_scene, 'Initialized', True, worker.message)


def init_setup_with_body_template(worker, log_filename, maya_settings, setup_scene, body_template_scene,
                                  publish_message):
    from smks_studio.flow.organ.organ_procs import assets as assets_module
    from smks_studio.flow.organ.organ_procs import utils as utils

    worker.set_log_filename(log_filename)
    
    worker.set_progress(0, 1, 'Add Body Template %r.' % body_template_scene)

    assets_module.init_setup_with_body_template(
        maya_settings, body_template_scene, setup_scene, worker.message
    )

    worker.set_progress(1, 2, 'Publishing.')
    utils.publish_file(setup_scene, publish_message, False, worker.message)
    worker.set_progress(2, 2, 'Done.')


class GotoUseCaseAction(cases.GotoUseCaseAction):
    CASE_CATEGORY = 'GYM'

    _setup = flow.Parent()

    def _get_asset(self):
        return self._setup.asset

    def _get_log(self):
        return self._setup.log


class InitSetupWithModJob(MayaLocalJob):
    _setup = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._setup.scene.get_environment_namespace()

    def _build_script(self):
        setup_scene = self.get_setup_scene()
        mod_scene = self.get_mod_scene()

        maya_settings = self.get_maya_settings()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_setup,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            setup_scene=setup_scene,
            mod_scene=mod_scene,
        )
        return def_script + '\n' + call_script

    def get_setup_scene(self):
        return self._setup.scene.filename.get()

    def get_mod_scene(self):
        return self._setup.asset.mod.scene.get_valid_filename()

    def get_maya_settings(self):
        return self._setup.get_settings().get_maya_settings_dict()
    

class InitWithBodyTemplateJob(MayaLocalJob):
    _setup = flow.Parent(2)
    body_template_scene = flow.Param("").ui(editable=False)
    publish_message = flow.Param('')

    def get_environment_namespace(self):
        return "Maya", self._setup.scene.get_environment_namespace()

    def _build_script(self):
        setup_scene = self.get_setup_scene()
        body_template_scene = self.body_template_scene.get()
        publish_message = self.publish_message.get()
        maya_settings = self.get_maya_settings()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_setup_with_body_template,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            setup_scene=setup_scene,
            publish_message=publish_message,
            body_template_scene=body_template_scene,
        )
        return def_script + '\n' + call_script

    def get_setup_scene(self):
        return self._setup.scene.filename.get()

    def get_maya_settings(self):
        return self._setup.get_settings().get_maya_settings_dict()


class InitSetupWithModJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitSetupWithModJob


class InitWithBodyTemplateJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitWithBodyTemplateJob


class SetupSourceChoice(flow.values.ChoiceValue):

    EMPTY, MOD, MOD_REF, BODY_TEMPLATE = 'Empty', 'Mod', 'Mod Reference', 'Body Template'
    CHOICES = [EMPTY, MOD, MOD_REF, BODY_TEMPLATE]

    @classmethod
    def default(cls):
        return cls.MOD_REF


class InitializeSetupAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()
    _setup = flow.Parent(2)
    _asset = flow.Parent(3)

    source = flow.Param(SetupSourceChoice.default(), SetupSourceChoice)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if self._scene.exists.get():
            self.message.set('Setup scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Setup From')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        if self.source.get() == SetupSourceChoice.MOD_REF:
            return self._setup.init_with_mod_jobs
        return self._setup.init_with_body_template_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        if self.source.get() == SetupSourceChoice.BODY_TEMPLATE:
            job.body_template_scene.set(self._setup.body_template.scene.path())

    def run(self, button):
        if button == self.CANCEL:
            return

        if self._scene.exists.get() and button != self.OK_FORCE:
            return

        if self.source.get() == SetupSourceChoice.EMPTY:
            self.do_empty(button == self.OK_FORCE)
        elif self.source.get() == SetupSourceChoice.MOD:
            self.do_init_from_mod(button == self.OK_FORCE)
        else:
            super(InitializeSetupAction, self).run(button)
        self._setup.touch()
        return self.get_result(goto=self._setup.oid())

    def do_empty(self, force=False):
        import smks_studio.flow.organ.organ_procs.utils as utils

        if not force and self._scene.exists.get():
            return

        scene = self._scene
        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)
        utils.ensure_file_content(filename, file_content, add_to_reversion=True, force=force)
        scene.touch()

    def do_init_from_mod(self, force=False):
        if not force and self._scene.exists.get():
            return

        mod_filename = self._asset.mod.scene.filename.get()
        setup_filename = self._scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._asset.mod.scene.oid(),)
        publish_message = msg
        messager = logging.getLogger('kabaret.smks_studio.setup').debug
        try:
            assets_module.update_setup(mod_filename, setup_filename, publish_message, messager)
        except Exception as error:
            import traceback
            trace = traceback.format_exc()
            msg = ('ERROR %s:\n' % (error,)) + trace
        self._setup.log.add_entry('Initialize', msg)

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._scene.trigger_on_validate()


class TemplateSourceChoice(flow.values.ChoiceValue):

    EMPTY, MOD, MOD_REF = 'Empty', 'Mod', 'Mod Reference'
    CHOICES = [EMPTY, MOD, MOD_REF]

    @classmethod
    def default(cls):
        return cls.MOD_REF


class InitializeTemplateAction(InitializeSetupAction):
    ICON = 'init-file'

    source = flow.Param(TemplateSourceChoice.default(), TemplateSourceChoice)


class MayaContextTools(MayaContext):
    ICON = 'maya_tools'

    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)
    open_library = flow.Child(OpenLibraryBrowserAction)


class OnSetupValidateParams(OnValidateOptions):
    ICON = 'rvs_valid'

    # update_shad_anim = flow.Param(True).ui(editor='bool')
    force_update_for_anim = flow.Param(True).ui(editor='bool')
    update_shad_render = flow.Param(True).ui(editor='bool')
    init_hair = flow.Param(True).ui(editor='bool')


class OpenSceneAction(ActionMirror):
    ICON = "maya_setup"
    SHOW_IN_PARENT_INLINE = True

    _setup_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._setup_parent.scene.maya_edit



class OnBodyTemplateValidateParams(OnValidateOptions):
    ICON = 'rvs_valid'

    update_setup = flow.Param(True).ui(editor='bool')


class ExportIntoSetupAction(RunJobAction):

    _setup = flow.Parent(3)
    _body_template = flow.Parent(2)

    publish_message = flow.SessionParam()
    show_console = RunJobAction.show_console

    CANCEL, OK = 'Cancel', 'Export'

    def _get_jobs(self, button):
        return self._setup.init_with_body_template_jobs

    def get_buttons(self):
        revision = self._body_template.scene.get_last_reversion()
        self.publish_message.set("Updated with body template \"%s\"" % revision.msg.split('\n', 1)[0].strip())
        message = ["You are about to export the current scene into %r" % os.path.basename(self._setup.scene.path())]

        destination = self._setup.scene
        if destination.exists.get():
            if destination.is_reversionned.get():
                locker, has_lock = self._setup.scene.get_lock_infos()
                if locker:
                    if not has_lock:
                        self.message.set("<font color='orange'>You cannot initialize the Setup scene, "
                                         "<b>%s</b> has the lock.</font>" % locker)
                        return [self.CANCEL]
                else:
                    message.append("<font color='orange'><b>WARNING</b></font> The setup scene already exists !"
                                   "<br/>\n<b>This action will override the current work.</b>")
            self.message.set('<br/>'.join(message))
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):
        import tempfile
        import maya.cmds
        
        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name
        maya.cmds.file(tmp_file, preserveReferences=True, exportAll=True, force=True, type='mayaAscii')
        
        job.body_template_scene.set(tmp_file)
        job.publish_message.set(self.publish_message.get())
        
    def run(self, button):
        if button == self.CANCEL:
            return 
        super(ExportIntoSetupAction, self).run(button)


class BodyTemplateContextTools(MayaContextTools):

    export_into_setup = flow.Child(ExportIntoSetupAction)


class BodyTemplateTaskScene(MayaTaskScene):

    ICON = 'maya_setup'
    initialize = flow.Child(InitializeTemplateAction)


class BodyTemplateTask(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/rigging#h.p_WvVeyiyJrhjJ"
    ICON = 'body_template'

    asset = flow.Parent(2)
    _setup = flow.Parent()

    open_body_template = flow.Child(OpenSceneAction).ui(default=True, hidden=True)
    tools = flow.Child(BodyTemplateContextTools).ui(hidden=True)
    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    scene = flow.Child(BodyTemplateTaskScene)
    on_validate_options = flow.Child(OnBodyTemplateValidateParams)

    log = flow.Child(EventLog).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.on_validate_options.update_setup.get():
            self._setup.initialize.source.set(SetupSourceChoice.BODY_TEMPLATE)
            self._setup.initialize.run(self._setup.initialize.OK)

    def get_maya_context(self):
        return self.tools

    def get_work_file(self):
        return self.scene

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP]

    def summary(self):
        summary = self.scene.summary()
        jobs_summary = self.init_with_mod_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary


class SetupMayaTaskScene(MayaTaskScene):

    ICON = 'maya_setup'
    initialize = flow.Child(InitializeSetupAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    source = flow.Param(SetupSourceChoice.default(), SetupSourceChoice).watched(True)

    CANCEL, OK = 'Cancel', 'Ok'

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self._mirrored = self._task.scene.initialize    

    def child_value_changed(self, child_value):
        if child_value is self.source:
            self._mirrored.source.set(self.source.get())
        else:
            super(InitializeShortcut, self).child_value_changed(child_value)


class SetupUnitTest(MayaLocalJob):

    _setup = flow.Parent()

    def run_job(self, worker):
        import os
        import logging
        from smks_studio.flow.organ.organ_procs import assets as assets_module
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_module
        from smks_studio.flow.organ.organ_procs import utils as utils

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.organ.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._setup.scene.path()
        maya_module.open_scene(scene_path, self._setup.get_maya_settings_dict(), print_message)
        maya_module.make_setup_test_scene()

        self._setup.tools.supa_save.publish_message.set("UNIT TEST")
        self._setup.tools.supa_save.validate.set(True)
        self._setup.tools.supa_save.run(self._setup.tools.supa_save.OK)

    def _build_script(self):
        return "worker.job.run_job(worker)"


class Setup(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/rigging"
    ICON = 'setup'

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_setup = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    body_template = flow.Child(BodyTemplateTask)
    scene = flow.Child(SetupMayaTaskScene)
    publish = flow.Child(PublishAll).ui(hidden=True)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    init_with_body_template_jobs = flow.Child(InitWithBodyTemplateJobs).ui(hidden=True)
    on_validate_options = flow.Child(OnSetupValidateParams)

    goto_use_case = flow.Child(GotoUseCaseAction)

    log = flow.Child(EventLog).ui(hidden=True)
    _unit_test = flow.Child(SetupUnitTest)

    def get_maya_context(self):
        return self.tools

    def env_namespace(self):
        return "Anim"

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.on_validate_options.force_update_for_anim.get():
            self.log.add_entry('Validate', 'Shad Anim scene already exists, forcing for-anim update.')
            self.asset.shad_anim.update_for_anim.submit.submit_from_setup()
        else:
            self.log.add_entry('Validate',
                               'Shad Anim scene already exists, foce for-anim update not requested: nothing to do.')

        if self.on_validate_options.update_shad_render.get():
            shad_render = self.asset.shad_render
            if not shad_render.stage.exists.get():
                self.log.add_entry('Validate', 'Shad Render Stage does not exists, submitting initialization.')
                shad_render.initialize.do_init_from_setup()
            else:
                self.log.add_entry('Validate', 'Shad Render Stage already exists, nothing to do')

        if self.on_validate_options.init_hair.get():
            hair_task = self.asset.fx_setup.hair
            self.log.add_entry('Validate', 'Submitting Hair Scene and Stage creation.')
            hair_task.scene.initialize.submit_from_setup_validation()

    def summary(self):
        summary = self.scene.summary()
        jobs_summary = self.init_with_body_template_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        jobs_summary = self.init_with_mod_jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def unit_test(self):
        import os
        import subprocess
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.source.set(SetupSourceChoice.default())
        self.initialize.run(InitializeSetupAction.RESET)

        logger.debug("Building")
        self._unit_test.submit().wait()

    def get_work_file(self):
        return self.scene
