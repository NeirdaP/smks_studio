from smks_studio.flow.supa_nexus.dpa.file.product import Product
from smks_studio.flow.common.file.houdini import HoudiniScene
from smks_studio.flow.common.jobs.local_job import HoudiniLocalJob
from kabaret import flow


class MakeHoudiniProductJob(HoudiniLocalJob):
    _product = flow.Parent(2)

    do_publish = flow.BoolParam().ui(editable=False)
    make_prod_ready = flow.BoolParam().ui(editable=False)
    publish_message = flow.Param().ui(editable=False)

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())

        self._product.build(self, worker)

    def title(self):
        return "Make {} Job".format(self._product.type_name())


class HoudiniProduct(Product):
    TYPENAME = "Houdini"

    def pre_make_product(self):
        super(HoudiniProduct, self).pre_make_product()
        self.file.trash_local()

    def _injection_provider(self, slot_name, default_type):
        return HoudiniScene

    def get_make_product_job_type(self, for_source):
        return MakeHoudiniProductJob

    def _process_scene(self, job, worker):
        """
        Override this to setup the things you need
        :param job: job
        :param worker: worker
        """
        pass

    def save_and_publish(self, worker, job, default_message=None):
        from smks_studio.flow.common.dcc_scripts.houdini import utils as houdini_utils
        houdini_utils.save_file(str(self.file_path()))
        self._publish_from_job(worker, job, default_message)

    def build(self, job, worker):
        """
        One of the main methods, it is used in the initialisation process/job to build the file.
        Use worker to notify the progression of your build
        It's run in a hython process so you can use the hou module
        :param LocalJob job: the Job object describing and running the initialisation process
        :param worker.WorkerSession worker: Kabaret session which host the job
        """
        from smks_studio.flow.common.dcc_scripts.houdini import utils as houdini_utils

        super(HoudiniProduct, self).build(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, "Initializing Scene.")
        if source:
            houdini_utils.open_file(source.get_direct_read_path(), worker.message)
        else:
            houdini_utils.new_scene()

        worker.set_progress(2, STEPS, "Processing Scene.")
        self._process_scene(job, worker)

        worker.set_progress(2.5, STEPS, "Apply Hooks.")
        self._apply_hooks()

        worker.set_progress(3, STEPS, "Publishing Scene.")
        houdini_utils.save_file(product_file, worker.message)
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.make_prod_ready.get())
            self.file.touch()
