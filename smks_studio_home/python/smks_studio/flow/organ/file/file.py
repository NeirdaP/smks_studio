import os

# lib imports

import kabaret.flow as flow
from .path import FileMixin, FolderMixin
from ..action.edit_action import ExploreEditAction
from ..jobs.local_job import RunJobAction, Jobs, OrganLocalJob
from ..utils.html import HtmlInfoLine

from browsing.browser import BrowserItem, Entry, SeqItem, DirItem, FileItem


# kabaret.flow.objects imports
# smks_studio.flow.organ imports

# smks_studio imports


class UpdateDependencies(flow.Action):

    _dependencies = flow.Parent()
    _file = flow.Parent(3)

    CANCEL, FORCE, OK = 'Cancel', 'Update Anyway', 'Update'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        last_modification = self._file.modification_date()
        if last_modification < self._dependencies.last_update.get():
            self.message.set("Dependencies is already up-to-date, want you update it anyway ?")
            return [self.CANCEL, self.FORCE]
        self.message.set("This action will check all dependencies findable in %s and update the dependencies list"
                          % self._file.path())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._dependencies.update(button == self.FORCE)
        self._dependencies.touch()


class DependencyItem(BrowserItem):

    pattern = flow.Param("").ui(editable=False)


class DisplayModeChoice(flow.values.MultiChoiceValue):
    ALL, ALL_TYPES, DIR_ONLY, FILE_ONLY, ALL_EXISTENCES, EXISTING, NOT_EXISTING = \
        'All', 'All Types', 'Directory Only', 'File Only', 'All Existences', 'Existing Only', 'Not Existing Only'
    CHOICES = [ALL, ALL_TYPES, DIR_ONLY, FILE_ONLY, ALL_EXISTENCES, EXISTING, NOT_EXISTING]

    @classmethod
    def default(cls):
        return [cls.ALL]

    def __str__(self):
        return ' - '.join(self.get())


class ExistenceChoice(flow.values.ChoiceValue):
    CHOICES = [DisplayModeChoice.ALL_EXISTENCES, DisplayModeChoice.EXISTING, DisplayModeChoice.NOT_EXISTING]

    @classmethod
    def default(cls):
        return DisplayModeChoice.ALL_EXISTENCES


class FileTypeChoice(flow.values.ChoiceValue):
    CHOICES = [DisplayModeChoice.ALL_TYPES, DisplayModeChoice.DIR_ONLY, DisplayModeChoice.FILE_ONLY]

    @classmethod
    def default(cls):
        return DisplayModeChoice.ALL_TYPES


class SetPatternAction(flow.Action):

    _pattern = flow.Parent()

    def needs_dialog(self):
        return False

    def pattern(self):
        raise NotImplementedError()

    def run(self, button):
        self._pattern.set(self.pattern())
        return self.get_result(close=False)


class SetReversionPatternAction(SetPatternAction):

    def pattern(self):
        return "*/*=*.*"


class SetAllPatternAction(SetPatternAction):

    _pattern = flow.Parent()

    def pattern(self):
        return ""


class FilePattern(flow.values.StringValue):

    reversionned = flow.Child(SetReversionPatternAction)
    all = flow.Child(SetAllPatternAction)


class SetDisplayMode(flow.Action):

    _dependencies = flow.Parent()

    existence = flow.Param(ExistenceChoice.default(), ExistenceChoice)
    file_type = flow.Param(FileTypeChoice.default(), FileTypeChoice)
    filter = flow.Param('', FilePattern)

    CANCEL, OK = 'Cancel', 'Set'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        display_mode = self._dependencies._display_mode.get()
        for choice in ExistenceChoice.CHOICES:
            if choice in display_mode:
                self.existence.set(choice)
                break
        for choice in FileTypeChoice.CHOICES:
            if choice in display_mode:
                self.file_type.set(choice)
                break
        return [self.CANCEL, self.OK]

    def run(self, button):
        self._dependencies._filter.set(self.filter.get())
        self._dependencies._display_mode.set([self.existence.get(), self.file_type.get()])
        self._dependencies.touch()


class DependencyBrowser(flow.DynamicMap):

    _file = flow.Parent(2)

    _files = flow.OrderedStringSetParam()

    _display_mode = flow.Param(DisplayModeChoice.default(), DisplayModeChoice)
    _filter = flow.Param('')

    last_update = flow.Param(0).ui(editor='datetime').ui(editable=False, hidden=True)
    update_dependencies = flow.Child(UpdateDependencies)
    set_display_mode = flow.Child(SetDisplayMode).ui(label="Display Mode...")

    @classmethod
    def mapped_type(cls):
        return DependencyItem

    def __init__(self, parent, name):
        super(DependencyBrowser, self).__init__(parent, name)
        self._entry_cache = {}

    def __len__(self):
        """
        avoid refresh cache while we just asking number of items
        """
        self.ensure_cache_is_updated()
        return len(self._entry_cache)

    def ensure_cache_is_updated(self):
        if self._entry_cache is None:
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entry_cache.keys()

    def mapped_names(self, page_num=0, page_size=None):
        self.refresh_cache()

        display_mode = self._display_mode.get()

        result = [(key, entry) for key, entry in self._entry_cache.items()]
        if DisplayModeChoice.DIR_ONLY in display_mode:
            result = [(key, entry) for key, entry in result if entry.is_dir()]
        elif DisplayModeChoice.FILE_ONLY in display_mode:
            result = [(key, entry) for key, entry in result if not entry.is_dir() and entry.extension]
        if DisplayModeChoice.EXISTING in display_mode:
            result = [(key, entry) for key, entry in result if os.path.exists(entry.full_path())]
        elif DisplayModeChoice.NOT_EXISTING in display_mode:
            result = [(key, entry) for key, entry in result if not os.path.exists(entry.full_path())]
        if self._filter.get():
            from fnmatch import fnmatch
            pattern = self._filter.get()
            result = [(key, entry) for key, entry in result if fnmatch(entry.full_path(), pattern)]
        return [key for key, entry in result]

    def _configure_child(self, child):
        entry = self._entry_cache[child.name()]
        child.set_file_entry(entry)
        child.pattern.set(entry.pattern)

    def columns(self):
        return ['File']

    def _fill_row_cells(self, row, item):
        row['File'] = item.display_name.get()

    def _fill_row_style(self, style, item, row):
        if not os.path.exists(item.full_path.get()):
            style['icon'] = 'dead_file'
        elif item.is_seq():
            style['icon'] = 'sequence'
        elif item.is_dir():
            style['icon'] = 'folder'
        else:
            style['icon'] = 'file'

    def clear(self):
        item_names = self._entry_cache.keys()
        self._entry_cache.clear()

        for name in item_names:
            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                # was not yet instantiated, nothing to destroy
                pass

    def refresh_cache(self):
        import os

        self.clear()

        for i, file in enumerate(self._files.get()):
            attr_name = 'C%04i' % (i,)
            directory, basename = os.path.split(file)
            entry = Entry.from_path('', directory, basename)
            entry.pattern = file
            self._entry_cache[attr_name] = entry

    def files(self):
        return self._files.get()

    def set(self, dependencies):
        import time
        self._files.revert_to_default()
        for file in dependencies:
            self._files.add(file, 0)
        self.last_update.set(time.time())

    def update(self, force=False):
        if not force:
            last_modification = self._file.modification_date()
            if last_modification < self.last_update.get():
                return
        self.set(self._file.list_dependencies())

    def summary(self):
        summary = str(self._display_mode)
        if self._filter.get():
            summary = summary + ' | filter: ' + self._filter.get()
        return summary


class PackageAction(RunJobAction):

    _file = flow.Parent(2)
    _dependencies = flow.Parent()

    destination_folder = flow.Param("")
    force = flow.Param(False).ui(editor="bool")

    CANCEL, OK = 'Cancel', 'Let\'s Do This Bro !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will fetch all dependencies of %s and bring it into %s folder.<br/>\n"
                         "If 'force' is unchecked, source files will be copied only if they are newer "
                         "than those in destination folder."
                         % (self._file.path(), self._file.path() + '.dependencies'))
        if not self.destination_folder.get():
            self.destination_folder.set(self._file.path() + '.dependencies')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._dependencies.package_jobs

    def _configure_job(self, job, button):
        job.destination_folder.set(self.destination_folder.get())
        job.force.set(self.force.get())

    def run(self, button):
        if button == self.CANCEL:
            return
        return super(PackageAction, self).run(button)


class PackageJob(OrganLocalJob):
    _dependencies = flow.Parent(2)
    _file = flow.Parent(3)

    destination_folder = flow.Param("").ui(editable=False)
    force = flow.Param(False).ui(editor="bool", editable=False)

    def get_log_filename(self):
        log_path = os.path.normpath(
            self._file.path() + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    @classmethod
    def copy_file(cls, source, destination_folder, destination_name='', force=True, logger=lambda message: None):
        import shutil

        if not destination_name:
            destination_name = os.path.basename(source)
        destination = os.path.join(destination_folder, destination_name)
        do_it = False
        if force or not os.path.exists(destination):
            do_it = True
        elif File.file_modification_date(source) > File.file_modification_date(destination):
            do_it = True

        if do_it:
            logger("Copying %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
            shutil.copyfile(source, destination)
        else:
            logger("Skipping Copy of %s -> %s" % (os.path.abspath(source), os.path.abspath(destination)))
        return destination

    @classmethod
    def copy_folder(cls, source, destination_folder, destination_name='', force=True, logger=lambda message: None):
        if not destination_name:
            destination_name = os.path.basename(source)
        destination_folder = os.path.join(destination_folder, destination_name)
        for root, dirs, files in os.walk(source):
            new_root = os.path.join(destination_folder, os.path.relpath(root, source))
            logger("Copying %s -> %s (%d files)" % (os.path.abspath(root), os.path.abspath(new_root), len(files)))
            logger("\tRoot: %s, Relative Dir: %s" % (os.path.abspath(root), os.path.relpath(root, source)))
            try:
                os.makedirs(new_root)
            except OSError as e:
                print e
            for file in files:
                cls.copy_file(os.path.join(root, file), new_root, file, force, logger)
        return destination_folder

    def finish(self):
        super(PackageJob, self).finish()
        self._dependencies.list.touch()
        self._dependencies.touch()

    def run_job(self, worker):
        import os
        import shutil
        import re

        worker.set_log_filename(self.get_log_filename())

        self._dependencies.list.update()

        dependencies = self._dependencies.list.files()
        replacements = []

        if not dependencies:
            worker.message("Nothing to do.")
            return

        nb_step = len(dependencies) * 2 + 1
        step = 0

        dependencies_folder = self.destination_folder.get() or self._file.path() + '.dependencies'
        force = self.force.get()
        try:
            os.makedirs(dependencies_folder)
        except OSError:
            pass

        separator_regex = re.compile(r"[\\/]+")
        path_dirname = os.path.realpath(self.root().project().path_dirname())
        for path in dependencies:
            worker.set_progress(step, nb_step, 'Import %r' % path)
            if os.path.exists(path) and path_dirname not in os.path.realpath(path):
                separator = separator_regex.search(path).group()
                try:
                    if os.path.isfile(path):
                        new_path = self.copy_file(path, dependencies_folder,
                                                  destination_name=os.path.basename(path).replace("=", "__"),
                                                  force=force, logger=worker.message)
                    else:
                        new_path = self.copy_folder(path, dependencies_folder,
                                                    destination_name=os.path.basename(path).replace("=", "__"),
                                                    force=force, logger=worker.message)
                except (IOError, shutil.Error) as e:
                    print e
                    new_path = path
                else:
                    new_path = separator.join(new_path.replace('\\', '/').split('/'))
            else:
                new_path = path
            replacements.append((path, new_path))
            step = step + 1

        worker.set_progress(step, nb_step, "Reading %s" % self._file.path())
        file_content = []
        with open(self._file.path(), "rb") as fp:
            while 1:
                data = fp.read(16)
                if not data:
                    break
                try:
                    data.decode('utf-8')  # from binary to text
                except UnicodeError:
                    file_content.append(bytearray(data))
                else:
                    file_content.append(data)

        if file_content:
            step_inc = (nb_step - step) / float(len(file_content))
            worker.set_progress(step, nb_step, "Processing replacements")
            current_text = ''
            new_content = []
            current_step = int(step)
            for data in file_content:
                try:
                    data.encode('utf-8')
                except (AttributeError, UnicodeError):
                    if current_text:
                        for old, new in replacements:
                            if old != new:
                                current_text = current_text.replace(old, new)
                        new_content.append(current_text)
                        current_text = ''
                    new_content.append(data)
                else:
                    current_text = current_text + data
                step = step + step_inc
                if int(step) != current_step:
                    current_step = int(step)
                    worker.set_progress(int(step), nb_step, "Processing replacements")
            if current_text:
                for old, new in replacements:
                    if old != new:
                        current_text = current_text.replace(old, new)
                new_content.append(current_text)
            step = step + 1
            worker.set_progress(step, nb_step, "Writing %s" % self._file.path())

            with open(self._file.path(), 'wb') as fp:
                for data in new_content:
                    fp.write(data)
            worker.set_progress(nb_step, nb_step, "Done")

        self._dependencies.list.set([new_path for p, new_path in replacements])
        self._dependencies.touch()

    def _build_script(self):
        return "worker.job.run_job(worker)"


class PackageJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return PackageJob


class UpdateDependenciesList(UpdateDependencies):

    _file = flow.Parent(2)
    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(UpdateDependenciesList, self).__init__(parent, name)
        self._dependencies = self._parent.list


class Dependencies(flow.Object):

    ICON = 'dependency'

    list = flow.Child(DependencyBrowser)
    update_dependencies = flow.Child(UpdateDependenciesList)
    package_dependencies = flow.Child(PackageAction)
    package_jobs = flow.Child(PackageJobs).ui(hidden=True)


class File(flow.Object, FileMixin):

    ICON = 'file'

    filename = flow.Computed()
    exists = flow.Computed(cached=False).ui(editor='bool')

    explore = flow.Child(ExploreEditAction)
    dependencies = flow.Child(Dependencies)
    
    def compute_child_value(self, child_value):
        if child_value == self.filename:
            self._compute_filename()
        elif child_value == self.exists:
            self._compute_exists()
        else:
            raise Exception('Not my ComputedValue, cannot compute it :/')

    def _compute_filename(self):
        self.filename.set(self.path())
    
    def _compute_exists(self):
        self.exists.set(self.path_exists())

    def list_dependencies(self):
        import re
        dependencies = []

        matcher = re.compile(r"(([a-zA-Z]:([\\/]+))|/\w)"
                             r"(\w[\w&\-. ]*[\\/]+)+"
                             r"\w[\w&. =#\-\[\]]*\w(\.\w+)?")
        begin_matcher = re.compile(r"(([a-zA-Z]:([\\/]+))|/\w)"
                                   r"\w[\w&\-. ]*")

        current_text = ''
        current_content = []
        step = 8
        with open(self.path(), "rb") as fp:
            while 1:
                data = fp.read(step)
                if not data:
                    break
                try:
                    data.decode('utf-8')  # from binary to text
                except UnicodeError:
                    current_content.append('\n')
                    current_text = ''.join(current_content).strip()
                else:
                    current_content.append(data)
                    if len(current_content) > 1024:
                        current_text = ''.join(current_content).strip()
                        match = begin_matcher.search(current_text)
                        if match:
                            start, end = match.regs[0]
                            current_content = current_content[start/step:]
                            if start <= step:
                                current_text = current_text[start:]
                            else:
                                current_text = ''
                        else:
                            current_content = []
                if current_text:
                    end = None
                    limit = len(current_text) - step
                    for match in matcher.finditer(current_text):
                        start, end = match.regs[0]
                        if end < limit:
                            dependencies.append(match.group())
                    if end and end >= limit:
                        current_content = current_content[start/step:]
                    else:
                        current_content = []
                    current_text = ''
            if current_content:
                for match in matcher.finditer(''.join(current_content)):
                    if not os.path.exists(match.group()):
                        print "Cannot find %r" % match.group()
                    dependencies.append(match.group())
        return dependencies

    def summary(self):
        ret = HtmlInfoLine()
        if not self.exists.get():
            ret.add('File does not exists').red().bold()
        return ret.to_html()


class CreateFolderAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _CREATE_BUTTON = 'Create Folder'
    _folder = flow.Parent()
    
    def get_buttons(self):
        if self._folder.exists.get():
            self.message.set('Folder already exists!')
            return ['Close']
        self.message.set('Folder does not exists.')
        return [self._CREATE_BUTTON]
    
    def run(self, button):
        if button != self._CREATE_BUTTON:
            return self.get_result(close=True)
        
        self.message.set('Creating Path %r' % (self._folder.path()))
        self._folder.path_ensure_exists()
        self.message.set('Path created')

        self._folder.exists.touch()        
        return self.get_result(close=True)


class ExploreFolderEditAction(ExploreEditAction):
    
    def _get_edited_path(self, button):
        import os
        path = self._file.dirname.get()
        if not self._file.exists.get():
            path = os.path.dirname(path)
        return path.replace('/', '\\')


class Folder(flow.Object, FolderMixin):
    
    ICON = 'folder'

    dirname = flow.Computed()
    exists = flow.Computed(cached=False).ui(editor='bool')
    create = flow.Child(CreateFolderAction)
    explore = flow.Child(ExploreFolderEditAction)

    def compute_child_value(self, child_value):
        if child_value == self.dirname:
            self._compute_dirname()
        elif child_value == self.exists:
            self._compute_exists()
        else:
            raise Exception('Not my ComputedValue, cannot compute it :/')

    def _compute_dirname(self):
        self.dirname.set(self.path())
    
    def _compute_exists(self):
        self.exists.set(self.path_exists())

    def summary(self):
        ret = HtmlInfoLine()
        if not self.exists.get():
            ret.add('Folder does not exists').red().bold()
        return ret.to_html()
