# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject
# smks_studio.flow.organ imports

from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ....utils.python import get_call_script

from ..casted_task import CastedTaskMayaScene



def init_for_cfx_scene(worker, log_filename, maya_settings, for_cfx_scene, anim_archive_read_path, filter_attr_name, filter_attr_values):
    import smks_studio.flow.organ.organ_procs.assets as assets_module
    
    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Initializing For-CFX Scene.')
    assets_module.init_for_cfx_scene(
        maya_settings, for_cfx_scene, anim_archive_read_path, filter_attr_name, filter_attr_values, worker.message
    )

    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_for_cfx_scene()


class InitForCFXSceneJob(MayaLocalJob):
    _group = flow.Parent(2)
    _task = flow.Parent(3)

    def get_environment_namespace(self):
        return "Maya", self._task.cfx.get_environment_namespace()

    def get_log_filename(self):
        for_cfx_scene_path = self.get_for_cfx_scene()
        log_path = os.path.normpath(for_cfx_scene_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        for_cfx_scene = self.get_for_cfx_scene()
        anim_archive_read_path = self.get_anim_archive_read_path()
        filter_attr_name = 'smks_cfx_contexts'
        filter_attr_values = self.get_anim_filter_values()
        
        maya_settings = self.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_for_cfx_scene, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            for_cfx_scene=for_cfx_scene,
            anim_archive_read_path=anim_archive_read_path,
            filter_attr_name=filter_attr_name,
            filter_attr_values=filter_attr_values,
        )
        return def_script+'\n'+call_script
    
    def get_for_cfx_scene(self):
        return self._group.cfx_task.for_cfx.filename.get()

    def get_anim_archive_read_path(self):
        return self._group.cfx_task.shot.bake.archive.get_direct_read_path()
    
    def get_anim_filter_values(self):
        return [self._group.cfx_task._casting_item.namespace.get()]

    def get_maya_settings(self):
        return self._group.cfx_task.get_maya_settings_dict()
    
    def on_validated_for_cfx_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.for_cfx.trigger_on_validate()
        self._group.cfx_task.for_cfx.touch()
        self._group.cfx_task.touch()

class SubmitInitForCFXSceneAction(RunJobAction):
    
    def get_buttons(self):
        if self._parent.cfx_task.cfx.exists.get():
            self.message.set('Overwrite For-Cfx Scene ?')
            return ['Yes', 'No']
        else:
            self.message.set('Confirm For-Cfx Scene creation ?')
            return ['Yes', 'No']
    
    def _configure_job(self, job, button):
        pass
    
    def run(self, button):
        if button != 'Yes':
            return
        super(SubmitInitForCFXSceneAction, self).run(button)
            
    def run_without_confirm(self):
        self.run('Yes')
        
class InitForCFXSceneJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitForCFXSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for For-CFX scene init :/')

class InitForCFXSceneGroup(SmksObject):

    ICON = 'job'

    cfx_task = flow.Parent()
    
    submit = flow.Child(SubmitInitForCFXSceneAction)
    jobs = flow.Child(InitForCFXSceneJobs).ui(sort_by="Date", sort_order="desc")
        
class ForCFXScene(CastedTaskMayaScene):
    pass

