from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.burrow.products.images.render import \
    OpenWithAction, SendRenderToProdTracker, RenderFolder

from smks_studio.flow.common.file.file import Versionable


class FXCacheProduct(FolderProduct):

    FAMILY = 'Lighting'

    update_action = flow.Child(flow.Action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)

    @classmethod
    def type_name(cls):
        return 'FX Cache Product'

    def update_from_source(self, source):
        return
