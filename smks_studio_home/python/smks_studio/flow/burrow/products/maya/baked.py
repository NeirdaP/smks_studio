# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from smks_studio.flow.common.file.alembic import AlembicArchive

from . import MayaProduct


class MayaAlembicBaked(MayaProduct):
    FAMILY = 'Bake'

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def make_product(self, job, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Initializing Scene.')
        maya_assets_module.open_scene(source.path(), self.get_maya_settings(), worker.message)
