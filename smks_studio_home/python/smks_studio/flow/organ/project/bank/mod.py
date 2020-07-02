"""
Mod (Modelisation) Module
"""

# lib imports

import kabaret.flow as flow
# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...action.maya_client_actions import (
    MayaContext, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction,
)
from ...event_log import EventLog

from ...utils.flow_utils import OnValidateOptions, ActionMirror, PublishAll
from ...jobs.local_job import MayaLocalJob
# smks_studio.organ imports


class InitializeModAction(flow.Action):

    ICON = 'init-file'
    
    CANCEL, OK, RESET = 'Cancel', 'Create', 'Reset'

    _mod_scene = flow.Parent()
    _mod = flow.Parent(2)

    def allow_context(self, context):
        return True

    def get_buttons(self):
        if self._mod_scene.exists.get():
            self.message.set('Mod Scene exists! Reset?')
            return [self.CANCEL, self.RESET]
        else:
            return [self.OK]

    def needs_dialog(self):
        if self._mod_scene.exists.get():
            return True
        else:
            return False
        
    def run(self, button):
        if button == self.CANCEL:
            return
        import smks_studio.flow.organ.organ_procs.utils as utils

        env = self.root().project().get_environment("Maya")
        filename = self._mod_scene.filename.get()
        file_content = env.empty_file_content(filename)
        utils.ensure_file_content(filename, file_content, add_to_reversion=True,
                                  force=button and 'Reset' in button)
        self._mod_scene.touch()
        self._mod.touch()
        return self.get_result(goto=self._mod.oid())


class MayaContextTools(MayaContext):

    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    initialize_missing_setup = flow.Param(True).ui(editor='bool').ui(label='Init Setup if it does not exists')


class OpenSceneAction(ActionMirror):

    ICON = "maya_mod"
    SHOW_IN_PARENT_INLINE = True

    _mod_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._mod_parent.scene.maya_edit


class ModMayaTaskScene(MayaTaskScene):

    ICON = 'maya_mod'
    initialize = flow.Child(InitializeModAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _mod = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self._mirrored = self._mod.scene.initialize


class ModUnitTest(MayaLocalJob):

    _mod = flow.Parent()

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

        scene_path = self._mod.scene.path()
        maya_module.open_scene(scene_path, self._mod.get_maya_settings_dict(), print_message)
        maya_module.make_mod_test_scene()

        self._mod.tools.add_to_BKSN.run('')
        self._mod.tools.supa_save.publish_message.set("UNIT TEST")
        self._mod.tools.supa_save.validate.set(True)
        self._mod.tools.supa_save.run(self._mod.tools.supa_save.OK)

    def _build_script(self):
        return "worker.job.run_job(worker)"


class Mod(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"

    ICON = 'mod'

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_mod = flow.Child(OpenSceneAction).ui(hidden=True, default=True)

    scene = flow.Child(ModMayaTaskScene)
    publish = flow.Child(PublishAll).ui(hidden=True)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams)
        log = flow.Child(EventLog).ui(hidden=True)
    _unit_test = flow.Child(ModUnitTest)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        
        do_init_setup = self.on_validate_options.initialize_missing_setup.get()
        if not do_init_setup:
            self.log.add_entry('Validate', 'Configured to not init setup.')
            return 
        
        setup = self.asset.setup
        if setup.scene.exists.get():
            self.log.add_entry('Validate', 'Setup already exists, nothing to do.')
        else:
            self.log.add_entry('Validate', 'Running Setup Initialization.')
            setup.scene.initialize.run(setup.scene.initialize.OK)

    def summary(self):
        return self.scene.summary()

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.run(InitializeModAction.RESET)

        logger.debug("Building")
        self._unit_test.submit().wait()

    def get_work_file(self):
        return self.scene
