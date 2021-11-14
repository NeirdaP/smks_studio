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

    def update_from_source(self, source, wait_timeout=0):
        """
        :param source: can be a BaseProduct or work_file.BaseWork, it will be used as
        the main source of this product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        :return:
        """
        return
