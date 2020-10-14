import os

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin, FileMixin

from smks_studio.flow.supa_nexus.dpa.file.input import Input


class AvailableWorkType(flow.values.ChoiceValue):

    _task = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableWorkType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        if not self.choices_dict:
            self.choices_dict = self._task.available_work_types()
            default = self._task.default_work_file_type_name()
            if default:
                self.set(default)
            elif not self.get():
                try:
                    self.set(next(iter(self.choices_dict.keys())))
                except StopIteration:
                    pass
        return self.choices_dict.keys()

    def get_type(self):
        return self.choices_dict[self.get()]


class AddWorkAction(SmksAction):

    _files = flow.Parent()
    _task = flow.Parent(2)
    _group = flow.Parent(4)

    type = flow.Param('', AvailableWorkType)
    filename = flow.Param('')

    DEFAULT_MESSAGE = 'Add new work:'
    OK = 'Add'

    def __init__(self, parent, name):
        super(AddWorkAction, self).__init__(parent, name)
        self.filename.set('')
        try:
            self.filename.set_default_value("%s-%s" % (self._group.files_prefix(), self._task.name()))
        except AttributeError:
            self.filename.set_default_value("%s-%s" % (self._group.name(), self._task.name()))

    def run(self, button):
        if button == self.CANCEL:
            return
        self._files.add(self.filename.get(), self.type.get_type())
        self._files.touch()
        self._task.touch()


class InitializeAction(SmksAction):

    _work = flow.Parent()

    DEFAULT_MESSAGE = 'Initialize:'
    OK, FORCE = 'Initialize', 'Override'

    def get_buttons(self):
        path = self._work.file.path()
        if os.path.isfile(path):
            self.set_warning_message("The file %s already exists" % path, "Override it ?")
            return [self.CANCEL, self.FORCE]
        self.message.set("Initialize %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        return self._work.initialize()


class EditFile(ActionMirror):

    _work = flow.Parent()

    def __init__(self, parent, name):
        super(EditFile, self).__init__(parent, name)
        self.set_mirrored_action(self._work.file.get_edit_action())


class Work(flow.Object, flow.InjectionProvider, FolderMixin):

    _works = flow.Parent()
    _task = flow.Parent(2)

    basename = flow.Param("").ui(hidden=True).watched()

    with flow.group("Actions"):
        initialize_action = flow.Child(InitializeAction).ui(label="Initialize")
        edit = flow.Child(EditFile)

    with flow.group("Files"):
        file = flow.Child(File).injectable(True).ui(expanded=True)

    def __init__(self, parent, name):
        super(Work, self).__init__(parent, name)
        if self.file._basename.get() != self.basename.get():
            self.file._basename.set(self.basename.get())

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self.basename.get())

    def _injection_provider(self, slot_name, default_type):
        return None

    def initialize(self):
        try:
            os.makedirs(os.path.dirname(self.file.path()))
        except OSError:
            pass
        with open(self.file.path(), 'w'):
            pass

    def path(self):
        return self._works.path()

    def summary(self):
        return self.file.summary()

    def get_settings(self):
        return self._task.get_settings()


class Works(flow.Map, FolderMixin):

    _parent = flow.Parent()
    add_work_file = flow.Child(AddWorkAction)

    @classmethod
    def mapped_type(cls):
        return Work

    def path_basename(self):
        return super(Works, self).path_basename().upper()

    def columns(self):
        return ['Name', 'Type', 'Summary']

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.python.string import titlelized

        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = titlelized(item.__class__.__name__)
        row['Summary'] = item.summary()

    def _fill_row_style(self, style, item, row):
        item.file._fill_ui(style)

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name('W%04i' % id):
            id = id + 1
        return 'W%04i' % id

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._parent.name()

        current_files = self.mapped_items()
        try:
            new_entry = super(Works, self).add(basename, object_type)
        except (ValueError, TypeError):
            new_entry = super(Works, self).add(self.new_entry_name(), object_type)
        new_entry.basename.set(basename)
        basename, ext = os.path.splitext(basename)
        i = 1
        for file in current_files:
            if file.path() == new_entry.path():
                i = i + 1
                new_entry.basename.set('%s%02d%s' % (basename, i, ext))
        new_entry.file._basename.set(new_entry.basename.get())
        return new_entry
