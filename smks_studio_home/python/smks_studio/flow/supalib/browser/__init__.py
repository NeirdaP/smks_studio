import os
import shutil
from datetime import date
from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

from ...organ.action.edit_action import ExploreEditAction


class ExploreBrowserAction(ExploreEditAction):

    _folder = flow.Parent()

    def _get_edited_path(self, button):
        return self._folder.path.get().replace('/', '\\')


class AddTagAction(flow.Action):
    _tags = flow.Parent()

    tag = flow.SessionParam('')

    CANCEL = 'Cancel'
    OK = 'Add'

    def needs_dialog(self):
        return True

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
    add_eid = flow.Child(AddTagAction)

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


class LibraryFile(flow.Object):

    _files = flow.Parent()

    path = flow.Param('').ui(editable=False, hidden=True)
    author = flow.Param('').watched()
    editor = flow.Param('').watched()
    explore_action = flow.Child(ExploreFileAction).ui(label="Explore")
    open_action = flow.Child(OpenFileAction).ui(label="Open")

    tags = flow.Param(FileTags.get_default(), FileTags).watched()

    def __init__(self, parent, name):
        super(LibraryFile, self).__init__(parent, name)
        self._set = False

    def add_tag(self, tag):
        if tag not in self.tags.get():
            self.tags.add(tag)
            self.tags.touch()

    def explore(self):
        import subprocess
        subprocess.Popen(['explorer.exe', '/select,%s' % self.path.get().replace('/', '\\')])

    def open(self):
        import subprocess
        subprocess.Popen(['explorer.exe', self.path.get().replace('/', '\\')])

    def get_thumbnail_path(self):
        path = self.path.get()
        return self._files.get_thumbnail_path(path)

    def child_value_changed(self, child_value):
        if not self._set:
            return
        param, value = child_value.name(), child_value.get()
        if child_value is self.tags:
            value = ' '.join(value)
        self._files.update_file(self, param, value)

    def configure(self, data):
        self.author.set(data.get('author', '_unknown_'))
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

    extensions = flow.Param(
        None, ExtensionsList
    ).ui(editor='multichoice')
    paths = flow.OrderedStringSetParam()
    files = flow.HashParam()

    CATEGORY = '?'

    def __init__(self, parent, name):
        super(AssetList, self).__init__(parent, name)
        if not self.extensions.get():
            self.extensions.set(self.default_extensions())
            self.extensions.defaults.set(self.extensions.get())
        self.mapping = {}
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
        self.paths.revert_to_default()
        self.files.set({})
        self.mapping.clear()
        self.mapped_types.clear()

    def accept(self, path):
        _, file_ext = os.path.splitext(path)
        file_ext = file_ext.lower()
        for extension in self.extensions.get():
            if file_ext == extension:
                return True
        return False

    def add(self, path, file_document, process_thumb=False):
        path = path.replace('\\', '/')
        self.paths.add(path, 0)
        file_document['_category'] = self.CATEGORY
        file_document['_search_info_'] = self._search_info_from(file_document)
        self.files.set_key(path, file_document)
        if process_thumb:
            self.update_thumbnail(path)

    def mapped_names(self, page_num=0, page_size=None):
        return self.mapping.values()

    def _get_mapped_item_type(self, name):
        return self.mapped_types.get(name) or self.mapped_type()

    def get_file(self, path, file_type=None):
        mapped_name = self.mapping.get(path)
        if not mapped_name:
            mapped_name = "F%04d" % len(self.mapping)
            if file_type:
                self.mapped_types[mapped_name] = file_type
            self.mapping[path] = mapped_name
            file = self.get_mapped(mapped_name)
            file.path.set(path)
            self._configure_child(file)
            return file
        if file_type:
            if self.mapped_types.get(mapped_name) != file_type:
                self.remove(mapped_name)
                self.mapped_types[mapped_name] = file_type
        return self.get_mapped(mapped_name)

    def remove(self, name):
        try:
            self._mng.destroy_child(name)
        except flow.MissingChildError:
            # was not yet instantiated, nothing to destroy
            pass

    def _configure_child(self, child):
        if child.path.get():
            data = self.files.get_key(child.path.get())
            child.configure(data)

    def update_thumbnail(self, path):
        from qtpy import QtGui

        file_thumb = self.get_thumbnail_path(path)
        thumb = QtGui.QImage(path)
        if not os.path.exists(file_thumb):
            if not thumb.isNull():
                thumb.scaled(256, 256).save(file_thumb, 'PNG')

    def get_thumbnail_path(self, path):
        thumb_path = os.path.join(os.path.dirname(path), '.thumbs')
        if not os.path.exists(thumb_path):
            os.makedirs(thumb_path)
        file_thumb = os.path.join(thumb_path, os.path.basename(path) + '.png')
        return file_thumb

    def get(self, path):
        return self.files.get_key(path)

    def get_all(self):
        return [self.files.get_key(path) for path in self.paths.get()]

    def set(self, path, file_document):
        return self.files.set_key(path, file_document)

    def update(self, path, **values):
        data = self.files.get_key(path)
        data.update(values)
        data['_search_info_'] = self._search_info_from(data)
        self.set(path, data)

    def update_file(self, file_object, param, value):
        path = file_object.path.get()
        file_doc = self.get(path)
        file_doc[param] = value
        file_doc['_search_info_'] = self._search_info_from(file_doc)
        self.set(path, file_doc)

    def _update_search_info(self, path):
        data = self.files.get_key(path)
        data['_search_info_'] = self._search_info_from(data)
        self.set(path, data)

    class MatchPath(object):

        def __init__(self, value, find_in_path=False):
            self.value = value.lower().replace('\\', '/')
            self.find_in_path = find_in_path or '/' in self.value

        def __call__(self, *args, **kwargs):
            path = kwargs.get('path') or args[0]
            if self.find_in_path:
                return self.value in path.replace('\\', '/')
            else:
                return self.value in os.path.basename(path)

    class MatchFile(object):

        def __init__(self, attribute, value):
            self.attribute = attribute
            self.value = value

        def __call__(self, *args, **kwargs):
            file = kwargs.get('file') or args[0]
            file_value = file[self.attribute]
            if isinstance(file_value, list):
                for item in file_value:
                    if self.value in item:
                        return True
                return False
            else:
                return self.value in file_value

    def make_matchers(self, filters):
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
                if attribute == 'path':
                    matcher = self.MatchPath(value, True)
                else:
                    matcher = self.MatchFile(attribute, value)
            else:
                matcher = self.MatchFile('_search_info_', value)
            matchers.append(matcher)
            attribute, value = None, None
        return matchers

    def find_files(self, filter):
        filter = filter.lower()
        filters = filter.strip().split(' ')
        try:
            matchers = self.make_matchers(filters)
        except Exception as e:
            raise RuntimeError("The filter is not valid: %r" % e)
        result = []
        for path in self.paths.get():
            file = None
            lower_path = path.lower()
            for matcher in matchers:
                if isinstance(matcher, self.MatchFile):
                    if not file:
                        file = self.files.get_key(path)
                    matched = matcher(file)
                else:
                    matched = matcher(lower_path)
                if matched:
                    result.append((path, file or self.files.get_key(path)))
                    continue
        return result


class ModelsList(AssetList):

    CATEGORY = 'M'
    ICON = 'model'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

    @classmethod
    def default_editors(cls):
        return ['Maya 2015', 'Blender']

    def update_thumbnail(self, path):
        from smks_studio.flow.organ.organ_procs.maya import playblast_async  # check module
        from smks_studio.flow.organ.organ_procs.maya.playblast_gui import playblast_manager

        import time

        thumb_path = os.path.join(os.path.dirname(path), '.thumbs')
        if not os.path.exists(thumb_path):
            os.makedirs(thumb_path)

        playblast_async.launch_playblast(path, playblast_manager.SEQ, 'persp', False, 0, 0, 256, 256,
                                         1, (160, 160, 160), False, '', [], {},
                                         lambda success, blast, scene_path=path, models=self:
                                            models._on_blast_ended(success, blast, scene_path), copy_scene=True)
        time.sleep(2.0)

    def _on_blast_ended(self, success, blast, scene_path):

        from qtpy import QtGui, QtCore
        import time
        import shutil

        if not os.path.exists(blast.path):
            return
        blast.check_results()

        if blast.seq_disk_range[0] < 0:
            shutil.rmtree(blast.path)
            return

        thumb_path = os.path.join(os.path.dirname(scene_path), '.thumbs')
        file_thumb = os.path.join(thumb_path, os.path.basename(scene_path) + '.png')
        blast_path = os.listdir(os.path.join(blast.path, 'SEQ'))[0]
        blast_path = os.path.join(blast.path, 'SEQ', blast_path)
        blast_img = QtGui.QImage(blast_path)

        if not blast_img.isNull():
            thumb = QtGui.QImage(blast_img.width(), blast_img.height(), QtGui.QImage.Format_ARGB32)
            thumb.fill(QtGui.QColor(QtCore.Qt.transparent))
            for i in range(0, blast_img.width()):
                for j in range(0, blast_img.height()):
                    pixel = blast_img.pixel(i, j)
                    color = QtGui.QColor(pixel)
                    if color.red():
                        thumb.setPixel(i, j, color.rgba())
                time.sleep(0.001)
            if not os.path.exists(thumb_path):
                os.makedirs(thumb_path)
            thumb.scaled(256, 256).save(file_thumb, 'PNG')

        shutil.rmtree(blast.path)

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


class Files(flow.DynamicMap):

    _folder = flow.Parent()
    path = flow.Computed()

    _next_id = flow.IntParam(1)

    models = flow.Child(ModelsList)
    shaders = flow.Child(ShadersList)
    images = flow.Child(ImagesList)
    hdri = flow.Child(HDRIList).ui(label='HDRI')
    favorites = flow.Child(AssetList)

    MODEL, IMAGE, SHADER, LIGHTS, HDR, FAVORITE = 'M', 'I', 'S', 'L', 'H', 'F'

    def __init__(self, parent, name):
        super(Files, self).__init__(parent, name)

        self.assets = OrderedDict()
        self.assets[self.MODEL] = self.models
        self.assets[self.IMAGE] = self.images
        self.assets[self.SHADER] = self.shaders
        self.assets[self.HDR] = self.hdri
        self.assets[self.FAVORITE] = self.favorites

        self.map_data = dict()

    def mapped_names(self, page_num=0, page_size=None):
        if not self.map_data:
            self.load_map_data()
        return self.map_data.keys()

    def load_map_data(self):
        self.map_data = dict()
        paths = []
        for assets_list in self.assets.values():
            paths += assets_list.paths.get()
        for i, path in enumerate(paths):
            self.map_data['I%05d' % i] = path

    def _configure_child(self, child):
        child.path.set(self.map_data[child.name()])

    def compute_child_value(self, child_value):
        if child_value is self.path:
            self.path.set(self._folder.path.get())
        else:
            super(Files, self).compute_child_value(child_value)

    def mapped_type(cls):
        return LibraryFile

    def columns(self):
        return ['File']

    def _fill_row_cells(self, row, item):
        row['File'] = item.path.get().replace(self._folder.path.get(), '')

    def clear(self):
        for assets in self.assets.values():
            assets.clear()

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
            uni_path = self.import_file(category, path, data.get('name'), self.next_id()).replace('\\', '/')
        file_document = {
            'filename':  os.path.basename(uni_path),
            'tags': '',
            'author': 'Unknown',
            '_original_path': path,
            '_imported_date': date.today().strftime('%A %d. %B %Y')
        }
        file_document.update(data)
        assets_list.add(uni_path, file_document)
        return category, uni_path

    def import_file(self, category, path, name, file_id):
        assets_list = self.assets[category]
        imported_folder = os.path.join(self.path.get(), assets_list.name().title())
        filename = os.path.basename(path)
        base, ext = os.path.splitext(filename)
        if name:
            base = name
            if base.endswith(ext):
                base = base[:-len(ext)]
        base = '%05d_%s' % (file_id, base)
        filename = base + ext

        if not os.path.exists(imported_folder):
            os.makedirs(imported_folder)
        new_path = os.path.join(imported_folder, filename)
        shutil.copyfile(path, new_path)
        return new_path

    def update_file_thumbnail(self, category, path, thumbnail):
        if isinstance(thumbnail, basestring):
            uni_path = path.replace('\\', '/')
            if not uni_path.startswith(self.path.get().replace('\\', '/')):
                raise RuntimeError("%r is not in this library" % path)
            if not os.path.isfile(thumbnail):
                raise RuntimeError("%r is not a vaild thumbnail" % thumbnail)

        thumbnail_path = self.import_thumbnail_for_file(category, path, thumbnail)
        self.assets[category].update(path, _thumbnail_path=thumbnail_path)

    def import_thumbnail_for_file(self, category, file_path, thumbnail):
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
        category, file = self._library.add_file(path, category, data)
        if thumbnail:
            self._library.update_file_thumbnail(category, file, thumbnail)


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
        categories = []
        for category in self.files.categories():
            asset_list = self.files.get_assets_list(category)
            if asset_list.accept(file_path):
                for editor in asset_list.default_editors():
                    categories.append((editor.title(), editor))
        return categories

    def find_files(self, category, filter):
        return self.files.get_assets_list(category).find_files(filter)

    def get_file(self, category, path, file_type=None):
        return self.files.get_assets_list(category).get_file(path, file_type)

    def update_file_thumbnail(self, category, path, thumbnail):
        return self.files.update_file_thumbnail(category, path, thumbnail)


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


class LibraryBrowser(flow.Map):

    _parent = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return Library

    def __init__(self, parent, name):
        super(LibraryBrowser, self).__init__(parent, name)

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
        library = super(LibraryBrowser, self).add(library_name, object_type)
        library.path.set(library_path.replace('\\', '/'))
        return library


class OpenLibraryBrowserAction(flow.Action):

    _parent = flow.Parent()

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
        return self.get_result(goto=self._parent.get_library().oid(), goto_target_type=BrowserView.view_type_name())


class LibraryView(flow.Object):
    library_browser = flow.Param('/Supalib/browser')

    def __init__(self, parent, name):
        super(LibraryView, self).__init__(parent, name)
        self.library_root_object = None

    @classmethod
    def file_type(cls):
        return None  # get Library default type

    def get_library(self):
        if not self.library_browser.get():
            raise RuntimeError('No library root defined ! Please set the LibraryBrowser to use.')
        if not self.library_root_object:
            self.library_root_object = self.root().session().get_actor('Flow').get_object(self.library_browser.get())
            if not isinstance(self.library_root_object, LibraryBrowser):
                raise RuntimeError('Object<%s> is not a LibraryBrowser, we can\'t use it !')
        return self.library_root_object.get_library(self.root().project().name())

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
