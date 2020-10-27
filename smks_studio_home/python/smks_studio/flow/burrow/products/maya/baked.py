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

    def make_product(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
        maya_utils.open_scene(source.path(), self.get_maya_settings(), worker.message)

        worker.set_progress(1, 2, 'Baking Scene.')
        generate_alembic.generateAlembic(get_bksn_name(self._asset.name()), product_file)

        worker.set_progress(2, 2, 'Done.')
