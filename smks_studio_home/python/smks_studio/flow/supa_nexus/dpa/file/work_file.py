import os

from kabaret import flow

from smks_kabaret.action import BasicAction
from smks_kabaret.utils import inherited

from . import File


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


class WorkFile(File):

    initialize = flow.Child(InitializeFileAction)

    def import_input(self, input):
        pass

    def do_init(self, settings, inputs, async):
        working_path = self.working_path()
        try:
            os.makedirs(os.path.dirname(working_path))
        except OSError:
            pass
        with open(working_path, 'w') as fp:
            fp.write('#\n# init file for %s\n#\n' % (self.oid(),))


class AvailableWorkType(flow.values.ChoiceValue):

    _task = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableWorkType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        self.choices_dict = self._task.available_work_file_types()
        return self.choices_dict.keys()

    def get_type(self):
        return self.choices_dict.get(self.get())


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


class WorkFiles(flow.Map):

    _parent = flow.Parent()
    add_work_file = flow.Child(AddWorkFileAction)

    @classmethod
    def mapped_type(cls):
        return WorkFile

    def columns(self):
        return ['Path']

    def _fill_row_cells(self, row, item):
        row['Path'] = item.path()

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name('C%04i' % id):
            id = id + 1
        return 'C%04i' % id

    def add(self, filename, object_type=None):
        if not filename:
            filename = self._parent.name()

        current_files = self.mapped_items()
        new_entry = super(WorkFiles, self).add(self.new_entry_name(), object_type)
        new_entry.filename.set(filename)
        basename, ext = os.path.split(filename)
        i = 1
        for file in current_files:
            if file.path() == new_entry.file_path():
                i = i + 1
                new_entry.file_path.set(basename + ('%02d' % i) + ext)
        return new_entry
