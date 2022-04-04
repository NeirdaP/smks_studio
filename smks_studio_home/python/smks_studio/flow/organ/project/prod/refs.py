import os
import logging

from kabaret import flow

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.browsing.browser import Browser, Entry
from smks_studio.flow.common.file.path import FolderMixin, AddFolderAction
from . import CreateFoldersAction, FolderExploreAction, ProdFolder, WorkFolder, WorkFolders


class FilmFolder(SmksObject, FolderMixin):
    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/preprod-du-concept-%C3%A0-lanimatique'

    ICON = 'folder'

    _parent = flow.Parent()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction)  # type: FolderExploreAction

    color_script = flow.Child(WorkFolder)  # type: WorkFolder
    shootingboard = flow.Child(WorkFolder)  # type: WorkFolder
    sound = flow.Child(ProdFolder)  # type: ProdFolder
    storyboard = flow.Child(WorkFolder)  # type: WorkFolder


class CreateRefFoldersAction(CreateFoldersAction):

    def run(self, button):
        super(CreateRefFoldersAction, self).run(button)
        self._parent.film.create_folders.run(button)


class Ref(SmksObject, FolderMixin):
    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/preprod-du-concept-%C3%A0-lanimatique'

    ICON = 'folder'

    _parent = flow.Parent()
    
    full_path = flow.Computed()

    create_folders = flow.Child(CreateFoldersAction).ui(hidden=True)
    explore = flow.Child(FolderExploreAction)

    film = flow.Child(FilmFolder)
    actors = flow.Child(WorkFolders)
    decors = flow.Child(WorkFolders)
    props = flow.Child(WorkFolders)
    typos = flow.Child(WorkFolders)

    def __init__(self, parent, name):
        super(Ref, self).__init__(parent, name)
        self._path = ''
        
    def compute_child_value(self, child_value):
        if child_value is self.full_path:
            self.full_path.set(self.path())
        else:
            super(Ref, self).compute_child_value(child_value)

    def path(self):
        return self._path

    def path_dirname(self):
        return os.path.dirname(self._path)

    def path_basename(self):
        return os.path.basename(self._path)

    def set_file_entry(self, entry):
        self._path = entry.full_path()


class Refs(Browser, FolderMixin):
    HELP_LINK = 'https://sites.google.com/supamonks.com/workflows/preprod-du-concept-%C3%A0-lanimatique'

    ICON = 'image'

    _parent = flow.Parent()

    add_folder = flow.Child(AddFolderAction)

    def __init__(self, parent, name):
        super(Refs, self).__init__(parent, name)
        path = os.path.join(self.path(), "ALL")
        if not os.path.exists(path):
            try:
                os.makedirs(path)
            except OSError as e:
                logging.getLogger("kabaret.smks_studio.prod").error(str(e))

    def _get_mapped_item_type(self, mapped_name):
        return Ref

    def add(self, name):
        path = self.path()
        os.makedirs(os.path.join(path, name))
        self.touch()

    def refresh_cache(self):
        self.clear()

        path = self.path()
        self._current_element_count = len(os.listdir(path))
        entry = Entry.from_path(path, path, '')
        content = entry.content(show_sequences=False)

        # content.sort(cmp=lambda a, b: a.basename < b.basename)
        for i, e in enumerate(e for e in content if e.is_dir()):
            attr_name = 'C%04i' % i
            self._entry_cache[attr_name] = e

    def columns(self):
        return ['Folder']

    def _fill_row_cells(self, row, item):
        row['Folder'] = item.path_basename()

    def _fill_row_style(self, style, item, row):
        pass

    def path_dirname(self):
        return os.path.normpath(self._parent.path() + '/..')

    def path_basename(self):
        return "REFS"

    def get_root_path(self):
        return os.path.join(self.path_dirname(), self.path_basename())
