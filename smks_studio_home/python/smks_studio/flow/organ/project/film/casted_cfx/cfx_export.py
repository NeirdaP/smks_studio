# lib imports

import os

import kabaret.flow as flow

# smks_studio.flow.organ imports

from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ....utils.python import get_call_script

from ..casted_task import CastedTaskAlembicArchive



def export_cfx(worker, log_filename, cfx_scene, cfx_archive_path, cfx_archive_write_path, cfx_set_patterns):
    import smks_studio.flow.organ.organ_procs.assets as assets_module
    
    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Exporting CFX Cache.')
    assets_module.export_cfx(cfx_scene, cfx_archive_path, cfx_archive_write_path, cfx_set_patterns, worker.message)

    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_cfx_archive()

class ExportCFXJob(MayaLocalJob):
    
    _group = flow.Parent(2)
    
    def get_log_filename(self):
        cfx_archive_path = self.get_cfx_archive()
        log_path = os.path.normpath(cfx_archive_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        cfx_scene = self.get_cfx_scene()
        cfx_archive_path = self.get_cfx_archive()
        cfx_archive_write_path = self.get_cfx_archive_write_path()
        cfx_set_patterns = self.get_cfx_set_patterns()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            export_cfx, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            cfx_scene=cfx_scene,
            cfx_archive_path = cfx_archive_path,
            cfx_archive_write_path=cfx_archive_write_path,
            cfx_set_patterns=cfx_set_patterns,
        )
        return def_script+'\n'+call_script
    
    def get_cfx_scene(self):
        return self._group.cfx_task.cfx.get_valid_filename()

    def get_cfx_archive(self):
        return self._group.cfx_task.cfx_export.filename.get()
    
    def get_cfx_archive_write_path(self):
        # We must ensure it exists and is reversionned first!
        archive = self._group.cfx_task.cfx_export
        archive.do_add_to_reversion()
        # THE SERVER CAN'T HANDLE TOO QUICK close/open :( so:
        print('---- PAUSING 2 SECONDS ---- (I know -___-)')
        import time
        time.sleep(2)
        return archive.get_direct_write_path()
    
    def get_cfx_set_patterns(self):
        return ['CFX_EXPORT',]
    
    def on_validated_cfx_archive(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.cfx_export.trigger_on_validate()
        
class SubmitExportCFXAction(RunJobAction):
    
    def get_buttons(self):
        self.message.set('Confirm CFX Bake ?')
        return ['Yes', 'No']
    
    def _configure_job(self, job, button):
        pass
    
    def run(self, button):
        if button != 'Yes':
            return
        super(SubmitExportCFXAction, self).run(button)
            
    def submit_from_cfx_scene_validation(self):
        self.run('Yes')
        
class ExportCFXJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return ExportCFXJob

    def _update_stats(self, message):
        message.set('No Statistic for export cfx :/')

class ExportCFXGroup(flow.Object):

    ICON = 'job'

    cfx_task = flow.Parent()
    
    submit = flow.Child(SubmitExportCFXAction)
    jobs = flow.Child(ExportCFXJobs).ui(sort_by="Date", sort_order="desc")
        
class CFXExportCache(CastedTaskAlembicArchive):
    pass
