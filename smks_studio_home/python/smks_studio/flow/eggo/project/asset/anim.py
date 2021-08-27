"""
Actor Module (Historically Shad Anim)
"""

# lib imports
import os

import kabaret.flow as flow
from smks_kabaret.flow import SmksMap, SmksAction, SmksObject

# kabaret.flow.objects imports
from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.jobs.local_job import GoToLastJobAction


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


class AnimOutput(File):

    _asset_task = flow.Parent()
    _asset = flow.Parent(4)

    _parent = flow.Parent(2)

    def path(self):
        path = os.path.join(self.path_dirname().replace(r'\Anim', ''), self.path_basename())
        return path

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        return asset_type + asset_name + '_output.' + self.path_extension()


class AnimFbx(AnimOutput):
    ICON = 'fbx'

    def path_extension(self):
        return 'fbx'


class AnimObj(AnimOutput):
    ICON = 'model'

    def path_extension(self):
        return 'obj'


class AnimExports(AnimOutput):
    ICON = 'anim'

    _asset_task = flow.Parent(3)
    _asset = flow.Parent(6)

    _parent = flow.Parent(4)

    _anim_name = flow.Parent()

    def path_extension(self):
        return 'fbx'

    def path(self):
        path = os.path.join(self.path_dirname().replace(r'\Anim', ''), self.path_basename())
        return path

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        return asset_type + asset_name + '_' + self._anim_name.name() + '_anim.' + self.path_extension()


class StudioLibMa(AnimExports):
    ICON = 'maya_anim'

    _asset_task = flow.Parent(3)
    _asset = flow.Parent(6)

    _parent = flow.Parent(4)

    def path_extension(self):
        return 'ma'


class StudioLibJson(AnimExports):
    ICON = 'file'

    _asset_task = flow.Parent(3)
    _asset = flow.Parent(6)

    _parent = flow.Parent(4)

    def path_extension(self):
        return 'json'


class AnimCycle(SmksObject, FolderMixin):
    ICON = 'anim'

    fbx = flow.Child(AnimExports)
    studio_lib_ma = flow.Child(StudioLibMa)
    studio_lib_json = flow.Child(StudioLibJson)


class AnimsOutputsMap(SmksMap, FolderMixin):
    ICON = 'anim'

    def mapped_type(cls):
        return AnimCycle

    def columns(self):
        return ['Name', 'Summary']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Summary'] = item.summary()

    def path_basename(self):
        return ''


class SubmitMakeOutputsAction(RunJobAction):

    _anim = flow.Parent(3)

    do_fbx = flow.BoolParam(True)
    do_obj = flow.BoolParam(True)
    do_anim = flow.BoolParam(True)

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        self._get_jobs(button).unlock(5)
        super(SubmitMakeOutputsAction, self).run(button)
        self._anim.touch()

    def set_all_outputs(self):
        self.do_fbx.set(True)
        self.do_obj.set(True)
        self.do_anim.set(True)


class MakeOutputsJob(MayaLocalJob):

    validate = flow.Param(False).ui(editor='bool')
    _task_group = flow.Parent(2)

    def get_environment_namespace(self):
        from .setup import Setup
        return "Maya", self._task_group.anim.asset.tasks.get_task_of_type(Setup).scene.get_environment_namespace()

    def run_job(self, worker):

        anim_scene = self._task_group.anim.scene.filename.get()
        fbx = self._task_group.anim.outputs.fbx.filename.get()
        obj = self._task_group.anim.outputs.obj.filename.get()
        anim_bank = self._task_group.anim.outputs.anim
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        self._task_group.anim.outputs.make_outputs(worker, maya_settings, anim_scene, fbx, obj, anim_bank)
        self._task_group.anim.outputs.touch()
        self._task_group.anim.touch()

    def get_maya_settings(self):
        return self._task_group.anim.get_settings()


class MakeOutputsJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MakeOutputsJob


class MakeOutputsGroup(SmksObject):

    ICON = 'job'

    anim = flow.Parent(2)

    submit = flow.Child(SubmitMakeOutputsAction)
    jobs = flow.Child(MakeOutputsJobs).ui(sort_by='Date', sort_order='desc', expanded=True)


class GoToLastUpdateJobAction(GoToLastJobAction):

    _anim_outputs = flow.Parent()

    def jobs_list(self):
        return [self._anim_outputs.make_outputs_group.jobs]


class AnimOutputs(SmksObject, FolderMixin):

    ICON = 'output'

    _task = flow.Parent()
    _asset = flow.Parent(3)

    fbx = flow.Child(AnimFbx)
    obj = flow.Child(AnimObj)
    anim = flow.Child(AnimsOutputsMap).ui(columns_width=(40, 20), auto_fit=False, sort_by="Name", expanded=True)

    clear_outputs = flow.Child(ClearOutputs)

    with flow.group("Pipe Stuff"):
        make_outputs_group = flow.Child(MakeOutputsGroup)
        log = flow.Child(EventLog).ui(hidden=True)
        last_job = flow.Child(GoToLastUpdateJobAction).ui(hidden=True)

    def make_outputs(self, worker, maya_settings, anim_scene, fbx, obj, anim_bank):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.rigging_anim import export_anim_file
        import shutil

        NB_STEPS = 4

        worker.set_progress(1, NB_STEPS, 'Open Anim')
        utils.open_scene(anim_scene, maya_settings, worker.message)

        # .fbx export
        if self.make_outputs_group.submit.do_fbx.get():
            worker.set_progress(2, NB_STEPS, 'Make fbx output')
            self.fbx.add_to_versioning()
            try:
                utils.export_fbx_file(fbx, worker.message)
            except Exception:
                import traceback
                worker.message("Error when exporting fbx : \n%s" % traceback.format_exc())
            self.fbx.do_publish("First version", True)

        # .obj export
        if self.make_outputs_group.submit.do_obj.get():
            worker.set_progress(3, NB_STEPS, 'Make obj output')
            self.obj.add_to_versioning()
            try:
                utils.export_obj_file(obj, worker.message)
            except Exception:
                import traceback
                worker.message("Error when exporting obj : \n%s" % traceback.format_exc())
            self.obj.do_publish("First version", True)

        # .anim export
        if self.make_outputs_group.submit.do_anim.get():
            anim_outputs = anim_bank.mapped_names()
            worker.set_progress(4, NB_STEPS, 'Make anim output')
            self.obj.add_to_versioning()
            folder_path = os.path.join(
                self._asset.project.assets.get_anim_bank_folder_path(),
                'UnityCycles',
                self._asset.name()
            )
            try:
                anims = os.listdir(folder_path)
            except Exception:
                worker.message("No Animation for %s asset" % self._asset.name)
            else:
                for current_anim in anims:
                    current_anim_path = os.path.join(folder_path, current_anim)
                    anim_name = current_anim.replace(".anim", "")
                    if anim_name not in anim_outputs:
                        anim_bank.add(anim_name, AnimCycle)
                    anim = anim_bank.get_mapped(anim_name)
                    anim_fbx = anim.fbx
                    anim_fbx.add_to_versioning()
                    try:
                        export_anim_file(
                            os.path.join(folder_path, current_anim),
                            anim_fbx.filename.get(),
                            [],
                            worker.message
                        )
                    except Exception:
                        import traceback
                        raise RuntimeError("Error when exporting anim : \n%s" % traceback.format_exc())
                    anim_fbx.do_publish("First version", True)
                    anim_ext = "animation.ma"

                    ma_file = anim.studio_lib_ma
                    ma_file.add_to_versioning()
                    shutil.copyfile(os.path.join(current_anim_path, anim_ext), ma_file.filename.get())
                    ma_file.do_publish("First version", True)

                    json_file = anim.studio_lib_json
                    json_file.add_to_versioning()
                    shutil.copyfile(os.path.join(current_anim_path, anim_ext), json_file.filename.get())
                    json_file.do_publish("First version", True)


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
    outputs = flow.Child(AnimOutputs)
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
