import os

from kabaret import flow

from smks_kabaret.action import BasicAction
from smks_kabaret.utils import inherited

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin


class InitializeFileAction(BasicAction):
    _file = flow.Parent()

    asynchronous = flow.SessionParam(False).ui(editor='bool', label='Run as background task')

    MESSAGE = "You are about to initialize %s.<br/>\nContinue ?"
    CANCEL, OK = "Cancel", "Initialize"

    @inherited
    def get_settings(self):
        return dict()

    @inherited
    def get_inputs(self):
        return []

    def get_buttons(self):
        self.message.set(self.MESSAGE % self._file.path())
        return self.BUTTONS

    def run(self, button):
        if button == self.CANCEL:
            return

        self._file.do_init(self.get_settings(), self.get_inputs(), self.asynchronous.get())


class AvailableWorkType(flow.values.ChoiceValue):

    _task = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableWorkType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        if not self.choices_dict:
            self.choices_dict = self._task.available_work_file_types()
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


class AddWorkFileAction(BasicAction):

    _files = flow.Parent()
    _task = flow.Parent(2)

    type = flow.Param('', AvailableWorkType)
    filename = flow.Param('')

    MESSAGE = 'Add new work:'
    OK = 'Add'

    def __init__(self, parent, name):
        super(AddWorkFileAction, self).__init__(parent, name)
        if not self.filename.get():
            self.filename.set(self._task.name())

    def run(self, button):
        if button == self.CANCEL:
            return
        self._files.add(self.filename.get(), self.type.get_type())
        self._files.touch()
        self._task.touch()


class WorkFiles(flow.Map, FolderMixin):

    _parent = flow.Parent()
    add_work_file = flow.Child(AddWorkFileAction)

    @classmethod
    def mapped_type(cls):
        return File

    def columns(self):
        return ['Path', 'Type']

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.python.string import titlelized

        row['Path'] = os.path.relpath(item.path(), self._parent.path())
        row['Type'] = titlelized(item.__class__.__name__)

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name('C%04i' % id):
            id = id + 1
        return 'C%04i' % id

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._parent.name()

        current_files = self.mapped_items()
        new_entry = super(WorkFiles, self).add(self.new_entry_name(), object_type)
        new_entry._basename.set(basename)
        basename, ext = os.path.splitext(basename)
        i = 1
        for file in current_files:
            if file.path() == new_entry.path():
                i = i + 1
                new_entry._basename.set('%s%02d%s' % (basename, i, ext))
        return new_entry
