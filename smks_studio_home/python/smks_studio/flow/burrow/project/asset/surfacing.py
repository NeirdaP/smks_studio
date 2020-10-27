# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_studio.flow.burrow.products.images import TexturesFolderProduct

from .asset_task import AssetProductTask


class SurfacingTask(AssetProductTask):
    TYPE = 'Surfacing'

    _asset = flow.Parent(2)

    def get_default_product_type(self):
        return TexturesFolderProduct

    def get_default_product_name(self):
        try:
            return "%s-TexturesMap" % self._group.files_prefix()
        except AttributeError:
            return "%s-TexturesMap" % self._group.name()
