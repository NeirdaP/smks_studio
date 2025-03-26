# lib imports

import glob
import os
import shutil
import logging

import kabaret.flow as flow

import smks_kabaret.flow as smks_flow

from .entry import Entry
from smks_studio.flow.common.file import url_to_path

# smks_studio.flow.neopipe imports
from smks_studio.flow.common.action.edit_action import \
    ExploreEditAction, ExtensionBasedEditAction, TextEditorsAction
from smks_studio.flow.common.action.images import PDPlayer, MrViewer
from smks_studio.flow.common.action.video import VLC, QuickTime, MediaPlayerClassic, ConvertVideoAction

from ..file.path import FolderMixin
from ..file.image import MakeTXUIAction


class ExploreBrowserAction(ExploreEditAction):

    def _get_edited_path(self, button):
        browser = self._file
        path = browser.get_root_path()
        return path


class _ConnectFileToFolderConnectAction(flow.ConnectAction):
    
    ACTION_NAME = '!!!ABSTRACT CLASS!!!'
    
    _browser = flow.Parent()

    def filter_url(self, urls):
        urls = [url_to_path(url.replace('file:', '')) for url in urls]
        return [url for url in urls if os.path.exists(url)]

    def accept_label(self, objects, urls):
        urls = self.filter_url(urls)
        if urls:
            return '%s %i File(s) here' % (self.ACTION_NAME, len(urls))
        return None

    def run(self, objects, urls):
        urls = self.filter_url(urls)
        self._do_it(urls)

    def _do_it(self, urls):
        raise NotImplementedError


class CopyFileToFolderConnectAction(_ConnectFileToFolderConnectAction):

    ACTION_NAME = 'Copy'

    def _do_it(self, urls):
        for path in urls:
            self._browser.copy_file_here(path)
        self._browser.refresh_cache()
        self._browser.touch()


class MoveFileToFolderConnectAction(_ConnectFileToFolderConnectAction):
    
    ACTION_NAME = 'Move /!\\'

    def _do_it(self, urls):
        for path in urls:
            self._browser.move_file_here(path)
        self._browser.refresh_cache()
        self._browser.touch()


class CreateSubfolderAction(flow.Action):
    ICON = "folder_tree"
    _browser = flow.Parent()
    
    folder_name = flow.Param('SubFolder')

    def get_buttons(self):
        return ['Create']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        if button != 'Create':
            self.message.set('Unknow button %r' % (button,))
            return self.get_result(close=False)
        
        path = self._browser.get_import_path()+'/'+self.folder_name.get()
        if os.path.exists(path):
            self.message.set('The path %s already exists!' % (path,))
            return self.get_result(close=False)
        os.makedirs(path) 
        self._browser.touch()


class InitializeFolderAction(flow.Action):
    ICON = "create_folder"
    _browser = flow.Parent()

    def allow_context(self, context):
        destination_folder = self._browser.path()
        return not os.path.isdir(destination_folder)

    def needs_dialog(self):
        return False

    def run(self, button):
        path = self._browser.get_import_path()
        if os.path.exists(path):
            return
        os.makedirs(path)
        self._browser.touch()


class ImportFileAction(flow.Action):

    ICON = 'pull'

    _dest_directory = flow.Parent()
    last_directory = flow.Param('').ui(hidden=True)

    def __init__(self, parent, name):
        super(ImportFileAction, self).__init__(parent, name)
        if not self.last_directory.get():
            try:
                user_path = os.environ["USERPROFILE"]
            except KeyError:
                user_path = os.path.expanduser('~')
            self.last_directory.set(user_path)

    def allow_context(self, context):
        destination_folder = self._dest_directory.path()
        return destination_folder and (os.path.isdir(destination_folder) or not os.path.exists(destination_folder))

    def needs_dialog(self):
        return False

    def run(self, button):
        from qtpy import QtWidgets

        filename, ok = QtWidgets.QFileDialog.getOpenFileName(None, "Import File",  self.last_directory.get())
        if ok is not False and filename:
            if os.path.exists(filename):
                self.last_directory.set(os.path.dirname(filename))
            self._dest_directory.copy_file_here(filename)
            self._dest_directory.refresh_cache()
            self._dest_directory.touch()


class BrowserMakeTXUIAction(MakeTXUIAction):

    _item = flow.Parent()
    source = flow.SessionParam('').ui(editable=False)
    destination = flow.SessionParam('').ui(editable=False)

    def get_buttons(self):
        path = self._item.path()
        self.source.set(path)
        self.destination.set(os.path.join(path, 'exported'))
        return super(BrowserMakeTXUIAction, self).get_buttons()

    def allow_context(self, context):
        path = self._item.path()
        return os.path.isdir(path)


class Browser(smks_flow.SmksDynamicMap):

    ICON = "folder"

    _show_sequences = flow.Param(True).ui(editor='bool').ui(hidden=True)
    create = flow.Child(InitializeFolderAction)
    create_subfolder = flow.Child(CreateSubfolderAction)
    explore = flow.Child(ExploreBrowserAction)
    import_file = flow.Child(ImportFileAction)
    make_tx = flow.Child(BrowserMakeTXUIAction)

    _copy_file_here = flow.Child(CopyFileToFolderConnectAction)
    _move_file_here = flow.Child(MoveFileToFolderConnectAction)
    
    _path = flow.Computed()

    @classmethod
    def mapped_type(cls):
        return BrowserItem

    def __init__(self, parent, name):
        super(Browser, self).__init__(parent, name)
        self._entry_cache = {}
        self._current_element_count = 0

    def __len__(self):
        """
        avoid refresh cache while we just asking number of items
        """
        self.ensure_cache_is_updated()
        return len(self._entry_cache)

    def path(self):
        return self._path.get()

    def get_root_path(self):
        '''
        Subclasses must implemented this and return the path to browse.
        '''
        raise NotImplementedError()

    def rvs_path(self):
        return self.path().replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/')

    def compute_child_value(self, child_value):
        if child_value == self._path:
            self._path.set(self.get_root_path())
        else:
            super(Browser, self).compute_child_value(child_value)

    def refresh_cache(self):
        self.clear()
        path = self.path()
        self._current_element_count = len(os.listdir(path))
        entry = Entry.from_path(path, path, '')
        content = entry.content(show_sequences=self._show_sequences.get())

        # content.sort(cmp=lambda a, b: a.basename < b.basename)
        for i, e in enumerate(content):
            attr_name = 'C%04i' % (i,)
            self._entry_cache[attr_name] = e

    def ensure_cache_is_updated(self):
        if not os.path.exists(self.path()):
            return
        if self._current_element_count != len(os.listdir(self.path())):
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entry_cache.keys()

    def mapped_names(self, page_num=0, page_size=None):
        self.ensure_cache_is_updated()
        return sorted(self._entry_cache.keys())

    def _configure_child(self, child):
        child.set_file_entry(self._entry_cache[child.name()])

    def columns(self):
        return ['File', 'Modif. Date']

    def _fill_row_cells(self, row, item):
        from time import strftime, gmtime
        from smks_studio.flow.common.file.file import File

        row['File'] = item.display_name.get()
        modif = File.file_modification_date(item.full_path.get())
        if modif:
            modif = strftime("%d %b %Y %H:%M:%S", gmtime(modif))
        else:
            modif = 'x'
        row['Modif. Date'] = modif

    def _fill_row_style(self, style, item, row):
        super(Browser, self)._fill_row_style(style, item, row)
        if not os.path.exists(item.full_path.get()):
            style['icon'] = 'dead_file'

    def _get_mapped_item_type(self, mapped_name):
        if self._entry_cache[mapped_name].is_seq():
            return SeqItem

        elif self._entry_cache[mapped_name].is_dir():
            return DirItem

        else:
            return FileItem

    def get_import_path(self):
        return self.path()

    def prepare_destination_path(self, path, subfolder=''):
        dst = self.get_import_path()
        if subfolder:
            dst = os.path.join(dst, subfolder)
        try:
            os.makedirs(dst)
        except OSError:
            pass
        destination_file = os.path.join(dst, os.path.basename(path))
        if os.path.exists(destination_file):
            try:
                os.makedirs(os.path.join(dst, ".backup"))
            except OSError:
                pass
            shutil.move(destination_file, os.path.join(dst, ".backup", os.path.basename(path)))
        return destination_file

    def copy_file_here(self, path, subfolder=''):
        dst_path = self.prepare_destination_path(path, subfolder)
        shutil.copyfile(path, dst_path)
        return dst_path

    def move_file_here(self, path, subfolder=''):
        dst_path = self.prepare_destination_path(path, subfolder)
        shutil.move(path, dst_path)
        return dst_path

    def clear(self):
        item_names = self._entry_cache.keys()
        for name in item_names:
            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                pass  # not yet instantiated
        self._entry_cache.clear()

        
class OpenAction(ExtensionBasedEditAction):

    def _get_edited_path(self, button):
        return self._file.full_path.get()


class TextEditAction(TextEditorsAction):

    def _get_edited_path(self, button):
        return self._file.full_path.get()


class BrowserItemMakeTXUIAction(MakeTXUIAction):

    _item = flow.Parent()
    source = flow.SessionParam('').ui(editable=False)
    destination = flow.SessionParam('').ui(editable=False)

    def get_buttons(self):
        path = self._item.path()
        self.source.set(path)
        self.destination.set(os.path.join(path, 'exported'))
        return super(BrowserItemMakeTXUIAction, self).get_buttons()

    def allow_context(self, context):
        path = self._item.path()
        return os.path.isdir(path)


class ConvertVideoItemTo(ConvertVideoAction):

    _item = flow.Parent()

    def source_path(self):
        return self._item.path()


class BrowserItem(flow.Object):

    explore = flow.Child(ExploreEditAction)
    pd_player = flow.Child(PDPlayer).ui(group='Image')
    mr_viewer = flow.Child(MrViewer).ui(group='Image')
    media_player_classic = flow.Child(MediaPlayerClassic).ui(group='Movie')
    vlc = flow.Child(VLC).ui(group='Movie')
    quick_time = flow.Child(QuickTime).ui(group='Movie')
    open = flow.Child(OpenAction).ui(label='Open...', group='Other')
    import_file = flow.Child(ImportFileAction).ui(group='More Actions')
    convert = flow.Child(ConvertVideoItemTo).ui(label='Convert to Video...', group='More Actions')
    make_tx = flow.Child(BrowserItemMakeTXUIAction).ui(group="More Actions")

    _path = flow.Computed()
    full_path = flow.Computed()
    root_path = flow.Computed().ui(hidden=True)
    dirname = flow.Computed().ui(hidden=True)
    basename = flow.Computed().ui(hidden=True)
    padding = flow.Computed().ui(hidden=True)
    extension = flow.Computed().ui(hidden=True)
    display_name = flow.Computed()
    
    def __init__(self, *args, **kwargs):
        super(BrowserItem, self).__init__(*args, **kwargs)
        self._entry = None
    
    def DEBUG(self):
        logging.getLogger('kabaret.smks_studio.file').debug(' '.join((
            str(self._entry.root_path), str(self._entry.dirname), str(self._entry.basename)
        )))
        logging.getLogger('kabaret.smks_studio.file').debug(' '.join((
            str(self._entry.frames) , str(self._entry.first), str(self._entry.last)
        )))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.is_seq()))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.is_dir()))
        logging.getLogger('kabaret.smks_studio.file').debug(str(self._entry.has_content()))
        
    def compute_child_value(self, child_value):
        if child_value == self.root_path:
            self.root_path.set(self._entry.root_path)
            return
        
        if child_value == self.dirname:
            self.dirname.set(self._entry.dirname)
            return
        
        if child_value == self.basename:
            self.basename.set(self._entry.basename)
            return
        
        if child_value == self.padding:
            p = 'n/a'
            if self._entry.is_seq():
                p = self._entry.padding_str()
            self.padding.set(p)
            return
        
        if child_value == self.extension:
            self.extension.set(self._entry.extension)
            return
        
        if child_value == self.display_name:
            self.display_name.set(self._entry.display_name())
            return
        
        if child_value == self.full_path:
            self.full_path.set(self._entry.full_path())
            return
        if child_value is self._path:
            self._path.set(self._entry.full_path())
            return
        return super(BrowserItem, self).compute_child_value(child_value)

    def path(self):
        return self._path.get()
    
    def set_file_entry(self, entry):
        self._entry = entry

    def is_seq(self):
        return self._entry.is_seq()

    def is_dir(self):
        return self._entry.is_dir()
    
    def get_file_entry(self):
        return self._entry
    
    def get_first_frame_full_path(self):
        if not self._entry:
            return ''
        return self._entry.get_first_frame().full_path()
    
class ItemBrowser(Browser):
    
    _item = flow.Parent()
    
    def _get_entries(self, progress=None):
        #TODO: USE PROGRESS!!!
        entry = self._item.get_file_entry()

        content = entry.content(show_sequences=self._show_sequences.get())
        attr_names = [ 'C%04i' % (i,) for i, e in enumerate(content) ]
        
        return sorted(zip(attr_names, content))

    def get_root_path(self):
        return self._item.get_file_entry().full_path()

    def get_import_path(self):
        return self._item.get_file_entry().get_folder()


class SeqItemContent(flow.Object):

    ICON = 'sequence'
    
    file_sequence = flow.Parent()
    content = flow.Child(ItemBrowser)

    def get_file_entry(self):
        return self.file_sequence.get_file_entry()


class SeqItem(BrowserItem):
    
    ICON = 'sequence'

    expand = flow.Child(SeqItemContent)


class DirItem(BrowserItem):
    
    ICON = 'folder'

    content = flow.Child(ItemBrowser)


class FileItem(BrowserItem):
    
    ICON = 'file'


class FolderBrowser(Browser, FolderMixin):
    
    def get_root_path(self):
        return FolderMixin.path(self)
