# lib imports

import kabaret.flow as flow
from .path import FileMixin, FolderMixin
from ..action.edit_action import ExploreEditAction
from ..utils.html import HtmlInfoLine


# kabaret.flow.objects imports
# smks_studio.flow.organ imports

# smks_studio imports


class File(flow.Object, FileMixin):

    ICON = 'file'

    filename = flow.Computed()
    exists = flow.Computed(cached=False).ui(editor='bool')

    explore = flow.Child(ExploreEditAction)
    
    def compute_child_value(self, child_value):
        if child_value == self.filename:
            self._compute_filename()
        elif child_value == self.exists:
            self._compute_exists()
        else:
            raise Exception('Not my ComputedValue, cannot compute it :/')

    def _compute_filename(self):
        self.filename.set(self.path())
    
    def _compute_exists(self):
        self.exists.set(self.path_exists())

    def summary(self):
        ret = HtmlInfoLine()
        if not self.exists.get():
            ret.add('File does not exists').red().bold()
        return ret.to_html()

class CreateFolderAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _CREATE_BUTTON = 'Create Folder'
    _folder = flow.Parent()
    
    def get_buttons(self):
        if self._folder.exists.get():
            self.message.set('Folder already exists!')
            return ['Close']
        self.message.set('Folder does not exists.')
        return [self._CREATE_BUTTON]
    
    def run(self, button):
        if button != self._CREATE_BUTTON:
            return self.get_result(close=True)
        
        self.message.set('Creating Path %r' % (self._folder.path()))
        self._folder.path_ensure_exists()
        self.message.set('Path created')

        self._folder.exists.touch()        
        return self.get_result(close=True)


class ExploreFolderEditAction(ExploreEditAction):
    
    def _get_edited_path(self, button):
        import os
        path = self._file.dirname.get()
        if not self._file.exists.get():
            path = os.path.dirname(path)
        return path.replace('/', '\\')


class Folder(flow.Object, FolderMixin):
    
    ICON = 'folder'

    dirname = flow.Computed()
    exists = flow.Computed(cached=False).ui(editor='bool')
    create = flow.Child(CreateFolderAction)
    explore = flow.Child(ExploreFolderEditAction)

    def compute_child_value(self, child_value):
        if child_value == self.dirname:
            self._compute_dirname()
        elif child_value == self.exists:
            self._compute_exists()
        else:
            raise Exception('Not my ComputedValue, cannot compute it :/')

    def _compute_dirname(self):
        self.dirname.set(self.path())
    
    def _compute_exists(self):
        self.exists.set(self.path_exists())

    def summary(self):
        ret = HtmlInfoLine()
        if not self.exists.get():
            ret.add('Folder does not exists').red().bold()
        return ret.to_html()
