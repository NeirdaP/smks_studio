import glob
import os
import random
import pymongo
import sqlite3
from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

from ...organ.action.edit_action import ExploreEditAction


class ExploreBrowserAction(ExploreEditAction):

    _folder = flow.Parent()

    def _get_edited_path(self, button):
        return self._folder.path.get().replace('/', '\\')


class ReloadFolderAction(ExploreEditAction):
    _folder = flow.Parent()

    get_subfolder_files = flow.Param(False).ui(editor='bool')
    max_files = flow.Param('')

    CANCEL, OK = 'Cancel', 'Reload'

    TAGS = [
        'HD',
        '8K',
        'QUICK',
        'normal',
        'free',
        'commercial',
        'smks',
        'yolo'
    ]

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will detect all files at path %r" % self._folder.path.get())
        return [self.CANCEL, self.OK]

    @classmethod
    def random_tags(cls):
        tags = set()
        for i in range(random.randint(1, len(cls.TAGS) / 2)):
            tags.add(cls.TAGS[random.randint(0, len(cls.TAGS) - 1)])
        return tags

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.max_files.get():
            max_files = int(self.max_files.get())
        else:
            max_files = -1
        self._folder.files.clear()
        if self.get_subfolder_files.get():
            i = 0
            for root, dirnames, filenames in os.walk(self._folder.path.get()):
                dirnames[:] = [d for d in dirnames if not d[0] == '.']
                if os.path.basename(root).startswith('.'):
                    continue
                filenames = [f for f in filenames if not f[0] == '.']
                for filename in filenames:
                    if filename.startswith('.'):
                        continue
                    category, path = self._folder.add(os.path.join(root, filename))
                    if category:
                        self._folder.set_tags(category, path, self.random_tags())
                    i = i + 1
                if 0 <= max_files < i:
                    break
                self._folder.touch()
                self._folder.files.touch()
        else:
            root = self._folder.path.get()
            for filename in os.listdir(root):
                path = os.path.join(root, filename)
                if os.path.isfile(path):
                    category, path = self._folder.add(os.path.join(root, filename))
                    if category:
                        self._folder.set_tags(category, path, self.random_tags())

        self._folder.touch()
        self._folder.files.touch()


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


class File(flow.Object):

    _files = flow.Parent()

    path = flow.Param('').ui(editable=False, hidden=True)
    author = flow.Param('').watched()
    explore_action = flow.Child(ExploreFileAction).ui(label="Explore")
    open_action = flow.Child(OpenFileAction).ui(label="Open")

    tags = flow.Param(FileTags.get_default(), FileTags).watched()

    def __init__(self, parent, name):
        super(File, self).__init__(parent, name)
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


class ModelFile(File):

    editor = flow.Param('').watched()

    def configure(self, data):
        self.editor.set(data.get('editor'))
        super(ModelFile, self).configure(data)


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

    @classmethod
    def default_extensions(cls):
        return []

    def __init__(self, parent, name):
        super(AssetList, self).__init__(parent, name)
        if not self.extensions.get():
            self.extensions.set(self.default_extensions())
            self.extensions.defaults.set(self.extensions.get())
        self.mapping = {}

    def clear(self):
        self.paths.revert_to_default()
        self.files.set({})
        self.mapping.clear()

    def add(self, path, file_document, process_thumb=False):
        path = path.replace('\\', '/')
        self.paths.add(path, 0)
        file_document['_category'] = self.CATEGORY
        self.files.set_key(path, file_document)
        if process_thumb:
            self.update_thumbnail(path)

    def mapped_names(self, page_num=0, page_size=None):
        return self.mapping.values()

    def get_file(self, path):
        if path not in self.mapping:
            self.mapping[path] = "F%04d" % len(self.mapping)
            file = self.get_mapped(self.mapping[path])
            file.path.set(path)
            self._configure_child(file)
            return file
        return self.get_mapped(self.mapping[path])

    @classmethod
    def mapped_type(cls):
        return File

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

    def update_file(self, file, param, value):
        path = file.path.get()
        file_doc = self.get(path)
        file_doc[param] = value
        self.set(path, file_doc)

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
                matcher = self.MatchPath(value)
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

    def find_files_by_tag(self, tags, file_filter=''):
        file_filter = file_filter.lower()
        files = []
        lower_tags = [tag.lower() for tag in tags]
        for entry in [file for file in self.files.get() if file_filter in file[0].lower()]:
            for tag in lower_tags:
                for value in entry[1].values():
                    if tag in value:
                        files.append(entry)
                        break
        return files


class ModelsList(AssetList):

    CATEGORY = 'M'
    ICON = 'model'

    @classmethod
    def default_extensions(cls):
        return ['.ma', '.fbx', '.3ds', '.obj', '.blend']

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
                                            models._on_blast_ended(success, blast, scene_path), True)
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

        print(scene_path, blast_path, blast.path, blast_img)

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
        return ModelFile

    def _configure_child(self, child):
        super(ModelsList, self)._configure_child(child)
        if child.path.get() and child.path.get().endswith('ma'):
            child.editor.set("Maya 2015")
        else:
            child.editor.set("?")


class ShadersList(AssetList):

    CATEGORY = 'S'
    ICON = 'shader'

    @classmethod
    def default_extensions(cls):
        return ['.ma']


class ImagesList(AssetList):

    CATEGORY = 'I'
    ICON = 'image'

    @classmethod
    def default_extensions(cls):
        return ['.jpg', '.jpeg', '.png', '.raw', '.bmp', '.gif']


class Files(flow.DynamicMap):

    _folder = flow.Parent()
    path = flow.Computed()
    sqlite_DB_path = flow.Computed()

    models = flow.Child(ModelsList)
    shaders = flow.Child(ShadersList)
    images = flow.Child(ImagesList)
    favorites = flow.Child(AssetList)

    MODEL, IMAGE, SHADER, LIGHTS, HDR, FAVORITE = 'M', 'I', 'S', 'L', 'H', 'F'

    def __init__(self, parent, name):
        super(Files, self).__init__(parent, name)
        self.sql_path = os.path.join(self._folder.path.get(), 'files.db')
        initialized = os.path.isfile(self.sql_path)
        self.connection = sqlite3.connect(self.sql_path)
        self.cursor = self.connection.cursor()
        self.connection.execute("PRAGMA read_uncommitted = true;")
        if not initialized:
            self.cursor.execute("CREATE TABLE files (id INTEGER PRIMARY KEY AUTOINCREMENT, path varchar(512), "
                                "author varchar(32))")
            self.cursor.execute("CREATE TABLE files_tags "
                                "(file_id INTEGER, tag_name varchar(32), "
                                "FOREIGN KEY(file_id) REFERENCES files(id))")
            self.cursor.execute("CREATE UNIQUE INDEX file_index "
                                "on files (path)")
            self.connection.commit()

        try:
            self.cursor.execute("SELECT author FROM files")
        except sqlite3.OperationalError:
            self.cursor.execute("ALTER TABLE files ADD COLUMN author varchar(32)")
            self.connection.commit()

        self.mongo_client = pymongo.MongoClient()
        self.mongo_db = self.mongo_client['supalib']
        if not self.mongo_db.files.find({}).count():
            self.mongo_db.files.create_index([('path', pymongo.TEXT)])

        self.assets = OrderedDict()
        self.assets[self.MODEL] = self.models
        self.assets[self.IMAGE] = self.images
        self.assets[self.SHADER] = self.shaders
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

    def __del__(self):
        self.connection.commit()
        self.connection.close()

    def compute_child_value(self, child_value):
        if child_value is self.sqlite_DB_path:
            self.sqlite_DB_path.set(self.sql_path)
        elif child_value is self.path:
            self.path.set(self._folder.path.get())
        else:
            super(Files, self).compute_child_value(child_value)

    def mapped_type(cls):
        return File

    def has_file(self, file_path):
        file_path = file_path.replace('\\', '/')
        for file in self.mapped_items():
            if file.path() == file_path:
                return True
        return False

    def columns(self):
        return ['File']

    def _fill_row_cells(self, row, item):
        row['File'] = item.path.get().replace(self._folder.path.get(), '')

    def touch(self):
        super(Files, self).touch()
        self.connection.commit()

    def clear(self):
        self.connection.commit()
        self.cursor.execute("DELETE FROM files")
        self.cursor.execute("DELETE FROM files_tags")
        self.connection.commit()
        self.mongo_db.files.remove({})
        for assets in self.assets.values():
            assets.clear()

    def add(self, path, category=None):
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

        author = str(os.stat(path).st_uid)
        uni_path = path.replace('\\', '/')
        if not uni_path.startswith(self.path.get().replace('\\', '/')):
            import shutil

            imported_folder = os.path.join(self.path.get(), '_Imported_')
            if not os.path.exists(imported_folder):
                os.makedirs(imported_folder)
            new_path = os.path.join(imported_folder, os.path.basename(path).split('=')[-1])
            shutil.copyfile(path, new_path)
            uni_path = new_path.replace('\\', '/')
        file_document = {'filename':  os.path.basename(uni_path), 'tags': '', 'author': author}
        self.assets[category].add(uni_path, file_document, True)
        return category, uni_path

    def set_tags(self, category, file_path, tags):
        file_data = self.assets[category].get(file_path)
        file_data['tags'] = ' '.join([tag.lower() for tag in tags])
        self.assets[category].set(file_path, file_data)

    def update_file_tags(self, file):
        if file.category.get() and file.category.get() != '?':
            path = file.path.get()
            file_doc = self.assets[file.category.get()].get(path)
            file_doc['tags'] = ' '.join([tag.lower() for tag in file.tags.get()])
            self.assets[file.category.get()].set(path, file_doc)

    def sql_all_files(self):
        self.cursor.execute('SELECT id, path, GROUP_CONCAT(tag_name)'
                            ' FROM files LEFT JOIN files_tags ON id=file_id GROUP BY id')
        result = dict()
        for row in self.cursor.fetchall():
            result[row[0]] = {'path': row[1], 'tags': row[2].split(',') if row[2] else []}
        return result

    def sql_find_files(self, filter):
        if not filter:
            self.cursor.execute('SELECT path FROM files')
        else:
            self.cursor.execute('SELECT path FROM files WHERE path like ? GROUP BY id', ('%'+filter+'%',))
        return [row[0] for row in self.cursor.fetchall()]

    def sql_find_files_from_tag(self, tag, file_filter=''):
        if not file_filter and not tag:
            self.cursor.execute('SELECT id, path, GROUP_CONCAT(tag_name) FROM files LEFT JOIN files_tags ON id=file_id '
                                ' GROUP BY id')
        else:
            self.cursor.execute('SELECT id, path, GROUP_CONCAT(tag_name) FROM files LEFT JOIN files_tags ON id=file_id '
                                ' WHERE tag_name like ? AND path like ? GROUP BY id', ('%'+tag+'%', '%'+file_filter+'%'))
        result = dict()
        for row in self.cursor.fetchall():
            result[row[0]] = {'path': row[1], 'tags': row[2].split(',') if row[2] else []}
        return result

    def mongo_all_files(self):
        return self.mongo_db.files.find()

    def mongo_find_files(self, filter):
        return self.mongo_db.files.find({'$text': {'$search': filter}})

    def mongo_find_files_from_tag(self, tag):
        return self.mongo_db.files.find({'tags': { '$regex': '[^\\s]*%s[^\\n]*' % tag, '$options': "i" }})

    def redis_all_files(self):
        files = []
        for asset in self.assets.values():
            files += asset.get_all()
        return files

    def redis_find_files(self, filter):
        files = []
        for asset in self.assets.values():
            files += asset.find_files(filter)
        return files

    def redis_find_files_from_tag(self, tag, file_filter=''):
        files = []
        for asset in self.assets.values():
            files += asset.find_files_by_tag(tag, file_filter)
        return files

    def get_assets_list(self, category):
        return self.assets[category]

    def categories(self):
        return self.assets.keys()


class SpeedTestAction(flow.Action):

    _folder = flow.Parent()

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the database and "
                         "measure the actual time taken to read all file entries")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        start = time.time()
        count = len(self._folder.files)
        for item in self._folder.files.mapped_items():
            path = item.path.get()
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            count = len(self._folder.files)
            for item in self._folder.files.mapped_items():
                path = item.path.get()
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class RedisSpeedTestAction(flow.Action):

    _folder = flow.Parent()

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the database and "
                         "measure the actual time taken to read all file entries")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        start = time.time()
        files = self._folder.files.redis_all_files()
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.redis_all_files()
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class SQLSpeedTestAction(flow.Action):

    _folder = flow.Parent()

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the sql database and "
                         "measure the actual time taken to read all file entries")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        start = time.time()
        all_files = self._folder.files.sql_all_files()
        count = len(all_files)
        for item in all_files:
            path = item
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            all_files = self._folder.files.sql_all_files()
            count = len(all_files)
            for item in all_files:
                path = item
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class MongoSpeedTestAction(flow.Action):

    _folder = flow.Parent()

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the mongo database and "
                         "measure the actual time taken to read all file entries")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        start = time.time()
        all_files = self._folder.files.mongo_all_files()
        count = all_files.count()
        for item in all_files:
            path = item['path']
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            all_files = self._folder.files.mongo_all_files()
            count = all_files.count()
            for item in all_files:
                path = item['path']
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class FileSystemSpeedTestAction(flow.Action):

    _folder = flow.Parent()

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the database and "
                         "measure the actual time taken to read all file entries from the file system")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        max_files = len(self._folder.files) - 2

        start = time.time()
        files = self._folder.get_all_files_from_filesystem(max_files)
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.get_all_files_from_filesystem(max_files)
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class SearchSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    filter = flow.Param('mov')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the redis database and "
                         "measure the actual time taken to search a file corresponding to the filter")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        filter = self.filter.get()

        start = time.time()
        count = len(self._folder.files)
        found_items = [item for item in self._folder.files.mapped_items() if filter in item.path.get()]
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            count = len(self._folder.files)
            found_items = [item for item in self._folder.files.mapped_items() if filter in item.path.get()]
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (count, first_duration, total_duration, len(found_items)))

        return self.get_result(close=False)


class RedisSearchSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    filter = flow.Param('mov')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the redis database and "
                         "measure the actual time taken to search a file corresponding to the filter")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        filter = self.filter.get()

        start = time.time()
        found_items = self._folder.files.redis_find_files(filter)
        count = len(found_items)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            found_items = self._folder.files.redis_find_files(filter)
            count = len(found_items)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, len(found_items)))

        return self.get_result(close=False)


class SQLSearchSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    filter = flow.Param('mov')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the sql database and "
                         "measure the actual time taken to search a file corresponding to the filter")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        filter = self.filter.get()

        start = time.time()
        files = self._folder.files.sql_find_files(filter)
        count = len(files)
        found_items = files
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.sql_find_files(filter)
            count = len(files)
            found_items = files
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, len(found_items)))

        return self.get_result(close=False)


class MongoSearchSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    filter = flow.Param('mov')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the sql database and "
                         "measure the actual time taken to search a file corresponding to the filter")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        filter = self.filter.get()

        start = time.time()
        files = self._folder.files.mongo_find_files(filter)
        count = files.count()
        found_items = list(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.mongo_find_files(filter)
            count = files.count()
            found_items = list(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, len(found_items)))

        return self.get_result(close=False)


class FileSystemSearchSpeedTestAction(flow.Action):
    _folder = flow.Parent()
    filter = flow.Param('mov')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the sql database and "
                         "measure the actual time taken to search a file corresponding to the filter by searching in"
                         " the file system")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time
        max_files = len(self._folder.files) - 2
        filter = self.filter.get()

        start = time.time()
        files = self._folder.find_files_from_filesystem(filter, max_files)
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.find_files_from_filesystem(filter, max_files)
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total matched items: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class SearchTagSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    tag = flow.Param('free')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the redis database and "
                         "measure the actual time taken to search a file with the given tag")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        tag = self.tag.get()

        start = time.time()
        count = len(self._folder.files)
        found_items = [item for item in self._folder.files.mapped_items() if tag in item.tags.get()]
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            count = len(self._folder.files)
            found_items = [item for item in self._folder.files.mapped_items() if tag in item.tags.get()]
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total count: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (count, first_duration, total_duration, len(found_items)))

        return self.get_result(close=False)


class SQLSearchTagSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    tag = flow.Param('free')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the redis database and "
                         "measure the actual time taken to search a file with the given tag")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        tag = self.tag.get()

        start = time.time()
        files = self._folder.files.sql_find_files_from_tag(tag)
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.sql_find_files_from_tag(tag)
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, count))

        return self.get_result(close=False)


class RedisSearchTagSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    tag = flow.Param('free')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the redis database and "
                         "measure the actual time taken to search a file with the given tag")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        tag = self.tag.get()

        start = time.time()
        files = self._folder.files.redis_find_files_from_tag(tag)
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.redis_find_files_from_tag(tag)
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, count))

        return self.get_result(close=False)


class MongoSearchTagSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    tag = flow.Param('free')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will ask the sql database and "
                         "measure the actual time taken to search a file with the given tag")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        tag = self.tag.get()

        start = time.time()
        files = self._folder.files.mongo_find_files_from_tag(tag)
        count = files.count()
        found_items = list(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.files.mongo_find_files_from_tag(tag)
            count = files.count()
            found_items = list(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("First request duration: %rs\n"
                         "one request average duration: %rs\n"
                         "Total matched items: %r" % (first_duration, total_duration, len(found_items)))
        print found_items
        return self.get_result(close=False)


class FileSystemSearchTagSpeedTestAction(flow.Action):

    _folder = flow.Parent()
    tag = flow.Param('free')

    CANCEL, OK = 'Quit', 'Run'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will measure the actual time taken to search a file with the given tag from "
                         "filesystem")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import time

        tag = self.tag.get()
        max_files = len(self._folder.files) - 2

        start = time.time()
        files = self._folder.find_files_tag_from_filesystem(tag, max_files)
        count = len(files)
        end = time.time()
        first_duration = end - start

        total_duration = 0
        for i in range(100):
            start = time.time()
            files = self._folder.find_files_tag_from_filesystem(tag, max_files)
            count = len(files)
            end = time.time()
            total_duration = total_duration + (end - start)
        total_duration = total_duration / 100

        self.message.set("Total matched items: %r items\n"
                         "First request duration: %rs\n"
                         "one request average duration: %rs\n" % (count, first_duration, total_duration))

        return self.get_result(close=False)


class Folder(flow.Object):

    path = flow.Param('').ui(editable=False)
    explore = flow.Child(ExploreBrowserAction)
    files = flow.Child(Files)
    reload = flow.Child(ReloadFolderAction)

    flow_speed_test = flow.Child(SpeedTestAction)
    flow_search_speed_test = flow.Child(SearchSpeedTestAction)
    flow_tag_seach_speed_test = flow.Child(SearchTagSpeedTestAction)

    redis_speed_test = flow.Child(RedisSpeedTestAction)
    redis_search_speed_test = flow.Child(RedisSearchSpeedTestAction)
    redis_tag_seach_speed_test = flow.Child(RedisSearchTagSpeedTestAction)

    sql_speed_test = flow.Child(SQLSpeedTestAction)
    sql_search_speed_test = flow.Child(SQLSearchSpeedTestAction)
    sql_tag_seach_speed_test = flow.Child(SQLSearchTagSpeedTestAction)

    mongo_speed_test = flow.Child(MongoSpeedTestAction)
    mongo_search_speed_test = flow.Child(MongoSearchSpeedTestAction)
    mongo_tag_seach_speed_test = flow.Child(MongoSearchTagSpeedTestAction)

    file_system_speed_test = flow.Child(FileSystemSpeedTestAction)
    file_system_search_speed_test = flow.Child(FileSystemSearchSpeedTestAction)
    file_system_tag_seach_speed_test = flow.Child(FileSystemSearchTagSpeedTestAction)

    _add_file_action = flow.Child(AddFlowFileAction)

    def add(self, file_path, category=None):
        return self.files.add(file_path, category)

    def set_tags(self, category, file_path, tags):
        self.files.set_tags(category, file_path, tags)

    def get_categories(self):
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

    def find_files(self, category, filter):
        return self.files.get_assets_list(category).find_files(filter)

    def get_file(self, category, path):
        return self.files.get_assets_list(category).get_file(path)

    def get_all_files_from_filesystem(self, max_files=-1):
        path = self.path.get()
        i = 0
        files = []
        for root, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames if not d[0] == '.']
            if os.path.basename(root).startswith('.'):
                continue
            filenames = [f for f in filenames if not f[0] == '.']
            for filename in filenames:
                if filename.startswith('.'):
                    continue
                files.append(os.path.join(root, filename))
                i = i + 1
            if 0 <= max_files < i:
                break
        return files

    def find_files_from_filesystem(self, filter, max_files=-1):
        import fnmatch
        path = self.path.get()
        i = 0
        files = []
        filter = '*%s*' % filter
        for root, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames if not d[0] == '.']
            if os.path.basename(root).startswith('.'):
                continue
            filenames = [f for f in filenames if not f[0] == '.']
            for filename in filenames:
                if filename.startswith('.'):
                    continue
                if fnmatch.fnmatch(filename, filter):
                    files.append(os.path.join(root, filename))
                i = i + 1
            if 0 <= max_files < i:
                break
        return files

    def find_files_tag_from_filesystem(self, tag_filter, max_files=-1):
        path = self.path.get()
        i = 0
        files = []
        for root, dirnames, filenames in os.walk(path):
            dirnames[:] = [d for d in dirnames if not d[0] == '.']
            if os.path.basename(root).startswith('.'):
                continue
            filenames = [f for f in filenames if not f[0] == '.']
            for filename in filenames:
                if filename.startswith('.'):
                    continue
                try:
                    meta_path = os.path.join(root, '.meta', filename)
                except OSError:
                    continue
                meta_files = os.listdir(meta_path)
                for meta_file in meta_files:
                    if meta_file.startswith('tags'):
                        file_tag = meta_file.rsplit('=', 1)[1]
                        if tag_filter in file_tag:
                            files.append(os.path.join(root, filename))
                            break
                i = i + 1
            if 0 <= max_files < i:
                break
        return files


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


class Browser(flow.Map):

    add_folder = flow.Child(InitializeFolderAction)

    @classmethod
    def mapped_type(cls):
        return Folder

    def __init__(self, parent, name):
        super(Browser, self).__init__(parent, name)

    def has_folder(self, folder_path):
        folder_path = folder_path.replace('\\', '/')
        for folder in self.mapped_items():
            if folder.path() == folder_path:
                return True
        return False

    def columns(self):
        return ['Folder']

    def _fill_row_cells(self, row, item):
        row['Folder'] = item.path.get()

    def add(self, path, object_type=None):
        item_id = len(self) + 1
        item_name = 'Entry%03d' % item_id
        folder = super(Browser, self).add(item_name, object_type)
        folder.path.set(path.replace('\\', '/'))
