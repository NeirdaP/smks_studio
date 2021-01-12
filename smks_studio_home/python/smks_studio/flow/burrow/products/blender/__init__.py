# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.blender import BlenderScene

from smks_studio.flow.supa_nexus.dpa.file.product import Product


class MakeBlenderProductJob(BlenderJob):

    _product = flow.Parent(2)
    do_publish = flow.BoolParam(True)
    do_validate = flow.BoolParam(True)
    publish_message = flow.Param("")

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._product.build(self, worker)


class BlenderProduct(Product):

    FAMILY = 'Blender'

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_make_product_job_type(self):
        return MakeBlenderProductJob

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")

        if main_source:
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())
        utils.save_scene(filepath=self.file.working_path())

        try:
            message = job.publish_message.get()
        except AttributeError:
            message = ""
        if not message:
            message = "Initialize Product"
        self.file.do_publish(message, True)
