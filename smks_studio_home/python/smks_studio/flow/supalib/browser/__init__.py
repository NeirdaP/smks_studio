import os
import shutil
import hashlib
from datetime import date
from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

from ...organ.action.edit_action import ExploreEditAction


class ExploreBrowserAction(ExploreEditAction):

    _folder = flow.Parent()

    def _get_edited_path(self, button):
        return self._folder.path.get().replace('/', '\\')


class AvailableTags(flow.values.ChoiceValue):
    _action = flow.Parent()

    def choices(self):
        return self._action.available_tags()


class AddTagAction(flow.Action):
    _tags = flow.Parent()
    _files = flow.Parent(3)

    tag = flow.Param('', AvailableTags).ui(editor='completion')

    CANCEL = 'Cancel'
    OK = 'Add'

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def available_tags(self):
        return ['lookdev', 'hd', 'yolo'] + self._files.used_tags.get()

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            v = self.tag.get().strip()
            if v and v not in self._tags.get():
                self._tags.add(v)
                self._tags.touch()
        return self.get_result()


class FileTags(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    defaults = flow.Param('')
    add_tag = flow.Child(AddTagAction)

    @classmethod
    def get_default(cls):
        return []

    def choices(self):
        try:
            return [i.strip() for i in self.defaults.get().split(' ') if i]
        except:
            return ['Error in choice list !']


class ExploreFileAction(flow.Action):

    _file = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file.explore()


class OpenFileAction(flow.Action):

    _file = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file.open()


class UpdateIndexAction(flow.Action):

    _file = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file._files._update_search_info(self._file.path.get())


class SetThumbnailFromSnapshotAction(flow.Action):

    _file = flow.Parent()

    def __init__(self, parent, name):
        super(SetThumbnailFromSnapshotAction, self).__init__(parent, name)
        self.dialog = None

    def needs_dialog(self):
        return False

    def handle_snapshot(self):
        if self.dialog:
            pix = self.dialog.get_croped_pix()
            if pix is not None:
                self._file.set_thumbnail(pix)
                self._file.touch()

    def run(self, button):
        from kabaret.app.ui.gui.widgets.editors.thumbnail import ScreenGrabDialog
        if self.dialog:
            self.dialog.reject()
        self.dialog = ScreenGrabDialog(self.root().session().main_window_manager.main_window, hide_window=False)
        self.dialog.show()
        self.dialog.accepted.connect(self.handle_snapshot)


class ChooseThumbnailAction(flow.Action):

    _file = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from qtpy import QtWidgets
        main_window = self.root().session().main_window_manager.main_window
        filename, ok = QtWidgets.QFileDialog.getOpenFileName(main_window, "Import File...", "")
        if ok is not False and filename:
            self._file.set_thumbnail(filename)
            self._file.touch()


class LibraryFile(flow.Object):

    _files = flow.Parent()

    path = flow.Param('').ui(editable=False, hidden=True)
    key = flow.Param(0).ui(editable=False, hidden=True)
    namespace = flow.Param('').ui(editable=False, hidden=True)
    original_path = flow.Param('').ui(editable=False)
    author = flow.Param('').watched()
    editor = flow.Param('').watched()
    explore_action = flow.Child(ExploreFileAction).ui(label="Explore")
    open_action = flow.Child(OpenFileAction).ui(label="Open")
    # update_index = flow.Child(UpdateIndexAction).ui(hidden=True)
    choose_thumbnail = flow.Child(ChooseThumbnailAction).ui(label="Choose Thumbnail")
    set_thumbnail_from_snapshot = flow.Child(SetThumbnailFromSnapshotAction).ui(label="Take Snapshot")

    tags = flow.Param(FileTags.get_default(), FileTags).watched()

    def __init__(self, parent, name):
        super(LibraryFile, self).__init__(parent, name)
        self._set = False

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

    def touch(self):  # block touch involved by configure
        if self._set:
            super(LibraryFile, self).touch()

    def set_thumbnail(self, thumbnail):
        self._files.update_file_thumbnail(self.path.get(), thumbnail)

    def explore(self):
        import subprocess
        subprocess.Popen(['explorer.exe', '/select,%s' % self.path.get().replace('/', '\\')])

    def open(self):
        import subprocess
        subprocess.Popen(['explorer.exe', self.path.get().replace('/', '\\')])

    def get_thumbnail_path(self):
        return self._files.get_thumbnail_path(self.path.get())

    def child_value_changed(self, child_value):
        if not self._set:
            return
        param, value = child_value.name(), child_value.get()
        if child_value is self.tags:
            value = ' '.join(value)
        self._files.update_file(self, param, value)

    def configure(self, data):
        self._set = False
        self.path.set(data.get('_path'))
        self.author.set(data.get('author', '_unknown_'))
        self.original_path.set(data.get('_original_path'))
        tags = data.get('tags', [])
        if isinstance(tags, basestring):
            tags = tags.split(' ')
        self.tags.set(tags)
        self._set = True


class AddExtensionValueAction(flow.Action):

    _extensions = flow.Parent()
    extension = flow.SessionParam('')

    CANCEL = 'Cancel'
    ADD = 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.ADD]

    def run(self, button):
        if button == self.ADD:
            v = self.extension.get().strip()
            if v and v not in self._extensions.get():
                self._extensions.add(v)
                self._extensions.touch()
        return self.get_result()


class ExtensionsList(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    defaults = flow.Param([])
    add_eid = flow.Child(AddExtensionValueAction)

    @classmethod
    def get_default(cls):
        return []

    def reset(self):
        self.set([])

    def resolved(self):
        return self.get()

    def choices(self):
        try:
            return [i.strip() for i in self.defaults.get()]
        except:
            return ['Error in choice list !']


class AssetList(flow.DynamicMap):

    _files_parent = flow.Parent()

    extensions = flow.Param(
        None, ExtensionsList
    ).ui(editor='multichoice')
    files = flow.HashParam()
    used_tags = flow.OrderedStringSetParam()

    CATEGORY = '?'

    def __init__(self, parent, name):
        super(AssetList, self).__init__(parent, name)
        if not self.extensions.get():
            self.extensions.set(self.default_extensions())
            self.extensions.defaults.set(self.extensions.get())
        self.registered = []
        self.mapped_types = {}

    @classmethod
    def default_extensions(cls):
        return []

    @classmethod
    def default_editors(cls):
        return []

    @classmethod
    def mapped_type(cls):
        return LibraryFile

    @classmethod
    def _search_info_from(cls, data):
        search_info = []
        for key, value in data.iteritems():
            if not key.startswith('_') and not key.startswith('#'):
                search_info.append(str(value).lower())
        return ' '.join(search_info)

    def clear(self):
        self.files.set({})
        self.registered = []
        self.mapped_types.clear()
        self.used_tags.clear()

    def accept(self, path):
        _, file_ext = os.path.splitext(path)
        file_ext = file_ext.lower()
        for extension in self.extensions.get():
            if file_ext == extension:
                return True
        return False

    def add(self, path, file_document):
        file_document['_path'] = path
        file_document['_category'] = self.CATEGORY
        file_document['_search_info_'] = self._search_info_from(file_document)

        key = self.get_key(path)
        print path, key
        self.files.set_key(key, file_document)
        self.update_tags(file_document)
        return path

    def update_tags(self, file_document):
        for tag in file_document.get('tags', '').split(' '):
            if not self.used_tags.has(tag):
                self.used_tags.add(tag, 0)

    def mapped_names(self, page_num=0, page_size=None):
        return self.registered

    def _get_mapped_item_type(self, name):
        return self.mapped_types.get(name) or self.mapped_type()

    def get_key(self, path):
        key = path[len(self._files_parent.path.get()):]
        key = 'K' + hashlib.sha1(key.replace('\\', '/').replace('/', '')).hexdigest()
        return key

    def get_file(self, path, file_type=None):
        key = self.get_key(path)
        try:
            file = self.get_mapped(key)
        except flow.MappedNameError:
            if file_type:
                self.mapped_types[key] = file_type
            self.registered.append(key)
            file = self.get_mapped(key)
            file.key.set(key)
            self._configure_child(file)
        if file_type:
            if self.mapped_types.get(key) != file_type:
                self.remove(key)
                self.mapped_types[key] = file_type
                file = self.get_mapped(key)
        return file

    def remove(self, name):
        try:
            self._mng.destroy_child(name)
        except flow.MissingChildError:
            # was not yet instantiated, nothing to destroy
            pass

    def _configure_child(self, child):
        if child.key.get():
            data = self.files.get_key(child.key.get())
            child.configure(data)
            child_name = data.get('filename') or os.path.basename(child.path())
            child_name = os.path.splitext(child_name)[0].replace(' ', '_')
            child.namespace.set(self._files_parent._folder.name()+':'+self.name()+':'+child_name)

    def update_file_thumbnail(self, file_path, thumbnail):
        self._files_parent.update_file_thumbnail(self.CATEGORY, file_path, thumbnail)

    def get_thumbnail_path(self, file_path):
        thumb_path = os.path.join(os.path.dirname(file_path), '.thumbs')
        if not os.path.exists(thumb_path):
            os.makedirs(thumb_path)
        file_thumb = os.path.join(thumb_path, os.path.basename(file_path) + '.png')
        return file_thumb

    def _get(self, key):
        return self.files.get_key(key)

    def _set(self, key, file_document):
        return self.files.set_key(key, file_document)

    def update(self, file_path, **values):
        key = self.get_key(file_path)
        print file_path, key
        data = self.files.get_key(key)
        data.update(values)
        data['_search_info_'] = self._search_info_from(data)
        self.update_tags(values)
        self._set(key, data)

    def update_file(self, file_object, param, value):
        key = file_object.key.get()
        file_doc = self._get(key)
        file_doc[param] = value
        file_doc['_search_info_'] = self._search_info_from(file_doc)
        self.update_tags({param: value})
        self._set(key, file_doc)

    def _update_search_info(self, key):
        data = self.files.get_key(key)
        data['_search_info_'] = self._search_info_from(data)
        self._set(key, data)

    class MatchFile(object):

        def __init__(self, attribute, value):
            self.attribute = attribute
            self.value = value.lower()

        def __call__(self, *args, **kwargs):
            from difflib import SequenceMatcher
            score = 0
            file = kwargs.get('file') or args[0]
            file_value = file.get(self.attribute)
            if not file_value:
                file_value = file.get("_"+self.attribute)
                if not file_value:
                    return False
            try:
                file_value = file_value.lower()
            except AttributeError:
                for item in file_value:
                    if self.value in item:
                        score += 1.0 + SequenceMatcher(lambda x: x == " ", self.value, item.lower()).quick_ratio()
            else:
                if self.value in file_value:
                    score += 1.0 + SequenceMatcher(lambda x: x == " ", self.value, file_value).quick_ratio()
            return score

    def make_matchers(self, filter):
        filters = filter.lower().strip().split(' ')
        matchers = []
        attribute, value = None, None
        for i, filter_component in enumerate(filters):
            if ':' in filter_component:
                attribute, value = filter_component.split(':', 1)
                if not value:
                    continue
            if not value:
                value = filter_component
            if attribute:
                matcher = self.MatchFile(attribute, value)
            else:
                matcher = self.MatchFile('_search_info_', value)
            matchers.append(matcher)
            attribute, value = None, None
        return matchers

    def find_files(self, filter):
        try:
            matchers = self.make_matchers(filter)
        except Exception as e:
            raise RuntimeError("The filter is not valid: %r" % e)
        result = []
        for key, file in self.files.get():
            score = 0
            for matcher in matchers:
                score += matcher(file)
            if score:
                result.append((score, file['_path'], file))

        return sorted(result, reverse=True, key=lambda x: x[0])


class ModelsList(AssetList):

    CATEGORY = 'M'
    ICON = 'model'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

    @classmethod
    def default_editors(cls):
        return ['Maya 2015', 'Blender']

    @classmethod
    def mapped_type(cls):
        return LibraryFile

    def _configure_child(self, child):
        super(ModelsList, self)._configure_child(child)


class ShadersList(AssetList):

    CATEGORY = 'S'
    ICON = 'shader'

    @classmethod
    def default_editors(cls):
        return ['Maya 2015', 'Blender']

    @classmethod
    def default_extensions(cls):
        return ['.ma']


class ImagesList(AssetList):

    CATEGORY = 'I'
    ICON = 'image'

    @classmethod
    def default_editors(cls):
        return ['Photoshop', 'Illustrator', 'After FX', 'Nuke']

    @classmethod
    def default_extensions(cls):
        return ['.jpg', '.jpeg', '.png', '.raw', '.bmp', '.gif', '.exr']


class HDRIList(ImagesList):
    CATEGORY = 'H'
    ICON = 'hdri'

    @classmethod
    def default_editors(cls):
        return ['Photoshop', 'Illustrator', 'After FX', 'Nuke']

    @classmethod
    def default_extensions(cls):
        return ['.jpg', '.jpeg', '.png', '.exr']


class Files(flow.Object):

    _folder = flow.Parent()
    path = flow.Computed()

    _next_id = flow.IntParam(1)

    models = flow.Child(ModelsList)
    shaders = flow.Child(ShadersList)
    images = flow.Child(ImagesList)
    hdri = flow.Child(HDRIList).ui(label='HDRI')
    favorites = flow.Child(AssetList)

    MODEL, IMAGE, SHADER, LIGHTS, HDR, FAVORITE = \
        ModelsList.CATEGORY, ImagesList.CATEGORY, ShadersList.CATEGORY, 'L', HDRIList.CATEGORY, 'F'

    def __init__(self, parent, name):
        super(Files, self).__init__(parent, name)

        self.assets = OrderedDict()
        self.assets[self.MODEL] = self.models
        self.assets[self.IMAGE] = self.images
        self.assets[self.SHADER] = self.shaders
        self.assets[self.HDR] = self.hdri
        self.assets[self.FAVORITE] = self.favorites

    def compute_child_value(self, child_value):
        if child_value is self.path:
            self.path.set(self._folder.path.get())
        else:
            super(Files, self).compute_child_value(child_value)

    def clear(self):
        import shutil
        for assets in self.assets.values():
            assets.clear()
        shutil.rmtree(self.path.get())
        self._next_id.set(1)

    def add(self, path, category=None, data={}):
        if not os.path.isfile(path):
            raise RuntimeError("%r is not a valid file !" % path)
        if not category:
            _, ext = os.path.splitext(path)
            ext = ext.lower()
            for assets_list in self.assets.values():
                if ext in assets_list.extensions.get():
                    category = assets_list.CATEGORY
                    break
            if not category:
                return None, None

        uni_path = path.replace('\\', '/')
        assets_list = self.assets[category]
        if not uni_path.startswith(self.path.get().replace('\\', '/')):
            uni_path = self.import_file(category, path, data.get('filename'), self.next_id()).replace('\\', '/')
        file_document = {
            'filename':  os.path.basename(uni_path).rsplit('_', 1)[0],
            'tags': '',
            'author': 'Unknown',
            '_original_path': path,
            '_imported_date': date.today().strftime('%A %d. %B %Y')
        }
        file_document.update(data)
        return category, assets_list.add(uni_path, file_document)

    def import_file(self, category, path, name, file_id):
        assets_list = self.assets[category]
        imported_folder = os.path.join(self.path.get(), assets_list.name().title())
        filename = os.path.basename(path)
        base, ext = os.path.splitext(filename)
        if name:
            base = name
            if base.endswith(ext):
                base = base[:-len(ext)]
        base = '%s_%05d' % (base, file_id)
        filename = base + ext

        if not os.path.exists(imported_folder):
            os.makedirs(imported_folder)
        new_path = os.path.join(imported_folder, filename)
        shutil.copyfile(path, new_path)
        return new_path

    def update_file_thumbnail(self, category, file_path, thumbnail):
        if isinstance(thumbnail, basestring):
            if not os.path.isfile(thumbnail):
                raise RuntimeError("%r is not a vaild thumbnail" % thumbnail)

        thumbnail_path = self.import_thumbnail(category, file_path, thumbnail)
        self.assets[category].update(file_path, _thumbnail_path=thumbnail_path)

    def import_thumbnail(self, category, file_path, thumbnail):
        from qtpy import QtGui, QtCore

        file_thumbnail_path = self.assets[category].get_thumbnail_path(file_path)
        if isinstance(thumbnail, basestring):
            thumb = QtGui.QImage(thumbnail)
            if thumb.isNull():
                raise RuntimeError("%r is not a vaild thumbnail" % thumb)
        else:
            thumb = thumbnail
        thumb = thumb.scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation)
        thumb.save(file_thumbnail_path, "PNG")

        return file_thumbnail_path

    def get_assets_list(self, category):
        return self.assets[category]

    def categories(self):
        return self.assets.keys()

    def next_id(self):
        new_id = self._next_id.get()
        self._next_id.incr()
        return new_id


class ImportFileAction(flow.Action):

    ICON = 'import_into_lib'

    _library = flow.Parent()

    def allow_context(self, context):
        try:
            self.root().session().main_window_manager
        except AttributeError:
            return False
        return True

    def needs_dialog(self):
        return False

    def run(self, button):
        from .file_dialog import ImportDialog
        dialog = ImportDialog(self._library, parent=self.root().session().main_window_manager.main_window)
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_import(_dialog))
        dialog.show()

    def handle_import(self, dialog):
        data = dialog.get_data()
        path = data.pop('path')
        category = data.pop('category')
        thumbnail = data.pop('thumbnail')
        category, file_key = self._library.add_file(path, category, data)
        if thumbnail:
            self._library.update_file_thumbnail(category, file_key, thumbnail)


class ImportFileConnectAction(flow.ConnectAction):

    _library = flow.Parent()

    def accept_label(self, objects, urls):
        return "Import %r" % urls[0].split('///', 1)[-1]

    def run(self, objects, urls):
        if not self.root().session().is_gui():
            return
        if not urls:
            return
        from .file_dialog import ImportDialog
        from qtpy import QtCore
        url = QtCore.QUrl(urls[0])

        dialog = ImportDialog(self._library, parent=self.root().session().main_window_manager.main_window)
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_import(_dialog))
        dialog.file_edit.setText(url.toLocalFile())
        dialog.show()

    def handle_import(self, dialog):
        data = dialog.get_data()
        path = data.pop('path')
        category = data.pop('category')
        thumbnail = data.pop('thumbnail')
        category, file = self._library.add_file(path, category, data)
        if thumbnail:
            self._library.update_file_thumbnail(category, file, thumbnail)


class Library(flow.Object):

    path = flow.Param('').ui(editable=False)
    explore = flow.Child(ExploreBrowserAction)
    import_file_action = flow.Child(ImportFileAction).ui(label="Import File")
    _import_file_action = flow.Child(ImportFileConnectAction)
    files = flow.Child(Files)

    def add_file(self, file_path, category=None, data={}):
        return self.files.add(file_path, category, data)

    def get_browser_categories(self):
        categories = []
        for category in self.files.categories():
            cat = {'id': category, 'style': {}, 'name': ""}
            asset_list = self.files.get_assets_list(category)
            try:
                cat['style']['icon'] = resources.get('icons.gui', asset_list.ICON)
            except resources.NotFoundError:
                pass
            cat['name'] = asset_list.name()
            categories.append(cat)
        return categories

    def get_categories_for(self, file_path):
        categories = []
        for category in self.files.categories():
            asset_list = self.files.get_assets_list(category)
            if asset_list.accept(file_path):
                name = asset_list.name().title()
                categories.append((name, asset_list.CATEGORY))
        return categories

    def get_editors_for(self, file_path):
        editors = set()
        for category in self.files.categories():
            asset_list = self.files.get_assets_list(category)
            if asset_list.accept(file_path):
                for editor in asset_list.default_editors():
                    editors.add(editor)
        return [(editor.title(), editor) for editor in editors]

    def find_files(self, category, filter):
        return self.files.get_assets_list(category).find_files(filter)

    def get_file(self, category, path, file_type=None):
        return self.files.get_assets_list(category).get_file(path, file_type)

    def get_file_thumbnail(self, category, path):
        return self.files.get_assets_list(category).get_thumbnail_path(path)

    def update_file_thumbnail(self, category, file_path, thumbnail):
        return self.files.update_file_thumbnail(category, file_path, thumbnail)

    def get_used_tags(self):
        tags = []
        for category in self.files.categories():
            asset_list = self.files.get_assets_list(category)
            tags += asset_list.used_tags.get()
        return tags


class InitializeFolderAction(flow.Action):

    _browser = flow.Parent()

    path = flow.Param('')

    CANCEL, OK = 'Cancel', 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Select the folder you want to display")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.path.get():
            return self.get_result(close=False)
        self._browser.add(self.path.get())
        self._browser.touch()


class Libraries(flow.Map):

    _parent = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return Library

    def __init__(self, parent, name):
        super(Libraries, self).__init__(parent, name)

    def has_folder(self, folder_path):
        folder_path = folder_path.replace('\\', '/')
        for folder in self.mapped_items():
            if folder.path() == folder_path:
                return True
        return False

    def get_library(self, library_name):
        if self.has_mapped_name(library_name):
            return self.get_mapped(library_name)
        return self.add(library_name)

    def add(self, library_name, object_type=None):
        if not os.path.isdir(self._parent.path.get()):
            raise RuntimeError("%s path is not valid ! (%s)" % (self._parent.name(), self._parent.path.get()))
        library_path = os.path.join(self._parent.path.get(), library_name)
        library = super(Libraries, self).add(library_name, object_type)
        library.path.set(library_path.replace('\\', '/'))
        return library


class OpenLibraryBrowserAction(flow.Action):

    _parent = flow.Parent()

    def __init__(self, parent, name):
        import uuid

        super(OpenLibraryBrowserAction, self).__init__(parent, name)
        self.target_id = str(uuid.uuid4())

    def allow_context(self, context):
        try:
            self._parent.get_library()
        except:
            import logging
            logging.getLogger('kabaret.smks_studio').warning('get_library() is not implemented in %r, '
                                                             'cannot allow OpenLibraryBrowserAction' % self._parent)
            return False
        return self.root().session().is_gui()

    def needs_dialog(self):
        return False

    def run(self, button):
        from browser_view.view import BrowserView
        return self.get_result(goto=self._parent.get_library().oid(),
                               goto_target_type=BrowserView.view_type_name(),
                               goto_target=self.target_id)


class LibraryView(flow.Object):
    libraries = flow.Param('/Supalib/libraries')
    library_name = flow.Param('SUPALIB')

    def __init__(self, parent, name):
        super(LibraryView, self).__init__(parent, name)
        self.library_root_object = None

    @classmethod
    def file_type(cls):
        return None  # get Library default type

    def get_library(self):
        if not self.libraries.get():
            raise RuntimeError('No library root defined ! Please set the LibraryBrowser to use.')
        if not self.library_root_object:
            self.library_root_object = self.root().session().get_actor('Flow').get_object(self.libraries.get())
            if not isinstance(self.library_root_object, Libraries):
                raise RuntimeError('Object<%s> is not a LibraryBrowser, we can\'t use it !')
        return self.library_root_object.get_library(self.library_name.get())

    def get_file_thumbnail(self, category, path):
        return self.get_library().get_file_thumbnail(category, path)

    def update_file_thumbnail(self, category, path, thumbnail):
        return self.get_library().update_file_thumbnail(category, path, thumbnail)

    def get_browser_categories(self):
        return self.get_library().get_browser_categories()

    def get_categories_for(self, file_path):
        return self.get_library().get_categories_for(file_path)

    def get_editors_for(self, file_path):
        return self.get_library().get_editors_for(file_path)

    def find_files(self, category, filter):
        return self.get_library().find_files(category, filter)

    def get_file(self, category, path, file_type=None):
        return self.get_library().get_file(category, path, file_type or self.file_type())

    def add_file(self, file_path, category=None, data={}):
        return self.get_library().add_file(file_path, category, data)

    def get_used_tags(self):
        return self.get_library().get_used_tags()
