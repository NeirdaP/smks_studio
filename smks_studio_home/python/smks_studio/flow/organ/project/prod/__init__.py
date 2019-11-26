import os

from kabaret import flow

from ...file.browsing.browser import Browser, ExploreEditAction


class FolderExploreAction(ExploreEditAction):

    def _get_edited_path(self, button):
        return self._mng.parent.path()


class ProdFolderExploreAction(ExploreEditAction):

    def allow_context(self, context):
        return True

    def _get_edited_path(self, button):
        return self._mng.parent.path.get()

    def run(self, button):
        path = self._get_edited_path(button)
        if not os.path.isdir(path):
            self._mng.parent.initialize()
        super(ProdFolderExploreAction, self).run(button)


class ProdFolder(Browser):

    ICON = 'folder'

    _parent = flow.Parent()

    explore = flow.Child(ProdFolderExploreAction)

    def get_root_path(self):
        return os.path.normpath(self._parent.path() + '/' + self.name().upper())

    def initialize(self):
        path = self.path.get()
        if not os.path.isdir(path):
            os.makedirs(path)


class WorkFolder(ProdFolder):

    def initialize(self):
        super(WorkFolder, self).initialize()
        os.makedirs(os.path.join(self.path.get(), "SRC"))
        os.makedirs(os.path.join(self.path.get(), "OUT"))


class CreateFoldersAction(flow.Action):

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        for child in [child for child in dir(self._parent) if not child.startswith('_')]:
            child_attr = getattr(self._parent, child)
            if isinstance(child_attr, ProdFolder):
                child_attr.initialize()

    def allow_context(self, context):
        for child in [child for child in dir(self._parent) if not child.startswith('_')]:
            child_attr = getattr(self._parent, child)
            if isinstance(child_attr, ProdFolder):
                if not os.path.isdir(child_attr.path.get()):
                    return True
        return False

