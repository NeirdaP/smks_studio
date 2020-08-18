"""
CFX (Cloth FX) Module
"""
import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports

from smks_kabaret.flow import SmksAction
from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll

from ...objectslib import cases

# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module


class GotoWorkCaseAction(cases.GotoWorkCaseAction):
    CASE_CATEGORY = 'CFX'

    _cfx = flow.Parent()

    def _get_asset(self):
        return self._cfx.asset

    def _get_log(self):
        return self._cfx.log


class GotoUseCaseAction(cases.GotoUseCaseAction):
    CASE_CATEGORY = 'CFX'

    _cfx = flow.Parent()

    def _get_asset(self):
        return self._cfx.asset

    def _get_log(self):
        return self._cfx.log


class CfxSourceChoice(flow.values.ChoiceValue):

    EMPTY, MOD, MOD_REF = 'Empty', 'Mod', 'Mod Reference'
    CHOICES = [EMPTY, MOD, MOD_REF]

    @classmethod
    def default(cls):
        return cls.MOD_REF


class InitCFXSetupWithModJob(MayaLocalJob):
    _cfx = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.organ.organ_procs import assets as assets_module
        self._cfx.scene.add_to_versioning()
        setup_scene = self._cfx.scene.filename.get()
        mod_scene = self._cfx.asset.mod.scene.get_valid_filename()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 3

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing CFX Setup Scene.')
        assets_module.open_new_scene(setup_scene, maya_settings)
        worker.set_progress(2, NB_STEPS, 'Add Mod Scene.')
        assets_module.add_reference(mod_scene, 'mod')
        worker.set_progress(3, NB_STEPS, 'Save & Publish.')
        assets_module.save_maya_scene()
        self._cfx.scene.do_publish("Init With Mod Ref", False)

        self._cfx.scene.touch()
        self._cfx.touch()

    def get_maya_settings(self):
        return self._cfx.get_settings().get_maya_settings_dict()


class InitCFXSetupWithModJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCFXSetupWithModJob


class InitializeCFXAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()
    _cfx = flow.Parent(2)
    _asset = flow.Parent(4)

    source = flow.Param(CfxSourceChoice.default(), CfxSourceChoice)

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Cfx scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Cfx From')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_with_mod_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button == self.CANCEL:
            return

        if os.path.exists(self._scene.path()) and button != self.OK_FORCE:
            return

        if self.source.get() == CfxSourceChoice.EMPTY:
            self.do_empty(button == self.OK_FORCE)
        elif self.source.get() == CfxSourceChoice.MOD:
            self.do_init_from_mod(button == self.OK_FORCE)
        else:
            super(InitializeCFXAction, self).run(button)
        self._cfx.touch()
        return self.get_result(goto=self._cfx.oid())

    def do_empty(self, force=False):
        import smks_studio.flow.organ.organ_procs.utils as utils

        if not force and os.path.exists(self._scene.path()):
            return

        scene = self._scene
        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)
        utils.ensure_file_content(filename, file_content, add_to_reversion=True, force=force)
        scene.touch()

    def do_init_from_mod(self, force=False):
        if not force and os.path.exists(self._scene.path()):
            return

        mod_filename = self._asset.mod.scene.filename.get()
        cfx_filename = self._scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._asset.mod.scene.oid(),)
        publish_message = msg
        messager = logging.getLogger('kabaret.smks_studio.cfx').debug
        try:
            assets_module.update_cfx_setup(mod_filename, cfx_filename, publish_message, messager)
        except Exception as error:
            import traceback
            trace = traceback.format_exc()
            msg = ('ERROR %s:\n' % (error,)) + trace
        self._cfx.log.add_entry('Initialize', msg)

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._scene.trigger_on_validate()


class CreateCFXExportSetAction(SmksAction):

    def get_buttons(self):
        from smks_studio.flow.organ.project.film.fxs.cfx_export import CFX_EXPORT_SET
        self.message.set('This will create a %r selection set if needed.' % CFX_EXPORT_SET)
        return ['Go']

    def run(self, button):
        from smks_studio.flow.organ.project.film.fxs.cfx_export import CFX_EXPORT_SET
        import smks_studio.flow.organ.organ_procs.assets as maya_module

        maya_module.add_selection_to_set(CFX_EXPORT_SET)
        return self.get_result(close=True)


class CreateSkipAutoBSSetAction(SmksAction):

    def get_buttons(self):
        from smks_studio.flow.organ.project.film.fxs.cfx_scene import SKIP_AUTO_BS_SET
        self.message.set('This will create a %r selection set if needed.' % SKIP_AUTO_BS_SET)
        return ['Go']

    def run(self, button):
        from smks_studio.flow.organ.project.film.fxs.cfx_scene import SKIP_AUTO_BS_SET
        import smks_studio.flow.organ.organ_procs.assets as maya_module

        maya_module.add_selection_to_set(SKIP_AUTO_BS_SET)
        return self.get_result(close=True)


class MayaContextTools(MayaContext):
    add_to_export = flow.Child(CreateCFXExportSetAction)
    add_to_skip_auto_bs = flow.Child(CreateSkipAutoBSSetAction)


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _cfx_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._cfx_parent.scene.maya_edit


class CFXMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCFXAction)
    init_with_mod_jobs = flow.Child(InitCFXSetupWithModJobs).ui(hidden=True)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    source = flow.Param(CfxSourceChoice.default(), CfxSourceChoice)
    _cfx = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self._mirrored = self._cfx.scene.initialize

    def run(self, button):
        self._mirrored.source.set(self.source.get())
        super(InitializeShortcut, self).run(button)


class CFXSetup(AssetTask):
    ICON = 'cfx'

    asset = flow.Parent(2).ui(hidden=True)

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_cfx = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    scene = flow.Child(CFXMayaScene)
    publish = flow.Child(PublishAll)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    goto_use_case = flow.Child(GotoUseCaseAction)

    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            config = self.asset.asset_config
            config.has_cfx.set(True)

    def summary(self):
        return self.scene.summary()

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.SIMU]

    def get_work_file(self):
        return self.scene
