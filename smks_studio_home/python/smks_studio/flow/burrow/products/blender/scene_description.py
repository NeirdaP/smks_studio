# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.json import JsonFile
from kabaret import flow


class AttributesJsonProduct(MayaProduct):

    FAMILY = 'Attributes'
    asset = flow.Parent(4)

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):

        source = self.main_source.get()
        product_file = self.file.path()
        asset = self.asset
