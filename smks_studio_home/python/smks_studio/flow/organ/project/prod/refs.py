import os

from kabaret import flow

from ...file.path import FolderMixin, AddFolderAction
from . import CreateFoldersAction, FolderExploreAction, ProdFolder, WorkFolder, WorkFolders


class FilmFolder(flow.Object, FolderMixin):
    ICON = 'folder'

    _parent = flow.Parent()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction)

    color_script = flow.Child(WorkFolder)
    shootingboard = flow.Child(WorkFolder)
    sound = flow.Child(ProdFolder)
    storyboard = flow.Child(WorkFolder)


class CreateRefFoldersAction(CreateFoldersAction):

    def run(self, button):
        super(CreateRefFoldersAction, self).run(button)
        self._parent.film.create_folders.run(button)


class Ref(flow.Object, FolderMixin):
    ICON = 'folder'

    _parent = flow.Parent()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction).ui(hidden=True)

    film = flow.Child(FilmFolder)
    actors = flow.Child(WorkFolders)
    decors = flow.Child(WorkFolders)
    props = flow.Child(WorkFolders)
    typos = flow.Child(WorkFolders)


class Refs(flow.DynamicMap, FolderMixin):
    ICON = 'image'

    _parent = flow.Parent()

    add_folder = flow.Child(AddFolderAction)

    def __init__(self, parent, name):
        super(Refs, self).__init__(parent, name)
        if "ALL" not in self.mapped_names():
            self.add("ALL")

    @classmethod
    def mapped_type(cls):
        return Ref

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
        return os.path.normpath(self._parent.path() + '/../REFS')
