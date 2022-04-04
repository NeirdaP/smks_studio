"""
Outputs Module
"""

# lib imports
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksMap, SmksObject
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.jobs.local_job import RunJobAction, MayaLocalJob, SingleRunningJobs
from smks_studio.flow.common.jobs.local_job import GoToLastJobAction

from .asset_task import AssetTask


class Output(File):
    _asset_task = flow.Parent()
    _asset = flow.Parent(3)

    def path(self):
        path = os.path.join(self.path_dirname(), self.path_basename())
        return path

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        return asset_type + asset_name + '_output.' + self.path_extension()


class FbxOutput(Output):
    ICON = 'fbx'

    def path_extension(self):
        return 'fbx'


class ObjOutput(Output):
    ICON = 'model'

    def path_extension(self):
        return 'obj'


class AnimExports(Output):
    _asset_task = flow.Parent(3)
    _asset = flow.Parent(5)

    anim_name = flow.Parent()

    def path(self):
        path = os.path.join(self.path_dirname(), self.path_basename())
        return path

    def path_basename(self):
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        return asset_type + self._asset.name() + '_' + self.anim_name.name() + '_anim.' + self.path_extension()


class AnimFbx(AnimExports):
    ICON = 'anim'

    def path_extension(self):
        return 'fbx'


class StudioLibMa(AnimExports):
    ICON = 'maya_anim'

    def path_extension(self):
        return 'ma'


class StudioLibJson(AnimExports):
    ICON = 'file'

    def path_extension(self):
        return 'json'


class AnimCycle(SmksObject, FolderMixin):
    ICON = 'anim'

    fbx = flow.Child(AnimFbx)  # type: AnimFbx
    studio_lib_ma = flow.Child(StudioLibMa)  # type: StudioLibMa
    studio_lib_json = flow.Child(StudioLibJson)  # type: StudioLibJson


class AnimOutputMap(SmksMap, FolderMixin):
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

    parent = flow.Parent(2)

    do_fbx = flow.BoolParam(True)
    do_obj = flow.BoolParam(True)
    do_anim = flow.BoolParam(True)

    def _configure_job(self, job, button):
        job.do_fbx.set(self.do_fbx.get())
        job.do_obj.set(self.do_obj.get())
        job.do_anim.set(self.do_anim.get())

    def run(self, button):
        self._get_jobs(button).unlock(5)
        super(SubmitMakeOutputsAction, self).run(button)
        self.parent.touch()

    def set_outputs(self, fbx=True, obj=True, anim=True):
        self.do_fbx.set(fbx)
        self.do_obj.set(obj)
        self.do_anim.set(anim)


class MakeOutputsJob(MayaLocalJob):

    output_task = flow.Parent(3)

    do_fbx = flow.BoolParam(True)
    do_obj = flow.BoolParam(True)
    do_anim = flow.BoolParam(True)

    validate = flow.Param(False).ui(editor='bool')

    def get_environment_namespace(self):
        from .setup import Setup
        return "Maya", self.output_task.asset.tasks.get_task_of_type(Setup).scene.get_environment_namespace()

    def run_job(self, worker):
        from .anim import Anim
        from .setup import Setup
        setup_scene = self.output_task.asset.tasks.get_task_of_type(Setup).scene.filename.get()
        fbx = self.output_task.fbx.filename.get()
        obj = self.output_task.obj.filename.get()

        if type(self.output_task.asset).__name__.rsplit('.', 1)[-1].upper() == 'CHAR':
            anim_scene = self.output_task.asset.tasks.get_task_of_type(Anim).scene.filename.get()
            anim_bank = self.output_task.anim
        else:
            self.output_task.make_outputs_group.submit.do_anim.set(False)
            anim_scene = None
            anim_bank = None

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        self.output_task.make_outputs(worker, maya_settings, anim_scene, setup_scene, fbx, obj, anim_bank)
        self.output_task.touch()
        
    def get_maya_settings(self):
        from .setup import Setup
        return self.output_task.asset.tasks.get_task_of_type(Setup).get_settings()


class MakeOutputsJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MakeOutputsJob


class MakeOutputsGroup(SmksObject):
    ICON = 'job'

    submit = flow.Child(SubmitMakeOutputsAction)  # type: SubmitMakeOutputsAction
    jobs = flow.Child(MakeOutputsJobs).ui(sort_by='Date', sort_order='desc', expanded=True)


class GoToLastUpdateJobAction(GoToLastJobAction):
    outputs = flow.Parent()

    def jobs_list(self):
        return [self.outputs.make_outputs_group.jobs]


class Outputs(AssetTask):
    ICON = 'output'

    asset = flow.Parent(2)

    fbx = flow.Child(FbxOutput)  # type: FbxOutput
    obj = flow.Child(ObjOutput)  # type: ObjOutput
    anim = flow.Child(AnimOutputMap).ui(columns_width=(40, 20), auto_fit=False, sort_by="Name", expanded=True)

    with flow.group("Pipe Stuff"):
        make_outputs_group = flow.Child(MakeOutputsGroup)  # type: MakeOutputsGroup
        log = flow.Child(EventLog).ui(hidden=True)
        last_job = flow.Child(GoToLastUpdateJobAction).ui(hidden=True)

    def make_outputs(self, worker, maya_settings, anim_scene, setup_scene, fbx, obj, anim_bank):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.rigging_anim import export_anim_file
        import shutil

        NB_STEPS = 6

        worker.set_progress(1, NB_STEPS, 'Open Setup')
        utils.open_scene(setup_scene, maya_settings, worker.message)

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

        worker.set_progress(4, NB_STEPS, 'Open Anim')
        utils.open_scene(anim_scene, maya_settings, worker.message)

        # .anim export
        if self.make_outputs_group.submit.do_anim.get():
            worker.set_progress(5, NB_STEPS, 'Make anim output')

            anim_outputs = anim_bank.mapped_names()
            folder_path = os.path.join(
                self.asset.project.assets.get_anim_bank_folder_path(),
                'UnityCycles',
                self.asset.name()
            )
            try:
                anims = os.listdir(folder_path)
            except Exception:
                worker.message("No Animation for %s asset" % self.asset.name)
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
                    anim_fbx.do_publish("Export from anim scene", True)
                    anim_ext = "animation.ma"

                    ma_file = anim.studio_lib_ma
                    ma_file.add_to_versioning()
                    shutil.copyfile(os.path.join(current_anim_path, anim_ext), ma_file.filename.get())
                    ma_file.do_publish("First version", True)

                    json_file = anim.studio_lib_json
                    json_file.add_to_versioning()
                    shutil.copyfile(os.path.join(current_anim_path, anim_ext), json_file.filename.get())
                    json_file.do_publish("First version", True)
