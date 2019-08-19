import os
import getpass

# lib imports

import kabaret.flow as flow
from .path import FileMixin, FolderMixin
from ..action.edit_action import ExploreEditAction
from ..jobs.local_job import RunJobAction, Jobs, OrganLocalJob
from ..utils.html import HtmlInfoLine

from browsing.browser import BrowserItem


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

    full_path = flow.Param("").ui(editable=False)
    pattern = flow.Param("").ui(editable=False)
    first = flow.Param(-1).ui(hidden=True, editable=False)
    last = flow.Param(-1).ui(hidden=True, editable=False)
    positions = flow.Param([]).ui(editable=False)

    corresponding_object = flow.Connection(flow.Object)

    SEQ_MATCHER = None

    def configure_from_path(self, path):
        import re

        self.pattern.set(path)
        abs_path = os.path.abspath(path)

        directory = os.path.dirname(path)
        if not os.path.isdir(directory):
            return
        if not self.SEQ_MATCHER:
            self.SEQ_MATCHER = re.compile(r'(\_|\.)(#+|%0\dd|0\d+)\.')

        first, last = -1, -1
        if not path.endswith('mov') and not path.endswith('avi'):
            match = self.SEQ_MATCHER.search(path)
            if match:
                basename = os.path.basename(path)
                pattern = self.SEQ_MATCHER.sub(r'.(\d+).', basename)
                frame_finder = re.compile(pattern)

                for file in os.listdir(directory):
                    match = frame_finder.match(file)
                    if match:
                        frame = int(match.group(1))
                        if frame > last or last < 0:
                            last = frame
                        if frame < first or first < 0:
                            first = frame
                            abs_path = os.path.abspath(os.path.join(directory, file))
        self.first.set(first)
        self.last.set(last)
        self.full_path.set(abs_path)
        corresponding_object = self.root().project().object_from_path(os.path.realpath(abs_path))
        if corresponding_object:
            self.corresponding_object.set(corresponding_object)
        self.touch()

    def compute_child_value(self, child_value):
        path = self.full_path.get().replace('\\', '/')
        dirname, basename = os.path.split(path)
        try:
            basename, extension = basename.rsplit('.', 1)
        except ValueError:
            extension = None

        if child_value is self.path:
            self.root_path.set('')
            self.dirname.set(dirname)
            self.basename.set(basename)
            self.extension.set(extension)
            self.path.set(path)
            self.display_name.set(path)
            return
        if child_value in (self.dirname, self.basename, self.padding, self.extension, self.full_path,
                           self.path, self.display_name):
            return
        return super(BrowserItem, self).compute_child_value(child_value)

    def is_seq(self):
        return self.first.get() != self.last.get()

    def is_dir(self):
        return os.path.isdir(self.full_path.get())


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


class DependencyBrowser(flow.Map):

    _file = flow.Parent(2)

    _files = flow.HashParam()
    _display_mode = flow.Param(DisplayModeChoice.default(), DisplayModeChoice)
    _filter = flow.Param('')

    last_update = flow.Param(0).ui(editor='datetime').ui(editable=False, hidden=True)
    update_dependencies = flow.Child(UpdateDependencies)
    set_display_mode = flow.Child(SetDisplayMode).ui(label="Display Mode...")

    @classmethod
    def mapped_type(cls):
        return DependencyItem

    def has_mapped_name(self, name):
        return name in self._files.keys()

    def mapped_names(self, page_num=0, page_size=None):
        display_mode = self._display_mode.get()

        try:
            self._files.get()
        except Exception:
            self._files._mng.del_value()

        result = [(key, entry) for key, entry in self._files.get()]
        if DisplayModeChoice.DIR_ONLY in display_mode:
            result = [(key, entry) for key, entry in result
                      if os.path.isdir(entry) or len(os.path.splitext(entry)) <= 1]
        elif DisplayModeChoice.FILE_ONLY in display_mode:
            result = [(key, entry) for key, entry in result if len(os.path.splitext(entry)) > 1]
        if DisplayModeChoice.EXISTING in display_mode:
            result = [(key, entry) for key, entry in result if os.path.exists(entry)]
        elif DisplayModeChoice.NOT_EXISTING in display_mode:
            result = [(key, entry) for key, entry in result if not os.path.exists(entry)]
        if self._filter.get():
            from fnmatch import fnmatch
            pattern = self._filter.get()
            result = [(key, entry) for key, entry in result if fnmatch(entry, pattern)]
        return [key for key, entry in result]

    def columns(self):
        return ['File', 'Flow Object']

    def _fill_row_cells(self, row, item):
        row['File'] = self._files.get_key(item.name())
        row['Flow Object'] = 'Not found'
        object = item.corresponding_object.get()
        if object:
            row['Flow Object'] = object.name()

    def _fill_row_style(self, style, item, row):
        if not os.path.exists(item.full_path.get()):
            style['icon'] = 'dead_file'
        elif item.is_seq():
            style['icon'] = 'sequence'
        elif item.is_dir():
            style['icon'] = 'folder'
        else:
            style['icon'] = 'file'

    def set(self, dependencies):
        import time

        self.clear()
        if isinstance(dependencies, dict):
            dependencies = dependencies.items()
        for i, (path, positions) in enumerate(dependencies):
            entry_name = 'C%04i' % (i,)
            self._files.set_key(entry_name, path)
            entry = self.add(entry_name)
            entry.configure_from_path(path)
            entry.positions.set(positions)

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

    def clear(self):
        super(DependencyBrowser, self).clear()
        self._files.set({})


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

    def finish(self):
        super(PackageJob, self).finish()
        self._dependencies.list.touch()
        self._dependencies.touch()

    def run_job(self, worker):
        import os
        from . import targeted_search_n_replace

        worker.set_log_filename(self.get_log_filename())
        nb_step = 10
        step = 0

        worker.set_progress(step, nb_step, 'Updating Dependencies')
        self._dependencies.list.update()

        dependencies = self._dependencies.get_dependencies_positions()

        if not dependencies:
            worker.message("Nothing to do.")
            return

        nb_step = len(dependencies) * 2 + 1
        dependencies_folder = self.destination_folder.get() or self._file.path() + '.dependencies'
        try:
            os.makedirs(dependencies_folder)
        except OSError:
            pass

        path_dirname = os.path.realpath(self.root().project().path_dirname())
        replacements = dict()
        new_dependencies = []

        def filter(dependency):
            if path_dirname not in os.path.realpath(dependency.full_path.get()):
                return True
            else:
                new_dependencies.append(dependency)
                return False

        for old_path, new_path in self._file.package(dependencies_folder, filter, self.force.get()):
            positions = dependencies[old_path]
            for position in positions:
                replacements_set = replacements.get(position, set())
                replacements_set.add((old_path, new_path))
                replacements[position] = replacements_set
            new_dependencies.append((new_path, positions))
            worker.set_progress(step, nb_step, '%r imported' % old_path)
            step = step + 1
        nb_step = len(dependencies) + len(replacements) + 1

        worker.set_progress(step, nb_step, "Processing %s" % self._file.path())
        for file_pos, current_replacement in self._file.replace_paths_in_file(replacements):
            replacements = '\n'.join("\t - %s -> %s" % replacement for replacement in current_replacement[1])
            worker.set_progress(step, nb_step,
                                "File position: %d -> Replacements:\n%s" % (file_pos, replacements))

            step = step + 1

        self._dependencies.set(new_dependencies)
        self._dependencies.list.touch()
        self._file.touch()
        worker.set_progress(nb_step, nb_step, "Done.")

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

    def get_dependencies_positions(self):
        result = dict()
        for item in self.list.mapped_items():
            result[item.pattern.get()] = item.positions.get()
        return result

    def set(self, dependencies):
        self.list.set(dependencies)

    def get(self):
        return self.list.mapped_items()

    def update(self, force=False):
        self.list.update()


class UserValue(flow.values.HashValue):

    def get(self):
        key = getpass.getuser()
        if not self.has_key(key):
            self.set_key(key, {})

    def set(self, value):
        pass


class PullAction(RunJobAction):

    ICON = 'pull'

    _file = flow.Parent()

    CANCEL = 'Cancel'

    def allow_context(self, context):
        return not self._file.has_local_file()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self._get_jobs('').locked.get():
            self.message.set("A job is already running !")
            return [self.CANCEL]
        buttons = super(PullAction, self).get_buttons()
        self.message.set("Pull to \n%s" % self._file.local_file.get())
        return buttons

    def _get_jobs(self, button):
        return self._file.pull_jobs

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button != self.CANCEL:
            return super(PullAction, self).run(button)


class PushAction(RunJobAction):

    ICON = 'push'

    _file = flow.Parent()
    CANCEL = 'Cancel'

    def allow_context(self, context):
        return self._file.has_local_file()

    def get_buttons(self):
        if self._get_jobs('').locked.get():
            self.message.set("A job is already running !")
            return [self.CANCEL]
        buttons = super(PushAction, self).get_buttons()
        self.message.set("Push the current work to server")
        return buttons

    def _get_jobs(self, button):
        return self._file.push_jobs

    def _configure_job(self, job, button):
        pass

    def run(self, button):
        if button != self.CANCEL:
            return super(PushAction, self).run(button)


class PullJob(OrganLocalJob):
    _file = flow.Parent(2)
    _jobs = flow.Parent()

    def get_log_filename(self):
        log_path = os.path.normpath(
            self._file.path() + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def finish(self):
        super(PullJob, self).finish()
        self._file.filename.touch()
        self._file.touch()
        self._jobs.locked.set(False)

    def on_error(self, message):
        super(PullJob, self).on_error(message)
        self._jobs.locked.set(False)

    def start(self):
        super(PullJob, self).start()
        self._jobs.locked.set(True)

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        nb_step = 1
        step = 0

        worker.set_progress(step, nb_step, 'Pulling')
        self._file.pull_to_local()
        worker.set_progress(nb_step, nb_step, "Done.")

    def _build_script(self):
        return "worker.job.run_job(worker)"


class PullJobs(Jobs):

    locked = flow.Param(False).ui(editable=False, hidden=True)

    def create_job(self):
        if self.locked.get():
            return None
        return super(PullJobs, self).create_job()

    @classmethod
    def mapped_type(cls):
        return PullJob


class PushJob(OrganLocalJob):
    _file = flow.Parent(2)
    _jobs = flow.Parent()

    def get_log_filename(self):
        log_path = os.path.normpath(
            self._file.path() + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def finish(self):
        super(PushJob, self).finish()
        self._file.filename.touch()
        self._file.touch()
        self._jobs.locked.set(False)

    def on_error(self, message):
        super(PushJob, self).on_error(message)
        self._jobs.locked.set(False)

    def start(self):
        super(PushJob, self).start()
        self._jobs.locked.set(True)

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        nb_step = 1
        step = 0

        worker.set_progress(step, nb_step, 'Pushing')
        self._file.push_to_remote()
        worker.set_progress(nb_step, nb_step, "Done.")

    def _build_script(self):
        return "worker.job.run_job(worker)"


class PushJobs(Jobs):

    locked = flow.Param(False).ui(editable=False, hidden=True)

    def create_job(self):
        if self.locked.get():
            return None
        return super(PushJobs, self).create_job()

    @classmethod
    def mapped_type(cls):
        return PushJob


class File(flow.Object, FileMixin):

    ICON = 'file'

    filename = flow.Computed()
    exists = flow.Computed(cached=False).ui(editor='bool')

    local_file = flow.Computed().ui(hidden=True)
    local_dependencies = flow.HashParam().ui(hidden=True)

    explore = flow.Child(ExploreEditAction)
    dependencies = flow.Child(Dependencies)

    pull_action = flow.Child(PullAction).ui(label="Pull to Local")
    push_action = flow.Child(PushAction).ui(label="Push to Server")

    pull_jobs = flow.Child(PullJobs).ui(hidden=True)
    push_jobs = flow.Child(PushJobs).ui(hidden=True)

    def __init__(self, parent, name):
        super(File, self).__init__(parent, name)
    
    def compute_child_value(self, child_value):
        if child_value is self.filename:
            self._compute_filename()
        elif child_value is self.exists:
            self._compute_exists()
        elif child_value is self.local_file:
            self.compute_local_path()
        else:
            raise Exception('Not my ComputedValue, cannot compute it :/')

    def _compute_filename(self):
        self.filename.set(self.working_path())
    
    def _compute_exists(self):
        self.exists.set(self.path_exists())

    def list_dependencies(self):
        import re
        import logging

        dependencies = dict()

        matcher = re.compile(r"(([a-zA-Z]:([\\/]+))|/\w)"
                             r"(\w[\w&=\-. \[\]]*[\\/]+)+"
                             r"\w[\w& =#\-]+[\w&.#\-\[\]%]*\w(\.\w+)?")
        begin_matcher = re.compile(r"(([a-zA-Z]:([\\/]+))|/\w)"
                                   r"\w[\w&\-. ]*")
        logger = logging.getLogger('kabaret.smks_studio.file')

        current_text = ''
        current_content = []
        current_start = 0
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
                            current_start = fp.tell()
                if current_text:
                    end = None
                    limit = len(current_text) - step
                    for match in matcher.finditer(current_text):
                        start, end = match.regs[0]
                        if end < limit:
                            dependencies[match.group()] = dependencies.get(match.group(), []) + [current_start]
                    if end and end >= limit:
                        current_content = current_content[start/step:]
                    else:
                        current_content = []
                        current_start = fp.tell()
                    current_text = ''
            if current_content:
                for match in matcher.finditer(''.join(current_content)):
                    if not os.path.exists(match.group()):
                        logger.debug("Cannot find %r" % match.group())
                    dependencies[match.group()] = dependencies.get(match.group(), []) + [current_start]
        return dependencies

    def summary(self):
        ret = HtmlInfoLine()
        if not self.exists.get():
            ret.add('File does not exists').red().bold()
        return ret.to_html()

    def compute_local_path(self):
        remote_path = self.path()
        project = self.root().project()
        self.local_file.set(remote_path.replace(project.path(), project.local_path()))

    def has_local_file(self):
        return os.path.exists(self.local_file.get())

    def working_path(self):
        if self.has_local_file():
            return self.local_file.get()
        return super(File, self).path()

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def pull_to_local(self):
        import shutil

        directory = os.path.dirname(self.local_file.get())
        try:
            os.makedirs(directory)
        except OSError:
            pass
        self.dependencies.update()

        shutil.copyfile(self.path(), self.local_file.get())
        self.filename.touch()
        self.touch()
        dependencies = self.dependencies.get()
        if dependencies:
            changements = dict({0: set()})
            dependencies_path = self.local_dependencies_path()
            try:
                os.makedirs(dependencies_path)
            except OSError:
                pass

            for old_path, new_path in self.package(dependencies_path):
                changements[0].add((old_path, new_path))

            for file_pos, current_replacement in self.replace_paths_in_file(changements):
                pass

            for old_path, new_path in changements[0]:
                self.local_dependencies.set_key(new_path, old_path)

    def replace_paths_in_file(self, replacements):
        from . import targeted_search_n_replace

        result = []
        for file_pos, current_replacement in targeted_search_n_replace(self.filename.get(), replacements, result):
            yield file_pos, current_replacement

        if result:
            with open(self.filename.get(), 'wb') as fp:
                for data in result:
                    fp.write(data)

    def package(self, destination_path, filter=lambda dependency: True, force=False):
        import re
        import shutil
        import logging

        from . import copy_folder, copy_file

        separator_regex = re.compile(r"[\\/]+")

        logger = logging.getLogger('kabaret.smks_studio.file')
        dependencies = self.dependencies.get()
        copied = dict()
        for dependency in dependencies:
            pattern = dependency.pattern.get()
            path = dependency.full_path.get() or pattern

            if dependency.is_seq():
                path = os.path.dirname(path)

            if filter(dependency) and os.path.exists(path):
                separator = separator_regex.search(pattern).group()
                try:
                    if path in copied:
                        new_path = copied[path]
                    elif os.path.isfile(path):
                        new_path = copy_file(path, destination_path,
                                             destination_name=os.path.basename(path).replace("=", "__"),
                                             force=force, logger=logger.info)
                    else:
                        new_path = copy_folder(path, destination_path,
                                               destination_name=os.path.basename(path).replace("=", "__"),
                                               force=force, logger=logger.info)
                except (IOError, shutil.Error):
                    new_path = path
                else:
                    copied[path] = new_path
                    if dependency.is_seq():
                        new_path = os.path.join(new_path, os.path.basename(pattern))
                    else:
                        new_path = os.path.join(os.path.dirname(new_path), os.path.basename(pattern))
                    new_path = separator.join(new_path.replace('\\', '/').split('/'))
            else:
                new_path = path
            yield (pattern, new_path)

    def push_to_remote(self):
        import shutil

        local_file = self.local_file.get()
        if not os.path.exists(self.local_file.get()):
            raise RuntimeError("Cannot push to remote, the local file does not exists")

        changements = dict({0: set()})
        for new_path, old_path in self.local_dependencies.get():
            changements[0].add((new_path, old_path))

        for file_pos, current_changement in self.replace_paths_in_file(changements):
            pass

        shutil.copyfile(local_file, self.path())

        file_path, file_ext = os.path.splitext(local_file)
        trash_dst = os.path.join(self.root().project().local_trash_path(), file_path + '%04d' + file_ext)

        i = 1
        while os.path.exists(trash_dst % i):
            i = i + 1

        shutil.move(local_file, trash_dst % i)

        self.local_dependencies.set({})
        self.touch()
        self.filename.touch()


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
