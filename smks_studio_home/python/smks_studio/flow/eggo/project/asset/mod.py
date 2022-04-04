"""
Mod (Modelisation) Module
"""
import os
# lib imports

import kabaret.flow as flow

from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.file.file import File, InjectFileAction
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
# smks_studio imports

from .asset_task import AssetTask, MayaTaskScene


class InitModJob(MayaLocalJob):
    _mod = flow.Parent(2)
    _project = flow.Parent(6)

    def get_environment_namespace(self):
        return "Maya", self._mod.scene.get_environment_namespace()

    def get_maya_settings(self):
        return self._project.get_settings()

    def run_job(self, worker):
        mod_scene = self._mod.scene
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        worker.message('INIT MOD : ')

        nb_steps = 2
        step = 0

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing scene.')

        mod_scene.add_to_versioning()
        self._mod.init_scene_with_fbx(maya_settings, self._mod.scene.path(), worker)

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing scene.')
        mod_scene.do_publish('Initialized', False)


class InitModJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitModJob


class InitializeModAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()
    _mod = flow.Parent(2)
    _tasks = flow.Parent(3)

    CANCEL, OK, FORCE_RESET = 'Cancel', 'Initialize', 'Force reset'

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Mod scene already exists. \nConfirm initialization ?')
            return [self.CANCEL, self.FORCE_RESET]
        self.message.set('Initialize Mod')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._mod.init_mod_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button == self.CANCEL:
            return
        if os.path.exists(self._scene.path()) and button != self.FORCE_RESET:
            return

        super(InitializeModAction, self).run(button)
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
    initialize = flow.Child(InitializeModAction)  # type: InitializeModAction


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
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.ARTIST)

    def run(self, button):
        import shutil
        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not src.upper().endswith(".ZTL"):
            self.set_error_message("%r is not a .ztl file</font>" % src)
            return self.get_result(close=False)
        if not os.path.isfile(src):
            self.set_error_message("%r is not a valid path</font>" % src)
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


class InjectObjFilesAction(InjectFileAction):
    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.ARTIST)

    def run(self, button):
        import shutil
        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not src.upper().endswith(".OBJ"):
            self.set_error_message("%r is not a .obj file</font>" % src)
            return self.get_result(close=False)
        if not os.path.isfile(src):
            self.set_error_message("%r is not a valid path</font>" % src)
            return self.get_result(close=False)
        if not self._file.is_versioned():
            self._file.add_to_versioning()
        shutil.copyfile(src, self._file.path())
        if self.publish.get():
            self._file.do_publish("Copy from %s" % os.path.basename(src), True)
        self._file.touch()
        self._file._mng.parent.touch()


class InjectFbxFilesAction(InjectFileAction):
    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.ARTIST)

    def run(self, button):
        import shutil
        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not src.upper().endswith(".FBX"):
            self.set_error_message("%r is not a .fbx file</font>" % src)
            return self.get_result(close=False)
        if not os.path.isfile(src):
            self.set_error_message("%r is not a valid path</font>" % src)
            return self.get_result(close=False)
        if not self._file.is_versioned():
            self._file.add_to_versioning()
        shutil.copyfile(src, self._file.path())
        if self.publish.get():
            self._file.do_publish("Copy from %s" % os.path.basename(src), True)
        self._file.touch()
        self._file._mng.parent.touch()


class OBJFromZbrushFile(File):
    ICON = 'file'

    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectObjFilesAction).ui(label='Inject obj file')

    def path_basename(self):
        asset_name = self._asset.name()
        task_name = 'Modeling'
        return asset_name + '_' + task_name + '_zbrush.obj'


class FBXFromMayaFile(File):
    ICON = 'fbx'

    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectFbxFilesAction).ui(label='Inject Fbx file')

    def path_basename(self):
        asset_name = self._asset.name()
        task_name = 'Modeling'
        return asset_name + '_' + task_name + '_maya.fbx'


class BaseRotopoFile(File):
    ICON = 'fbx'

    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectFbxFilesAction).ui(label='Inject Base Rotopology file')

    def path_basename(self):
        asset_name = self._asset.name()
        task_name = 'Modeling'
        return asset_name + '_' + task_name + '_baseRoto.fbx'


class CageBakeFile(File):
    ICON = 'fbx'

    _asset = flow.Parent(3)

    inject_file = flow.Child(InjectFbxFilesAction).ui(label='Inject Cage Bake file')

    def path_basename(self):
        asset_name = self._asset.name()
        task_name = 'Modeling'
        return asset_name + '_' + task_name + '_cageBake.fbx'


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
    high_poly_from_zbrush = flow.Child(OBJFromZbrushFile)  # type: OBJFromZbrushFile
    scene = flow.Child(ModMayaTaskScene)  # type: ModMayaTaskScene
    fbx_from_maya = flow.Child(FBXFromMayaFile)  # type: FBXFromMayaFile
    base_rotopology = flow.Child(BaseRotopoFile)  # type: BaseRotopoFile
    cage_bake = flow.Child(CageBakeFile)  # type: CageBakeFile
    publish = flow.Child(PublishAll)  # type: PublishAll

    init_mod_jobs = flow.Child(InitModJobs).ui(hidden=True)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams)  # type: OnValidateParams
        log = flow.Child(EventLog).ui(hidden=True)

    _unit_test = flow.Child(ModUnitTest)  # type: ModUnitTest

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

    def summary(self):
        return self.scene.summary()

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.run(InitializeModAction.FORCE_RESET)

        logger.debug("Building")
        self._unit_test.submit().wait()

    def get_work_file(self):
        return self.scene

    def init_scene_with_fbx(self, maya_settings, scene_path, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.utils import import_file

        utils.open_new_scene(scene_path, maya_settings, worker.message)
        utils.save_scene()

        fbx_path = self.high_poly_from_zbrush.path()

        try:
            import_file(fbx_path)
            utils.save_scene()
        except Exception:
            worker.message("Can't import FBX file")
