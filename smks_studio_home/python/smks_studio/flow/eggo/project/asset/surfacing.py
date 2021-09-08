"""
Surfacing Module
"""
import os
# lib imports

import kabaret.flow as flow
# smks_studio.flow.organ imports

from .asset_task import AssetTask
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.eggo.work_files.substance import SubstanceWork
from smks_studio.flow.burrow.products.images import TexturesFolderProduct
from smks_studio.flow.common.browsing.browser import Browser
# smks_studio.organ imports


class SurfacingMapsFolder(Browser):
    _task = flow.Parent()

    def get_root_path(self):
        return self._task.path() + '/' + self.name()

    def exists(self):
        return os.path.exists(self.get_root_path())

    def ensure_folder_exists(self):
        if not self.exists():
            os.makedirs(self.get_root_path())


class Surfacing(AssetTask):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/surfacing"

    ICON = 'shad'

    asset = flow.Parent(2)

    maps = flow.Child(SurfacingMapsFolder)  # TODO: versionner les fichiers
