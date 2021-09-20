"""
Mod (Modelisation) Module
"""
import os
# lib imports

import kabaret.flow as flow
# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog

from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.common.file.file import File, InjectFileAction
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
        if not src.upper().endswith(".ZTL"):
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
    
    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectZtlFilesAction).ui(label='Inject ZTL file')

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        task_name = 'Modeling'
        return asset_type + '_' + asset_name + '_' + task_name + '.ztl'


class InjectFbxFilesAction(InjectFileAction):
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
        if not src.upper().endswith(".FBX"):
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


class FBXFile(File):
    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectFbxFilesAction).ui(label='Inject Fbx file')

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        task_name = 'Modeling'
        return asset_type + '_' + asset_name + '_' + task_name + '.fbx'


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

        self._mod.tools.supa_save.publish_message.set("UNIT TEST")
        self._mod.tools.supa_save.validate.set(True)
        self._mod.tools.supa_save.run(self._mod.tools.supa_save.OK)


class Mod(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"

    ICON = 'mod'

    asset = flow.Parent(2)

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_mod = flow.Child(OpenSceneAction).ui(hidden=True, default=True)

    ztl_files = flow.Child(ZTLFile).ui(label='Ztl files')
    fbx_files = flow.Child(FBXFile)
    scene = flow.Child(ModMayaTaskScene)
    publish = flow.Child(PublishAll)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams)
        log = flow.Child(EventLog).ui(hidden=True)

    _unit_test = flow.Child(ModUnitTest)


    def on_validate(self, rvs_file):
        from .setup import Setup

        do_init_setup = self.on_validate_options.initialize_missing_setup.get()
        if not do_init_setup:
            self.log.add_entry('Validate', 'Configured to not init setup.')
            return

        setup = self.asset.tasks.get_task_of_type(Setup)
        print('SETUP : ', setup)
        if os.path.exists(setup.scene.path()):
            self.log.add_entry('Validate', 'Setup already exists, nothing to do.')
        else:
            self.log.add_entry('Validate', 'Running Setup Initialization.')
            job = setup.init_with_mod_jobs.create_job()
            job.submit()
            setup.init_with_mod_jobs.touch()

        # TODO: add shader task init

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
