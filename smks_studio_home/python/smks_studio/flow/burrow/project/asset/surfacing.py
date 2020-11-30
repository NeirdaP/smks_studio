# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_studio.flow.burrow.products.images import TexturesFolderProduct

from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.burrow.work_files.substance import SubstanceWork

from .asset_task import AssetProductTask


class SurfacingTask(AssetProductTask):
    TYPENAME = 'Surfacing'
    ICON = 'shad'

    _asset = flow.Parent(2)

    def available_product_types(self):
        return [TexturesFolderProduct]

    def get_default_product_type(self):
        return TexturesFolderProduct

    def available_work_types(self):
        return [SubstanceWork, BlenderWork]

    def get_default_work_type(self, for_basename=''):
        return SubstanceWork

    def get_default_product_name(self):
        return self._group.name()
