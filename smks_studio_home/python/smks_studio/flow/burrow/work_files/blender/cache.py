from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import FolderWork
from smks_studio.flow.burrow.products.images.render import \
    OpenWithAction, SendRenderToProdTracker, RenderFolder

from smks_studio.flow.common.file.file import Versionable


class FXCacheWork(FolderWork):
    FAMILY = 'Lighting'

    update_action = flow.Child(flow.Action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)

    def update_from_source(self, source):
        return

