# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob


class BuildMayaWorkJob(MayaLocalJob):

    _work = flow.Parent(2)

    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build_work(self, worker)


class MayaWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_build_work_job_type(self):
        return BuildMayaWorkJob

    def build_work(self, job, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.burrow.dcc_scripts.maya.generate_alembic import listAllMsh

        super(MayaWork, self).build_work(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(1, 2, 'Initializing Scene.')
        if source:
            maya_assets_module.open_scene(source.path(), self.get_maya_settings(), worker.message)
            for input in self._task.inputs.mapped_items():
                print(input, input.name())
                if isinstance(input, ProductRefInput):
                    product = input.product.get()
                    if isinstance(product, TexturesFolderProduct):
                        texture_path = product.folder.path()
                        maya_assets_module.repath_path(texture_path, worker.message)
        else:
            maya_assets_module.open_new_scene(product_file, self.get_maya_settings(), worker.message)

        maya_assets_module.select(listAllMsh())
        maya_assets_module.add_selection_to_set("%s_BKSN" % self._asset.name(), worker.message)

        maya_assets_module.save_scene_as(product_file, worker.message)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()


class MayaBinaryWork(MayaWork):

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene
