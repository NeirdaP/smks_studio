"""
Mod (Modelisation) Module
"""
import os
# lib imports

import kabaret.flow as flow
# smks_studio.flow.organ imports

from smks_kabaret.flow import SmksAction

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction, AddVRAYSelectionSet
)
from smks_studio.flow.common.event_log import EventLog

from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.common.file.file import File, InjectFileAction
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
# smks_studio.organ imports


class InitializeModAction(flow.Action):

    ICON = 'init-file'
    
    CANCEL, OK, RESET = 'Cancel', 'Create', 'Reset'

    _mod_scene = flow.Parent()
    _mod = flow.Parent(2)

    def allow_context(self, context):
        return True

    def get_buttons(self):
        if os.path.exists(self._mod_scene.path()):
            self.message.set('Mod Scene exists! Reset?')
            return [self.CANCEL, self.RESET]
        else:
            return [self.OK]

    def needs_dialog(self):
        if os.path.exists(self._mod_scene.path()):
            return True
        else:
            return False
        
    def run(self, button):
        if button == self.CANCEL:
            return

        env = self.root().project().get_environment("Maya")

        scene = self._mod_scene
        filename = scene.path()
        file_content = env.empty_file_content(filename)
        scene.add_to_versioning()

        scene.lock()
        with open(filename, 'w') as fd:
            fd.write(file_content)
        scene.do_publish('Initialisation', False)

        self._mod_scene.touch()
        self._mod.touch()
        return self.get_result(goto=self._mod.oid())


class MayaContextTools(MayaContext):

    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)
    add_VRay_selection_set = flow.Child(AddVRAYSelectionSet)


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    initialize_missing_setup = flow.Param(True).ui(editor='bool').ui(label='Init Setup if it does not exists').watched()

    def child_value_changed(self, child_value):
        self.touch()


class OpenSceneAction(ActionMirror):

    ICON = "maya_mod"
    SHOW_IN_PARENT_INLINE = True

    _mod_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._mod_parent.scene.maya_edit)


class ModMayaTaskScene(MayaTaskScene):

    ICON = 'maya_mod'
    initialize = flow.Child(InitializeModAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _mod = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._mod.scene.initialize)


class ModUnitTest(MayaLocalJob):

    _mod = flow.Parent()

    def run_job(self, worker):
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        from smks_studio.flow.common.dcc_scripts.maya import unit_test

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.organ.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._mod.scene.path()
        maya_module.open_scene(scene_path, self._mod.get_maya_settings_dict(), print_message)
        unit_test.make_mod_test_scene()

        self._mod.tools.add_to_BKSN.run('')
        self._mod.tools.supa_save.publish_message.set("UNIT TEST")
        self._mod.tools.supa_save.validate.set(True)
        self._mod.tools.supa_save.run(self._mod.tools.supa_save.OK)


class InjectZtlFilesAction(InjectFileAction):

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST)

    def run(self, button):
        import shutil
        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not src.endswith(".ZTL"):
            self.message.set("<font color='#AA5555'>%r is not a .ztl file</font>" % src)
            return self.get_result(close=False)
        if not os.path.isfile(src):
            self.message.set("<font color='#AA5555'>%r is not a valid path</font>" % src)
            return self.get_result(close=False)
        if not self._file.is_versioned():
            self._file.add_to_versioning()
        shutil.copyfile(src, self._file.path())
        if self.publish.get():
            self._file.do_publish("Copy from %s" % os.path.basename(src), True)
        self._file.touch()
        self._file._mng.parent.touch()


class ZTLFile(File):

    inject_file = flow.Child(InjectZtlFilesAction).ui(label='Inject ZTL file')
    _asset = flow.Parent(2)

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        task_name = 'Modeling'
        return asset_type + '_' + asset_name + '_' + task_name + '.ZTL'

    """def compute_child_value(self, child_value):
        if child_value is self.filename:
            path = self.path().replace('files', '')
            asset_name = self._asset.name()
            asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
            self.filename.set(path + asset_type + '_' + asset_name + '_Mod.ZTL')
        elif child_value is self.local_file:
            self.local_file.set(self.local_path())
        else:
            super(File, self).compute_child_value(child_value)"""


class Mod(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"

    ICON = 'mod'

    # TODO: retake functions here
    # initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    # open_mod = flow.Child(OpenSceneAction).ui(hidden=True, default=True)

    files = flow.Child(ZTLFile)
    publish = flow.Child(PublishAll)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams)
        log = flow.Child(EventLog).ui(hidden=True)
    _unit_test = flow.Child(ModUnitTest)

    def get_context_node(self):
        return self.tools

    def on_validate(self, rvs_file):
        """
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        """
        do_init_setup = self.on_validate_options.initialize_missing_setup.get()
        if not do_init_setup:
            self.log.add_entry('Validate', 'Configured to not init setup.')
            return 

        setup = self.asset.setup
        if os.path.exists(setup.scene.path()):
            self.log.add_entry('Validate', 'Setup already exists, nothing to do.')
        else:
            self.log.add_entry('Validate', 'Running Setup Initialization.')
            setup.scene.initialize.run(setup.scene.initialize.OK)

    # TODO: is it useful ?
    def summary(self):
        return

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.run(InitializeModAction.RESET)

        logger.debug("Building")
        self._unit_test.submit().wait()

    # TODO: is it useful ?
    def get_work_file(self):
        return
