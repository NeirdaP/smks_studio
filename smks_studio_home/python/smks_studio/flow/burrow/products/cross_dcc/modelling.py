# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.supa_nexus.dpa.file.product import Product


class ModAlembic(Product):
    SET_NAME = "mod_output"
    TYPENAME = "ModOutput"

    export_origin = flow.Param("Maya").ui(editable=False)
    scale_info = flow.Param(1.0).ui(editable=False)

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def get_make_product_job_type(self, for_source):
        from ..maya import MakeMayaProductJob

        if not for_source:
            raise ValueError("Cannot determine process type without source input")
        source_path = for_source.file_path()
        if source_path.endswith('.ma'):
            return MakeMayaProductJob
        raise ValueError("Cannot process file source {}".format(source_path))

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def maya_pre_build_work(self):
        """
        Function called before exporting the alembic
        """
        return

    def build_from_maya(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        maya_utils.reap_references(worker.message)
        self.maya_pre_build_work()
        worker.set_progress(1, 2, 'Baking Scene.')

        objects = self.get_objects_to_export()

        generate_alembic.export_alembic(product_file, objects_list=objects, root=False)

    def get_objects_to_export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        bksn_set_name = maya_utils.find_backward_compatible_set(self._asset.get_bksn_set_name())
        mod_output_set_name = maya_utils.find_backward_compatible_set(self.SET_NAME)
        objects = maya_utils.list_set_content(bksn_set_name) + \
            maya_utils.list_set_content(mod_output_set_name)
        return objects

    def build(self, job, worker):

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        if isinstance(job, MayaLocalJob):
            self.build_from_maya(job, worker)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation",
                                 job.make_prod_ready.get())
            self.touch()




