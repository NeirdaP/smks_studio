from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import FolderWork
from smks_studio.flow.burrow.products.images.render import \
    OpenWithAction, SendRenderToProdTracker, RenderFolder

from smks_studio.flow.common.file.file import Versionable

import shutil


class FXCacheWork(FolderWork):
    FAMILY = 'Lighting'

    update_action = flow.Child(flow.Action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)

    @classmethod
    def type_name(cls):
        return 'FX Cache Work'

    def update_from_source(self, source, wait_timeout=0):
        """
        :param source: can be a BaseProduct or work_file.BaseWork, it will be used as
        the main source of this product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        :return:
        """
        return

    def on_validate(self, file):
        from smks_studio.flow.common.file.file import Folder
        if isinstance(file, Folder):
            shutil.copytree(file.get_direct_read_path(), file.path(), dirs_exist_ok=True)

    def build(self, job, worker):
        self.file.add_to_versioning()

