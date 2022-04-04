# lib imports

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, Jobs, RunJobAction

from smks_studio.flow.common.file.alembic import AlembicArchive

CFX_EXPORT_SET = "CFX_EXPORT"


class ExportCFXJob(MayaLocalJob):
    
    _group = flow.Parent(2)
    
    def get_log_filename(self):
        cfx_archive_path = self.get_cfx_archive()
        log_path = os.path.normpath(cfx_archive_path+'/../.log_files/.'+self.name()+'.log') # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        import smks_studio.flow.common.dcc_scripts.maya.bake as maya_bake

        cfx_scene = self.get_cfx_scene()
        cfx_archive_path = self.get_cfx_archive()
        cfx_archive_write_path = self.get_cfx_archive_write_path()
        cfx_set_patterns = self.get_cfx_set_patterns()
        start, end = self._group.cfx_task.get_range_with_preroll()

        NB_STEPS = 100
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Export...')

        messager = worker.message

        def progress_visitor(percent_progress):
            worker.set_progress(10 + percent_progress * 0.8, NB_STEPS, 'Alembic Baking...')

        messager('Export CFX to alembic archive %s' % (cfx_archive_write_path,))

        if not os.path.isdir(os.path.dirname(cfx_archive_write_path)):
            raise ValueError('The folder for cfx archive does not exists: %r' % (cfx_archive_path,))

        worker.set_progress(5, NB_STEPS, 'Opening CFX')
        maya_utils.open_scene(cfx_scene, maya_settings=None, messager=messager)

        worker.set_progress(8, NB_STEPS, 'Clean Reference')
        maya_utils.reap_references(messager)

        worker.set_progress(10, NB_STEPS, 'Bake')
        to_export = maya_utils.list_set_content(cfx_set_patterns)
        maya_utils.show(to_export)
        maya_bake.export_alembic_cache(cfx_archive_write_path, set_names=cfx_set_patterns, messager=messager,
                                       start=start, end=end, with_cams=False, progress_visitor=progress_visitor)

        worker.set_progress(95, NB_STEPS, 'Publishing')
        self._group.cfx_task.cfx_export.do_publish('(Re)Baked CFX', False)

    def get_cfx_scene(self):
        return self._group.cfx_task.cfx.get_valid_filename()

    def get_cfx_archive(self):
        return self._group.cfx_task.cfx_export.filename.get()
    
    def get_cfx_archive_write_path(self):
        # We must ensure it exists and is reversioned first!
        archive = self._group.cfx_task.cfx_export
        archive.add_to_versioning()
        return archive.get_direct_write_path()
    
    def get_cfx_set_patterns(self):
        return [CFX_EXPORT_SET+'*', '*:'+CFX_EXPORT_SET]
    
    def on_validated_cfx_archive(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.cfx_export.trigger_on_validate()


class SubmitExportCFXAction(RunJobAction):

    OK = 'Submit'
    
    def get_buttons(self):
        buttons = super(SubmitExportCFXAction, self).get_buttons()
        self.message.set('Confirm CFX Bake ?')
        return buttons
    
    def _configure_job(self, job, button):
        pass
            
    def run_without_confirm(self):
        self.run(self.OK)


class ExportCFXJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return ExportCFXJob

    def _update_stats(self, message):
        message.set('No Statistic for export cfx :/')


class ExportCFXGroup(SmksObject):

    ICON = 'job'

    cfx_task = flow.Parent()
    
    submit = flow.Child(SubmitExportCFXAction)  # type: SubmitExportCFXAction
    jobs = flow.Child(ExportCFXJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class CFXExportCache(AlembicArchive):
    pass
