# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.alembic import AlembicArchive


class AlembicBaked(Product):
    FAMILY = 'Baked'

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive
