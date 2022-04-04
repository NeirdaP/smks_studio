"""
Setup Module
"""

import os

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, OpenLibraryBrowserAction,
    AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction, AddVRAYSelectionSet
)
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from ...objectslib import cases

from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll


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

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        setup_scene = self._setup.scene
        mod_scene = self.get_mod_scene()
        asset = self._setup.asset

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())

        worker.message('INIT SETUP:')

        nb_steps = 3
        step = 0

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing scene.')

        setup_scene.add_to_versioning()

        option_act = self.get_option_actor()
        type_ref = self.get_type_actor()

        rigging_anim.init_setup_scene_with_mod(
            maya_settings, setup_scene.path(),
            mod_scene, asset, type_ref, option_act,  worker.message
        )

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing Scene.')
        setup_scene.do_publish('Initialized', True)

    def get_mod_scene(self):
        return self._setup.asset.mod.scene.get_valid_filename()

    def get_maya_settings(self):
        return self._setup.get_settings().get_maya_settings_dict()

    def get_option_actor(self):
        return self._setup.initialize.actorize.get()

    def get_type_actor(self):
        return self._setup.initialize.source.get()


class InitWithBodyTemplateJob(MayaLocalJob):
    _setup = flow.Parent(2)
    body_template_scene = flow.Param("").ui(editable=False)
    publish_message = flow.Param('')

    def get_environment_namespace(self):
        return "Maya", self._setup.scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        setup_scene = self._setup.scene
        body_template_scene = self.body_template_scene.get()
        publish_message = self.publish_message.get()
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())

        worker.set_progress(0, 1, 'Add Body Template %r.' % body_template_scene)

        rigging_anim.init_setup_with_body_template(
            maya_settings, body_template_scene, setup_scene.working_path(), worker.message
        )

        worker.set_progress(1, 2, 'Publishing.')
        setup_scene.do_publish(publish_message, False)
        worker.set_progress(2, 2, 'Done.')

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
    actorize = flow.Param(False).ui(editor='bool', hidden=True)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Setup scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Setup From')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        if self.source.get() == SetupSourceChoice.MOD_REF or self.source.get() == SetupSourceChoice.MOD:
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

        if os.path.exists(self._scene.path()) and button != self.OK_FORCE:
            return

        if self.source.get() == SetupSourceChoice.EMPTY:
            self.do_empty(button == self.OK_FORCE)
        elif self.source.get() == SetupSourceChoice.MOD_REF or self.source.get() == SetupSourceChoice.MOD:
            super(InitializeSetupAction, self).run(button)
        self._setup.touch()
        return self.get_result(goto=self._setup.oid())

    def do_empty(self, force=False):
        if not force and os.path.exists(self._scene.path()):
            return

        scene = self._scene
        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)
        scene.add_to_versioning()

        with open(filename, 'w') as fd:
            fd.write(file_content)

        scene.touch()


class TemplateSourceChoice(flow.values.ChoiceValue):

    EMPTY, MOD, MOD_REF = 'Empty', 'Mod', 'Mod Reference'
    CHOICES = [EMPTY, MOD, MOD_REF]

    @classmethod
    def default(cls):
        return cls.MOD_REF


class InitializeTemplateAction(InitializeSetupAction):
    ICON = 'init-file'

    source = flow.Param(TemplateSourceChoice.default(), TemplateSourceChoice)

    def _get_jobs(self, button):
        return self._setup.init_with_mod_jobs


class MayaContextTools(MayaContext):
    ICON = 'maya_tools'

    add_to_BKSN = flow.Child(AddToBKSNAction)  # type: AddToBKSNAction
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)  # type: RemoveFromBKSNAction
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)  # type: AddToStaticBKSNAction
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)  # type: RemoveFromStaticBKSNAction
    open_library = flow.Child(OpenLibraryBrowserAction)  # type: OpenLibraryBrowserAction
    add_VRay_selection_set = flow.Child(AddVRAYSelectionSet)  # type: AddVRAYSelectionSet


class OnSetupValidateParams(OnValidateOptions):
    ICON = 'rvs_valid'

    # update_shad_anim = flow.Param(True).ui(editor='bool')
    force_build_actor = flow.Param(True).ui(editor='bool')
    update_shad_render = flow.Param(True).ui(editor='bool')
    init_hair = flow.Param(True).ui(editor='bool')


class OpenSceneAction(ActionMirror):
    ICON = "maya_setup"
    SHOW_IN_PARENT_INLINE = True

    _setup_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._setup_parent.scene.maya_edit)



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
        revision = self._body_template.scene.get_history().mapped_items(page_size=2)[0]
        self.publish_message.set("Updated with body template \"%s\"" % revision.message.get().split('\n', 1)[0].strip())
        message = ["You are about to export the current scene into %r" % os.path.basename(self._setup.scene.path())]

        destination = self._setup.scene
        if os.path.exists(destination.path()):
            if destination.is_versioned():
                locker, has_lock = self._setup.scene.get_lock_info()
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

    export_into_setup = flow.Child(ExportIntoSetupAction)  # type: ExportIntoSetupAction


class BodyTemplateTaskScene(MayaTaskScene):

    ICON = 'maya_setup'
    initialize = flow.Child(InitializeTemplateAction)  # type: InitializeTemplateAction


class BodyTemplateTask(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/rigging#h.p_WvVeyiyJrhjJ"
    ICON = 'body_template'

    asset = flow.Parent(2)
    _setup = flow.Parent()

    open_body_template = flow.Child(OpenSceneAction).ui(default=True, hidden=True)
    tools = flow.Child(BodyTemplateContextTools).ui(hidden=True)
    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    scene = flow.Child(BodyTemplateTaskScene)  # type: BodyTemplateTaskScene
    on_validate_options = flow.Child(OnBodyTemplateValidateParams)  # type: OnBodyTemplateValidateParams

    log = flow.Child(EventLog).ui(hidden=True)

    def get_environment_namespace(self):
        return "Anim"

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.on_validate_options.update_setup.get():
            self._setup.initialize.source.set(SetupSourceChoice.BODY_TEMPLATE)
            self._setup.initialize.run(self._setup.initialize.OK)

    def get_context_node(self):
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
    initialize = flow.Child(InitializeSetupAction)  # type: InitializeSetupAction


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    source = flow.Param(SetupSourceChoice.default(), SetupSourceChoice).watched(True)
    actorize = flow.Param(True).ui(editor='bool', hidden=False)

    CANCEL, OK = 'Cancel', 'Ok'

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)

    def child_value_changed(self, child_value):
        if child_value is self.source:
            self._mirrored.source.set(self.source.get())
        else:
            super(InitializeShortcut, self).child_value_changed(child_value)


class SetupUnitTest(MayaLocalJob):

    _setup = flow.Parent()

    def run_job(self, worker):
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        from smks_studio.flow.common.dcc_scripts.maya import unit_test

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.organ.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._setup.scene.path()
        maya_module.open_scene(scene_path, self._setup.get_maya_settings_dict(), print_message)
        unit_test.make_setup_test_scene()

        self._setup.tools.supa_save.publish_message.set("UNIT TEST")
        self._setup.tools.supa_save.validate.set(True)
        self._setup.tools.supa_save.run(self._setup.tools.supa_save.OK)


class Setup(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/rigging"
    ICON = 'setup'

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_setup = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    body_template = flow.Child(BodyTemplateTask)  # type: BodyTemplateTask
    scene = flow.Child(SetupMayaTaskScene)  # type: SetupMayaTaskScene
    publish = flow.Child(PublishAll)  # type: PublishAll

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    init_with_mod_jobs = flow.Child(InitSetupWithModJobs).ui(hidden=True)
    init_with_body_template_jobs = flow.Child(InitWithBodyTemplateJobs).ui(hidden=True)
    on_validate_options = flow.Child(OnSetupValidateParams)  # type: OnSetupValidateParams

    goto_use_case = flow.Child(GotoUseCaseAction)  # type: GotoUseCaseAction

    log = flow.Child(EventLog).ui(hidden=True)
    _unit_test = flow.Child(SetupUnitTest)  # type: SetupUnitTest

    def get_context_node(self):
        return self.tools

    def get_environment_namespace(self):
        return "Anim"

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())

        if self.on_validate_options.force_build_actor.get():
            self.log.add_entry('Validate', 'Shad Anim scene already exists, forcing for-anim update.')
            self.asset.shad_anim.build_actor_group.submit.submit_from_setup()
        else:
            self.log.add_entry('Validate',
                               'Shad Anim scene already exists, foce for-anim update not requested: nothing to do.')

        if self.on_validate_options.update_shad_render.get():
            shad_render = self.asset.shad_render
            if not os.path.exists(shad_render.stage.path()):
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
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.source.set(SetupSourceChoice.default())
        self.initialize.run(InitializeSetupAction.RESET)

        logger.debug("Building")
        self._unit_test.submit().wait()

    def get_work_file(self):
        return self.scene
