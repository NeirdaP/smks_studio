# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob


class MakeMayaProductJob(MayaLocalJob):

    _product = flow.Parent(2)

    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._product.make_product(self, worker)


class MayaProduct(Product):

    FAMILY = "Maya"

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_make_product_job_type(self):
        return MakeMayaProductJob

    def make_product(self, job, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
        
        super(MayaProduct, self).make_product(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Initializing Scene.')
        if source:
            maya_assets_module.open_scene(source.path(), self.get_maya_settings(), worker.message)
        else:
            maya_assets_module.open_new_scene(product_file, self.get_maya_settings(), worker.message)

        worker.set_progress(1, 2, 'Initializing Scene.')
        maya_assets_module.save_scene_as(product_file, worker.message)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", True)

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()


class MayaBinaryProduct(MayaProduct):

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene
