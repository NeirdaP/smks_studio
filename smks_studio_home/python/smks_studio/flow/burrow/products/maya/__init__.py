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
        self._product.build(self, worker)


class MayaProduct(Product):

    FAMILY = "Maya"

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_make_product_job_type(self):
        return MakeMayaProductJob

    def _process_scene(self, job, worker):
        pass

    def _apply_hooks(self, job, worker):
        for hook in self.root().project().common_resources.hook_scripts.get_hooks(self):
            hook.apply(self)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
        
        super(MayaProduct, self).build(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')
        if source:
            maya_assets_module.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            maya_assets_module.open_new_scene(product_file, self.get_maya_settings(), worker.message)

        worker.set_progress(1, STEPS, 'Apply Hooks.')
        self._apply_hooks(job, worker)

        worker.set_progress(2, STEPS, 'Processing Scene.')
        self._process_scene(job, worker)

        worker.set_progress(3, STEPS, 'Publishing Scene.')
        maya_assets_module.save_scene(product_file, worker.message)
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()


class MayaBinaryProduct(MayaProduct):

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene
