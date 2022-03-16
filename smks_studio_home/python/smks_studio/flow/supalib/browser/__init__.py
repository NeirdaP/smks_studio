import os
import shutil
import hashlib
from six import string_types as basestring
from datetime import date
from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

from smks_studio.flow.common.action.edit_action import ExploreEditAction


DEFAULT_LIBRAIRIES = "/Supalib/libraries"
DEFAULT_LIBRARY = "SUPALIB"


def get_default_library(flow_root):
    library_root_object = flow_root.session().get_actor('Flow').get_object(DEFAULT_LIBRAIRIES)
    if not isinstance(library_root_object, Libraries):
        raise RuntimeError('Object<%s> is not a LibraryBrowser, we can\'t use it !')
    return library_root_object.get_library(DEFAULT_LIBRARY)


class Matcher(object):
    def __init__(self, attribute, value):
        self.attribute = attribute
        self.value = value.lower()

    def __call__(self, *args, **kwargs):
        return 1.0


class MatchFile(Matcher):

    def __init__(self, attribute, value):
        super(MatchFile, self).__init__(attribute, value)

    def __call__(self, *args, **kwargs):
        from difflib import SequenceMatcher
        score = 0
        file = kwargs.get('file') or args[0]
        file_value = file.get(self.attribute)
        if not file_value:
            file_value = file.get("_" + self.attribute)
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


class MatchAll(Matcher):
    def __init__(self):
        super(MatchAll, self).__init__('', '')


class ExploreBrowserAction(ExploreEditAction):

    _folder = flow.Parent()

    def allow_context(self, context):
        return True

    def _get_edited_path(self, button):
        return self._folder.path().replace('/', '\\')


class AvailableTags(flow.values.ChoiceValue):
    _action = flow.Parent()

    def choices(self):
        return self._action.available_tags()


class AddTagAction(flow.Action):

    ICON = 'tags'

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
        return self._files.used_tags.get()

    def get_buttons(self):
        self.message.set("Add new tags (You can add several tags separated by space):")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            v = self.tag.get().strip()
            if v and v not in self._tags.get():
                self._tags.add(v)
                self._tags.touch()
        return self.get_result()


class FileTags(flow.values.MultiChoiceValue):

    ICON = 'tags'
    STRICT_CHOICES = False

    defaults = flow.Param('')
    add_tag = flow.Child(AddTagAction)

    @classmethod
    def get_default(cls):
        return []

    def set(self, value):
        super(FileTags, self).set(value)
        defaults = set(self.defaults.get().split(' '))
        defaults = defaults.union(set(value))
        self.defaults.set(' '.join(defaults))

    def choices(self):
        return self.defaults.get().split(' ')


class RenameFileAction(flow.Action):

    ICON = ('icons.gui', 'edit')

    _file = flow.Parent()
    _files = flow.Parent(2)

    new_name = flow.SessionParam("")
    CANCEL, OK = 'Cancel', 'Rename'

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        name = self._file.display_name.get()
        self.message.set("Rename %r:" % name)
        self.new_name.set(name)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.OK:
            return
        self._file.rename(self.new_name.get())
        self._file.touch()
        self._files.touch()


class ExploreFileAction(flow.Action):

    ICON = 'open_folder'

    _file = flow.Parent()

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file.explore()


class OpenFileAction(flow.Action):

    ICON = 'file_edit'

    _file = flow.Parent()

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file.open()


class UpdateIndexAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return False

    def run(self, button):
        return self._file._files._update_search_info(self._file.path())


class ThumbnailAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            from qtpy import QtWidgets
        except Exception:
            return False
        else:
            return context is not None and "thumb" in context


class SetThumbnailFromSnapshotAction(ThumbnailAction):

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


class ChooseThumbnailAction(ThumbnailAction):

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


class OpenThumbnailAction(ThumbnailAction):

    _file = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        os.startfile(self._file.get_original_thumbnail_path())


class DeleteFileAction(flow.Action):

    ICON = ('icons.gui', 'opened_garbage')

    _file = flow.Parent()
    _files = flow.Parent(2)
    _library = flow.Parent(4)

    CANCEL, OK = 'No D\'ONT Do That !', 'Let Us Do This Guy !'

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to remove %r. Are you sure to do that ?" % self._file.path())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.OK:
            return
        files = self._files
        lib = self._library
        self._file.remove()
        files.touch()
        lib.touch()


class LibraryFile(flow.Object):

    _files = flow.Parent()

    display_name = flow.Param('').ui(editable=False)
    _path = flow.Param('').ui(editable=False, hidden=True)
    key = flow.Param(0).ui(editable=False, hidden=True)
    namespace = flow.Param('').ui(editable=False, hidden=True)
    original_path = flow.Param('').ui(editable=False)
    author = flow.Param('').watched()
    editor = flow.Param('').watched()
    rename_action = flow.Child(RenameFileAction).ui(label="Rename")
    explore_action = flow.Child(ExploreFileAction).ui(label="Explore")
    open_action = flow.Child(OpenFileAction).ui(label="Open")

    choose_thumbnail = flow.Child(ChooseThumbnailAction).ui(label="Choose Thumbnail")
    set_thumbnail_from_snapshot = flow.Child(SetThumbnailFromSnapshotAction).ui(label="Take Snapshot")
    open_thumbnail = flow.Child(OpenThumbnailAction).ui(label="Open Thumbnail")

    tags = flow.Param(FileTags.get_default(), FileTags).watched()

    delete_action = flow.Child(DeleteFileAction).ui(label="Delete")

    def __init__(self, parent, name):
        super(LibraryFile, self).__init__(parent, name)
        self._set = False

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

    def path(self):
        return self._path.get()

    def touch(self):  # block touch involved by configure
        if self._set:
            super(LibraryFile, self).touch()

    def set_thumbnail(self, thumbnail):
        self._files.update_file_thumbnail(self.path(), thumbnail)

    def explore(self):
        import subprocess
        subprocess.Popen(['explorer.exe', '/select,%s' % self.path().replace('/', '\\')])

    def open(self):
        import subprocess
        subprocess.Popen(['explorer.exe', self.path().replace('/', '\\')])

    def get_thumbnail_path(self):
        return self._files.get_thumbnail_path(self.path())

    def get_original_thumbnail_path(self):
        return self._files.get_original_thumbnail_path(self.path())

    def child_value_changed(self, child_value):
        if not self._set:
            return
        param, value = child_value.name(), child_value.get()
        if child_value is self.tags:
            value = ' '.join(value)
        self._files.update_file(self, param, value)

    def configure(self, data):
        self._set = False
        self._path.set(data.get('_path'))
        self.author.set(data.get('author', '_unknown_'))
        self.original_path.set(data.get('_original_path'))
        self.display_name.set(data.get('name') or data.get('filename') or 'unnamed')
        tags = data.get('tags', [])
        if isinstance(tags, basestring):
            tags = tags.split(' ')
        self.tags.set(tags)
        self._set = True

    def remove(self):
        import os
        try:
            os.remove(self.path())
        except OSError:
            pass
        self._files.remove(self.path())

    def rename(self, new_name):
        self._files.rename(self.path(), new_name)
        self.display_name.set(new_name)
        self.touch()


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

    SEARCH_INFO_KEY = '_search_info_'
    THUMBNAIL_KEY = '_thumbnail_path'
    ORIGINAL_THUMBNAIL_KEY = '_orig_thumbnail_path'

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
        for key, value in data.items():
            if not key.startswith('_') and not key.startswith('#'):
                search_info.append(str(value).lower())
        return ' '.join(search_info)

    def clear(self):
        self.files.set({})
        self.registered = []
        self.mapped_types.clear()
        self.used_tags.clear()

    def remove(self, path):
        key = self.get_key(path)
        file = self.get_mapped(key)
        self.files.del_key(key)
        try:
            self._mng.destroy_child(file.name())
        except flow.MissingChildError:
            # was not yet instantiated, nothing to destroy
            pass

    def rename(self, old_path, new_name):
        key = self.get_key(old_path)
        file_document = self.files.get_key(key)
        file_document['name'] = new_name
        file_document[self.SEARCH_INFO_KEY] = self._search_info_from(file_document)
        self.files.set_key(key, file_document)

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
        file_document[self.SEARCH_INFO_KEY] = self._search_info_from(file_document)
        thumb, original_thumb = self.compute_thumbnail_path(path)
        file_document[self.THUMBNAIL_KEY] = thumb
        file_document[self.ORIGINAL_THUMBNAIL_KEY] = original_thumb
        if 'name' not in file_document:
            file_document['name'] = os.path.splitext(os.path.basename(path)[0])

        key = self.get_key(path)
        self.files.set_key(key, file_document)
        self.update_tags(file_document)
        return path

    def update_tags(self, file_document):
        for tag in file_document.get('tags', '').split(' '):
            tag = tag.strip()
            if tag and not self.used_tags.has(tag):
                self.used_tags.add(tag, 0)

    def mapped_names(self, page_num=0, page_size=None):
        return self.registered

    def _get_mapped_item_type(self, name):
        return self.mapped_types.get(name) or self.mapped_type()

    def get_key(self, path):
        key = path[len(self._files_parent.path()):]
        key = key.replace('\\', '/').replace('/', '')
        key = str(hashlib.sha224(key.encode()).hexdigest())
        return 'K' + key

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

    def _configure_child(self, child):
        if child.key.get():
            data = self.files.get_key(child.key.get())
            child.configure(data)
            child_name = data.get('filename') or os.path.basename(child.path())
            child_name = os.path.splitext(child_name)[0].replace(' ', '_')
            child.namespace.set(self._files_parent._folder.name()+':'+self.name()+':'+child_name)

    def update_file_thumbnail(self, file_path, thumbnail):
        self._files_parent.update_file_thumbnail(self.CATEGORY, file_path, thumbnail)

    def compute_thumbnail_path(self, file_path):
        thumb_path = os.path.join(os.path.dirname(file_path), '.thumbs')
        if not os.path.exists(thumb_path):
            os.makedirs(thumb_path)
        file_thumb = os.path.join(thumb_path, os.path.basename(file_path) + '.png')
        original_file_thumb = os.path.join(thumb_path, 'ORIG_' + os.path.basename(file_path) + '.png')
        return file_thumb, original_file_thumb

    def get_thumbnail_path(self, file_path):
        key = self.get_key(file_path)
        data = self.files.get_key(key)
        return data.get(self.THUMBNAIL_KEY)

    def get_original_thumbnail_path(self, file_path):
        key = self.get_key(file_path)
        data = self.files.get_key(key)
        return data.get(self.ORIGINAL_THUMBNAIL_KEY)

    def get_file_display_name(self, file_path):
        key = self.get_key(file_path)
        data = self.files.get_key(key)
        return data['name']

    def _get(self, key):
        return self.files.get_key(key)

    def _set(self, key, file_document):
        return self.files.set_key(key, file_document)

    def update(self, file_path, **values):
        key = self.get_key(file_path)
        data = self.files.get_key(key)
        data.update(values)
        data[self.SEARCH_INFO_KEY] = self._search_info_from(data)
        self.update_tags(values)
        self._set(key, data)

    def update_file(self, file_object, param, value):
        key = file_object.key.get()
        file_doc = self._get(key)
        file_doc[param] = value
        file_doc[self.SEARCH_INFO_KEY] = self._search_info_from(file_doc)
        self.update_tags({param: value})
        self._set(key, file_doc)

    def _update_search_info(self, key):
        data = self.files.get_key(key)
        data[self.SEARCH_INFO_KEY] = self._search_info_from(data)
        self._set(key, data)

    def make_matchers(self, filter):
        filters = str(filter).lower().strip().split(' ')
        matchers = []
        attribute, value = None, None
        for i, filter_component in enumerate(filters):
            if filter_component == '*':
                matcher = MatchAll()
            else:
                if ':' in filter_component:
                    attribute, value = filter_component.split(':', 1)
                    if not value:
                        continue
                if not value:
                    value = filter_component
                if attribute:
                    matcher = MatchFile(attribute, value)
                else:
                    matcher = MatchFile(self.SEARCH_INFO_KEY, value)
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


class ActorsList(AssetList):

    CATEGORY = 'Ac'
    ICON = 'actor'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

    @classmethod
    def default_editors(cls):
        return ['Maya', 'Blender']

    @classmethod
    def mapped_type(cls):
        return LibraryFile

    def _configure_child(self, child):
        super(ActorsList, self)._configure_child(child)


class LightsList(AssetList):

    CATEGORY = 'L'
    ICON = 'light'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

    @classmethod
    def default_editors(cls):
        return ['Maya', 'Blender']

    @classmethod
    def mapped_type(cls):
        return LibraryFile

    def _configure_child(self, child):
        super(LightsList, self)._configure_child(child)


class ModelsList(AssetList):

    CATEGORY = 'M'
    ICON = 'model'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

    @classmethod
    def default_editors(cls):
        return ['Maya', 'Blender']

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
        return ['Maya', 'Blender']

    @classmethod
    def default_extensions(cls):
        return ['.ma']


class ImagesList(AssetList):

    CATEGORY = 'I'
    ICON = 'texture'

    @classmethod
    def default_editors(cls):
        return ['Photoshop', 'Illustrator', 'After Effects', 'Nuke']

    @classmethod
    def default_extensions(cls):
        return ['.jpg', '.jpeg', '.png', '.raw', '.bmp', '.gif', '.exr']


class HDRIList(ImagesList):
    CATEGORY = 'H'
    ICON = 'hdri'

    @classmethod
    def default_editors(cls):
        return ['Photoshop', 'Illustrator', 'After Effects', 'Nuke']

    @classmethod
    def default_extensions(cls):
        return ['.jpg', '.jpeg', '.png', '.exr']


class PythonScriptsList(AssetList):
    CATEGORY = 'Sc'
    ICON = 'python'

    @classmethod
    def default_editors(cls):
        return ['Sublime Text']

    @classmethod
    def default_extensions(cls):
        return ['.py', '.pyc']


class Files(flow.Object):

    _folder = flow.Parent()
    _path = flow.Computed()

    _next_id = flow.IntParam(1)

    models = flow.Child(ModelsList)
    actors = flow.Child(ActorsList)
    lights = flow.Child(LightsList)
    shaders = flow.Child(ShadersList)
    images = flow.Child(ImagesList)
    hdri = flow.Child(HDRIList).ui(label='HDRI')
    py_script = flow.Child(PythonScriptsList).ui(label='HDRI')
    # favorites = flow.Child(AssetList)

    MODEL, ACTOR, IMAGE, SHADER, LIGHTS, HDR, PY_SCRIPT = \
        ModelsList.CATEGORY, ActorsList.CATEGORY, ImagesList.CATEGORY, \
        ShadersList.CATEGORY, LightsList.CATEGORY, HDRIList.CATEGORY, PythonScriptsList.CATEGORY

    def __init__(self, parent, name):
        super(Files, self).__init__(parent, name)

        self.assets = OrderedDict()
        self.assets[self.MODEL] = self.models
        self.assets[self.ACTOR] = self.actors
        self.assets[self.LIGHTS] = self.lights
        self.assets[self.IMAGE] = self.images
        self.assets[self.SHADER] = self.shaders
        self.assets[self.HDR] = self.hdri
        self.assets[self.PY_SCRIPT] = self.py_script

    def path(self):
        return self._path.get()

    def compute_child_value(self, child_value):
        if child_value is self._path:
            self._path.set(self._folder.path())
        else:
            super(Files, self).compute_child_value(child_value)

    def clear(self):
        import shutil
        for assets in self.assets.values():
            assets.clear()
        shutil.rmtree(self.path())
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
        print("Import %r to %r" % (uni_path, self.path()))
        if not uni_path.startswith(self.path().replace('\\', '/')):
            uni_path = self.import_file(category, path, data.get('name'), self.next_id()).replace('\\', '/')
        file_document = {
            'filename':  os.path.basename(uni_path),
            'name':  os.path.basename(uni_path).rsplit('_', 1)[0],
            'tags': '',
            'author': 'Unknown',
            '_original_path': path,
            '_imported_date': date.today().strftime('%A %d. %B %Y')
        }
        file_document.update(data)
        return category, assets_list.add(uni_path, file_document)

    def import_file(self, category, path, name, file_id):
        assets_list = self.assets[category]
        imported_folder = os.path.join(self.path(), assets_list.name().title())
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
        print("Import to %r" % new_path)
        shutil.copyfile(path, new_path)
        return new_path

    def update_file_thumbnail(self, category, file_path, thumbnail):
        if isinstance(thumbnail, basestring):
            if not os.path.isfile(thumbnail):
                raise RuntimeError("%r is not a vaild thumbnail" % thumbnail)

        thumbnail_path = self.import_thumbnail(category, file_path, thumbnail)
        self.assets[category].update(file_path, **{AssetList.THUMBNAIL_KEY: thumbnail_path})

    def import_thumbnail(self, category, file_path, thumbnail):
        from qtpy import QtGui, QtCore

        file_thumbnail_path, original_thumbnail_path = self.assets[category].compute_thumbnail_path(file_path)
        if isinstance(thumbnail, basestring):
            thumb = QtGui.QImage(thumbnail)
            if thumb.isNull():
                raise RuntimeError("%r is not a valid thumbnail" % thumb)
        else:
            thumb = thumbnail
        thumb.save(original_thumbnail_path, "PNG")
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

    library_path = flow.Param('').ui(editable=False)
    explore = flow.Child(ExploreBrowserAction)
    import_file_action = flow.Child(ImportFileAction).ui(label="Import File")
    _import_file_action = flow.Child(ImportFileConnectAction)
    files = flow.Child(Files)

    def path(self):
        return self.library_path.get()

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
                try:
                    cat['style']['icon'] = resources.get('icons.flow', asset_list.ICON)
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
        tags = set()
        for category in self.files.categories():
            asset_list = self.files.get_assets_list(category)
            tags.update([tag.strip() for tag in asset_list.used_tags.get() if tag.strip()])
        return list(tags)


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
        if not self.path():
            return self.get_result(close=False)
        self._browser.add(self.path())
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
        if not os.path.isdir(self._parent.path()):
            raise RuntimeError("%s path is not valid ! (%s)" % (self._parent.name(), self._parent.path()))
        library_path = os.path.join(self._parent.path(), library_name)
        library = super(Libraries, self).add(library_name, object_type)
        library.library_path.set(library_path.replace('\\', '/'))
        return library


class OpenLibraryBrowserAction(flow.Action):

    ICON = 'supalib'

    _parent = flow.Parent()

    def __init__(self, parent, name):
        import uuid

        super(OpenLibraryBrowserAction, self).__init__(parent, name)
        self.target_id = str(uuid.uuid4())

    def allow_context(self, context):
        try:
            self._parent.get_library()
        except (NotImplementedError, AttributeError, TypeError):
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
    libraries = flow.Param(DEFAULT_LIBRAIRIES)
    library_name = flow.Param(DEFAULT_LIBRARY)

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
