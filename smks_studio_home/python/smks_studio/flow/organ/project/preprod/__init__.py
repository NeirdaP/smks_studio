import os

from kabaret import flow

from ...file.path import FolderMixin
from ...file.browsing.browser import Browser, ExploreEditAction


class ProdFolder(Browser):

    ICON = 'folder'

    _parent = flow.Parent()

    def get_root_path(self):
        return os.path.normpath(self._parent.path() + '/' + self.name().upper())


class CreateFoldersAction(flow.Action):

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        for child in [child for child in dir(self._parent) if not child.startswith('_')]:
            child_attr = getattr(self._parent, child)
            if isinstance(child_attr, flow.Object):
                try:
                    os.makedirs(child_attr.path.get())
                except (OSError, AttributeError, TypeError):
                    pass


class FolderExploreAction(ExploreEditAction):

    def _get_edited_path(self, button):
        return self._mng.parent.path()


class Preprod(flow.Object, FolderMixin):
    ICON = 'folder'

    _parent = flow.Parent()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction).ui(hidden=True)

    mof = flow.Child(ProdFolder)
    planning = flow.Child(ProdFolder)
    prez = flow.Child(ProdFolder)
    reception = flow.Child(ProdFolder)
    scenario = flow.Child(ProdFolder)

    def path(self):
        return os.path.normpath(self._parent.path() + '/../PROD')
