import os

from kabaret import flow

from ...file.path import FolderMixin, AddFolderAction

from . import CreateFoldersAction, FolderExploreAction, ProdFolder, WorkFolder


class Prod(flow.Object, FolderMixin):
    ICON = 'folder'

    _parent = flow.Parent()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction)

    mof = flow.Child(ProdFolder)
    planning = flow.Child(WorkFolder)
    prez = flow.Child(ProdFolder)
    reception = flow.Child(ProdFolder)
    scenario = flow.Child(ProdFolder)


class Prods(flow.DynamicMap, FolderMixin):
    ICON = 'prod'

    _parent = flow.Parent()

    add_folder = flow.Child(AddFolderAction)

    def __init__(self, parent, name):
        super(Prods, self).__init__(parent, name)
        if "ALL" not in self.mapped_names():
            self.add("ALL")

    @classmethod
    def mapped_type(cls):
        return Prod

    def add(self, name):
        path = self.path()
        os.makedirs(os.path.join(path, name))
        self.touch()
        return self.get_mapped(name)

    def mapped_names(self, page_num=0, page_size=None):
        path = self.path()
        if not os.path.exists(path):
            os.makedirs(path)
        return sorted(item for item in os.listdir(path) if not item.startswith('_')
                      and os.path.isdir(os.path.join(path, item)))

    def path(self):
        return os.path.normpath(self._parent.path() + '/../PROD')
