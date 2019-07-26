import os

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import (
    SupaSaveClientAction, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction
)
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction

from ...objectslib import cases

from ...utils.python import get_call_script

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


def add_body_template(worker, log_filename, setup_scene, publish_message, body_template_scene):
    from smks_studio.flow.organ.organ_procs import assets as assets_module
    from smks_studio.flow.organ.organ_procs import utils as utils

    worker.set_log_filename(log_filename)
    
    worker.set_progress(0, 1, 'Add Body Template %r.' % body_template_scene)

    assets_module.add_body_template_to_setup(
        body_template_scene, setup_scene, worker.message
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

    def get_log_filename(self):
        scene_path = self.get_setup_scene()
        log_path = os.path.normpath(scene_path + '/../.log_files/.' + self.name() + '.log')
        return log_path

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
    

class AddBodyTemplateJob(MayaLocalJob):
    _setup = flow.Parent(2)
    body_template_scene = flow.Param("").ui(editable=False)
    publish_message = flow.Param('')

    def get_environment_namespace(self):
        return "Maya", self._setup.scene.get_environment_namespace()

    def get_log_filename(self):
        scene_path = self.get_setup_scene()
        log_path = os.path.normpath(scene_path + '/../.log_files/.' + self.name() + '.log')
        return log_path

    def _build_script(self):
        setup_scene = self.get_setup_scene()
        body_template_scene = self.body_template_scene.get()
        publish_message = self.publish_mesasge.get()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            add_body_template,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            setup_scene=setup_scene,
            publish_message=publish_message,
            body_template_scene=body_template_scene,
        )
        return def_script + '\n' + call_script

    def get_setup_scene(self):
        return self._setup.scene.filename.get()


class InitSetupWithModJobs(Jobs):

    def mapped_type(cls):
        return InitSetupWithModJob


class AddBodyTemplateJobs(Jobs):

    def mapped_type(cls):
        return AddBodyTemplateJob


class InitializeSetupAction(RunJobAction):
    SHOW_IN_PARENT_INLINE = False

    _setup = flow.Parent()
    _asset = flow.Parent(2)

    INIT_EMTPY_TXT = 'Create an empty scene'
    INIT_FROM_MOD_TXT = 'Initialize from Mod scene'
    INIT_WITH_MOD_REF_TXT = 'Initialize with Mod ref'

    RESET_EMPTY_TXT = 'Reset to Empty scene'
    RESET_FROM_MOD_TXT = 'Reset from Mod scene'

    def get_buttons(self):
        self.message.set('')
        mod = self._asset.mod
        if not mod.scene.exists.get():
            self.message.set('Mod Scene does not exists!')
            return [self.INIT_EMTPY_TXT]
        else:
            if self._setup.scene.exists.get():
                self.message.set('Setup scene exists.\nConfirm initialization?')
                return [self.RESET_FROM_MOD_TXT, self.RESET_EMPTY_TXT, self.INIT_WITH_MOD_REF_TXT]
            else:
                return [self.INIT_FROM_MOD_TXT, self.INIT_WITH_MOD_REF_TXT, self.INIT_EMTPY_TXT]

    def _get_jobs(self, button):
        return self._parent.init_with_mod_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button in (self.INIT_EMTPY_TXT, self.RESET_EMPTY_TXT):
            self.do_empty(button == self.RESET_EMPTY_TXT)
        elif button in (self.INIT_FROM_MOD_TXT, self.RESET_FROM_MOD_TXT):
            self.do_init_from_mod(button == self.RESET_FROM_MOD_TXT)
        elif button == self.INIT_WITH_MOD_REF_TXT:
            super(InitializeSetupAction, self).run(button)
        else:
            self.message.set('Where the hell does that button comes from?!? %r' % (button,))

    def do_empty(self, force=False):
        if not force:
            if self._setup.scene.exists.get():
                self._setup.log.add_entry('Initialize', 'Init Aborted: scene exists!')
        import smks_studio.flow.organ.organ_procs.utils as utils

        scene = self._setup.scene
        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)
        utils.ensure_file_content(filename, file_content, add_to_reversion=True, force=force)
        scene.touch()

    def do_init_from_mod(self, force=False):
        if not force:
            if self._setup.scene.exists.get():
                self._setup.log.add_entry('Initialize', 'Init Aborted: scene exists!')
                return
        mod_filename = self._asset.mod.scene.filename.get()
        setup_filename = self._setup.scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._asset.mod.scene.oid(),)
        publish_message = msg
        import sys
        messager = lambda txt: (sys.stdout.write('# INIT FROM MOD: %s\n' % (txt,)) or 1) and self.message.set(txt)
        try:
            assets_module.update_setup(mod_filename, setup_filename, publish_message, messager)
        except Exception as error:
            print('#################################### setup.initalize.do_init_from_mod() error')
            import traceback
            trace = traceback.format_exc()
            print(trace)
            msg = ('ERROR %s:\n' % (error,)) + trace
            print('####################################')
        self._setup.log.add_entry('Initialize', msg)

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._setup.scene.trigger_on_validate()


class InitializeTemplateAction(InitializeSetupAction):
    SHOW_IN_PARENT_INLINE = False

    _setup = flow.Parent()
    _asset = flow.Parent(3)


class MayaContextTools(flow.Object):
    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)


class OnValidateParams(flow.Object):
    ICON = 'rvs_valid'

    # update_shad_anim = flow.Param(True).ui(editor='bool')
    force_update_for_anim = flow.Param(True).ui(editor='bool')
    update_shad_render = flow.Param(True).ui(editor='bool')
    init_hair = flow.Param(True).ui(editor='bool')


class OpenSceneAction(flow.Action):
    ICON = "maya_setup"
    SHOW_IN_PARENT_INLINE = True

    _setup_parent = flow.Parent()

    def needs_dialog(self):
        return self._setup_parent.scene.maya_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._setup_parent.scene.maya_edit.get_buttons()
        self.message.set(self._setup_parent.scene.maya_edit.message.get())
        return buttons

    def run(self, button):
        return self._setup_parent.scene.maya_edit.run(button)


class OnBodyTemplateValidateParams(flow.Object):
    ICON = 'rvs_valid'

    update_setup = flow.Param(True).ui(editor='bool')


class ExportIntoSetupAction(RunJobAction):

    _setup = flow.Parent(3)
    _body_template = flow.Parent(2)

    publish_message = flow.SessionParam()
    show_console = RunJobAction.show_console

    CANCEL, OK = 'Cancel', 'Export'

    def _get_jobs(self, button):
        return self._setup.add_body_template_jobs

    def get_buttons(self):
        revision = self._body_template.scene.get_last_reversion()
        self.publish_message.set("Updated with body template \"%s\"" % revision.msg.split('\n', 1)[0].strip())
        self.message.set("You are about to export the current scene into %r" % self._setup.scene.path())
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


class BodyTemplate(AssetTask):

    ICON = 'body_template'

    asset = flow.Parent(2)
    _setup = flow.Parent()

    open_body_template = flow.Child(OpenSceneAction).ui(default=True)
    tools = flow.Child(BodyTemplateContextTools).ui(hidden=True)
    initialize = flow.Child(InitializeTemplateAction)
    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    scene = flow.Child(MayaTaskScene)
    on_validate_options = flow.Child(OnBodyTemplateValidateParams)

    log = flow.Child(EventLog).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.on_validate_options.update_setup.get():
            self._setup.initialize.run(self._setup.initialize.INIT_WITH_MOD_REF_TXT)

    def get_maya_context(self):
        return self.tools


class SetupMayaTaskScene(MayaTaskScene):

    ICON = 'maya_setup'


class Setup(AssetTask):

    ICON = 'setup'

    open_setup = flow.Child(OpenSceneAction).ui(default=True)

    body_template = flow.Child(BodyTemplate)
    scene = flow.Child(SetupMayaTaskScene)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeSetupAction)
    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    add_body_template_jobs = flow.Child(AddBodyTemplateJobs).ui(hidden=True)
    on_validate_options = flow.Child(OnValidateParams)

    goto_use_case = flow.Child(GotoUseCaseAction)

    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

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
            hair_task = self.asset.hair
            self.log.add_entry('Validate', 'Submitting Hair Scene and Stage creation.')
            hair_task.initialize.submit_from_setup_validation()

    def summary(self):
        return self.scene.summary()
