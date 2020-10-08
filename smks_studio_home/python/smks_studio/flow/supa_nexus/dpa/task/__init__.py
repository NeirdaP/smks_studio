# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import shutil

from kabaret import flow

from smks_kabaret.values.map import MapOfRefs

from smks_studio.flow.common.task.user_task import UserTask
from smks_studio.flow.supa_nexus.dpa.file.work_file import Works
from smks_studio.flow.common.file.path import FileMixin, FolderMixin


class TaskThumbnail(flow.ThumbnailInfo):

    _product = flow.Parent()

    def is_resource(self):
        return False

    def get_resource(self):
        return None

    def is_image(self):
        return os.path.isfile(self.get_path())

    def is_sequence(self):
        return False

    def get_path(self):
        names = self._product.references.mapped_names()
        if not len(names):
            return ""
        return self._product.references.get_mapped(names[0]).get_path()

    def get_first_last_fps(self):
        return 0, 0, 0


class Reference(flow.ThumbnailInfo, FileMixin):

    basename = flow.Param("")

    def get_thumbnail_object(self):
        return self

    def is_resource(self):
        return False

    def get_resource(self):
        return None

    def is_image(self):
        return os.path.isfile(self.path())

    def is_sequence(self):
        return False

    def get_path(self):
        return self.path()

    def get_first_last_fps(self):
        return 0, 0, 0

    def path_basename(self):
        return self.basename.get()


class AddReferenceAction(flow.Action):
    _references = flow.Parent()

    source = flow.Param('').ui(editor='path', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    CANCEL, OK = 'Cancel', 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new reference in %r" % self._references.path())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        entry_name = 'R%04i' % len(self._references)
        path = self.source.get()

        if not os.path.isfile(path):
            self.message.set("<font color='#F05656'>The file %r does not exist</font>" % path)
            return self.get_result(close=False)

        reference = self._references.add(entry_name)
        reference.basename.set(os.path.basename(path))

        try:
            os.makedirs(os.path.dirname(reference.path()))
        except OSError:
            pass
        shutil.copyfile(path, reference.path())
        self._references.touch()


class References(flow.Map, FolderMixin):

    add_reference = flow.Child(AddReferenceAction)

    @classmethod
    def mapped_type(cls):
        return Reference

    def path_basename(self):
        return 'REFS'


class ProductTask(UserTask):

    AVAILABLE_FILE_TYPES = dict()

    TYPE = "Product Creation"

    _tasks = flow.Parent()
    _thumbnail = flow.Child(TaskThumbnail)
    references = flow.Child(References).ui(inline_view=True, expanded=True)

    works = flow.Child(Works).ui(expanded=True)

    def __init__(self, parent, name):
        super(ProductTask, self).__init__(parent, name)
        self.head.set("<h2>%s %s</h2>" % (self.__class__.TYPE, self.title()))

    @classmethod
    def register_work_file_class(cls, work_file_class):
        from smks_studio.utils.python.string import titlelized
        file_type = titlelized(work_file_class.__name__)
        cls.AVAILABLE_FILE_TYPES[file_type] = work_file_class
        return work_file_class

    def get_thumbnail_object(self):
        return self._thumbnail

    def available_work_file_types(self):
        return self.AVAILABLE_FILE_TYPES

    def default_work_file_type_name(self):
        return next(iter(self.AVAILABLE_FILE_TYPES.keys()))

    def get_inputs(self):
        return self.input.mapped_items()

    def add_work_file(self, name, type):
        self.works.add(name, type)
