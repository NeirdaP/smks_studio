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
        from smks_studio.utils.python.string import titlelized
        if not self.choices_dict:
            self.choices_dict = dict((titlelized(type.__name__), type) for type in self._task.available_work_types())
            default = self._task.get_default_work_type()
            if default:
                self.set(titlelized(default.__name__))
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

    type = flow.Param('', AvailableWorkType)
    filename = flow.Param('')

    DEFAULT_MESSAGE = 'Add new work:'
    OK = 'Add'

    def __init__(self, parent, name):
        super(AddWorkAction, self).__init__(parent, name)
        self.filename.set('')
        self.filename.set_default_value(self._task.get_work_default_name())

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

    main_source = flow.Connection(flow.Object).ui(hidden=True)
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


class CopyInputsIntoWorks(SmksAction):

    _works = flow.Parent()
    _task = flow.Parent(2)

    replace_existing = flow.BoolParam(False)
    use_original_name = flow.BoolParam(True)

    DEFAULT_MESSAGE = 'Copy inputs to work on it'
    OK = "Do it bro !"

    def run(self, button):
        import shutil
        if button is self.CANCEL:
            return
        for i, input in enumerate(self._works.get_inputs()):
            filepath = input.path()
            basename = os.path.basename(filepath)
            work_type = self._works.get_default_work_type(for_basename=basename)

            if self.use_original_name.get():
                basename = basename.split('.', 1)[0]
            else:
                basename = "%s_%s" % (self._task.get_work_default_name(), i)

            if work_type:
                if self._works.has_mapped_name(basename):
                    if not self.replace_existing.get():
                        continue
                    else:
                        work = self._works.get_mapped(basename)
                else:
                    work = self._works.add(basename, work_type)
                if not work.file.is_versioned():
                    work.file.add_to_versioning()
                shutil.copyfile(filepath, work.file.path())
                work.file.do_publish("Copy from input %s" % basename, False)
        self._works.touch()


class Works(flow.Map, FolderMixin):

    _task = flow.Parent()

    copy_inputs_into_works = flow.Child(CopyInputsIntoWorks)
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

    def get_inputs(self):
        return self._task.inputs.mapped_items()

    def get_default_work_type(self, for_basename=''):
        return self._task.get_default_work_type(for_basename=for_basename)

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._task.name()

        current_works = self.mapped_items()

        if not object_type:
            return self.get_default_work_type(for_basename=basename)

        try:
            new_entry = super(Works, self).add(basename, object_type)
        except (ValueError, TypeError):
            new_entry = super(Works, self).add(self.new_entry_name(), object_type)
        new_entry.basename.set(basename)
        basename, ext = os.path.splitext(basename)
        i = 1
        for work in current_works:
            if work.file.path() == new_entry.file.path():
                i = i + 1
                new_entry.basename.set('%s%02d%s' % (basename, i, ext))
        new_entry.file._basename.set(new_entry.basename.get())
        return new_entry
