"""
Surfacing Module
"""
import os
# lib imports

import kabaret.flow as flow

from smks_studio.flow.common.browsing.browser import Browser

from .asset_task import AssetTask


class SurfacingMapsFolder(Browser):
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(SurfacingMapsFolder, self).__init__(parent, name)
        path = self.get_import_path() + '/textures_unity'
        os.makedirs(path)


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

    maps = flow.Child(SurfacingMapsFolder)  # type: SurfacingMapsFolder  # TODO: versionner les fichiers
