# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.alembic import AlembicArchive

from . import MayaProduct


class MayaAlembicBaked(MayaProduct):

    FAMILY = 'Bake'

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
        maya_utils.open_new_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        maya_utils.reap_references(worker.message)
        worker.set_progress(1, 2, 'Baking Scene.')
        generate_alembic.generateAlembic(self._asset.name(), get_bksn_name(self._asset.name()), product_file)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())


class MayaAlembicGPUCache(MayaProduct):

    FAMILY = 'GPUCache'

    def type_name(cls):
        return "Maya GPU Cache"

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name, export_gpu_cache
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
        maya_utils.open_new_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        maya_utils.reap_references(worker.message)
        worker.set_progress(1, 2, 'Baking Scene.')
        export_gpu_cache(product_file, messager=worker.message)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())
