# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import getpass
import logging
import functools
import shutil
import time

from threading import Thread

from smks_studio.utils.file import (
    copy_folder, copy_file, UPDATE_IF_EXISTS, REPLACE_IF_EXISTS,
    targeted_search_n_replace, file_modification_date,
    _void_progress_visitor
)

try:
    from queue import Queue, Empty
except ImportError:
    from Queue import Queue, Empty

# lib imports
import kabaret.flow as flow

from smks_kabaret.values import UserValue
from smks_kabaret.flow import SmksAction, SmksConnection

from .path import FileMixin, FolderMixin
from .versioning import (
    Versionable
)

from ..action.edit_action import ExploreEditAction, EditAction
from ..jobs.local_job import RunJobAction, SingleRunningJobs, PythonLocalJob
from ..browsing.browser import BrowserItem


class UpdateFilesThread(Thread):

    def __init__(self, progress_visitor=None):
        super(UpdateFilesThread, self).__init__()
        self.dependencies_to_update = Queue()
        self._running = True
        self._force_stop = False
        self.progress_visitor = progress_visitor if progress_visitor is not None \
            else (lambda message, progression: None)

    def stop(self, force=False):
        self._running = False
        self._force_stop = force

    def run(self):
        i = 0
        while self._running or not self.dependencies_to_update.empty():
            try:
                dependency = self.dependencies_to_update.get(True, 1)
            except Empty:
                dependency = None
            while dependency:
                length = float(1 + i + self.dependencies_to_update.qsize())

                if self._force_stop:
                    self.progress_visitor(95 * i / length, "Aborted.")
                    return
                self.progress_visitor(95 * i / length, "Update %s..." % dependency.full_path.get())
                dependency.update_file()
                dependency.dirty.set(False)
                self.dependencies_to_update.task_done()
                i += 1
                try:
                    dependency = self.dependencies_to_update.get(False)
                except Empty:
                    dependency = None
        self.progress_visitor(100, "Updated.")


class UpdateDependencies(SmksAction):
    _dependencies = flow.Parent()
    _file = flow.Parent(3)

    CANCEL, FORCE, OK = 'Cancel', 'Update Anyway', 'Update'

    def allow_context(self, context):
        return not self._dependencies.lock.get()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        last_modification = self._file.modification_date()
        if self._dependencies.lock.get():
            self.set_warning_message("Dependencies are locked !",
                                     "want you update it anyway ?")
            return [self.CANCEL, self.FORCE]
        if last_modification < self._dependencies.last_update.get():
            self.set_warning_message("Dependencies is already up-to-date!",
                                     "want you update it anyway ?")
            return [self.CANCEL, self.FORCE]
        self.message.set(
            "This action will check all dependencies findable in %s and update the dependencies list"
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
    dirty = flow.Param(False).ui(editor='bool', editable=False)

    corresponding_object = SmksConnection(flow.Object)

    SEQ_MATCHER = None

    def configure_from_path(self, path):
        from smks_studio.utils.file import compute_smart_path
        import re

        self.pattern.set(path)

        environ = os.environ.copy()
        try:
            environ['PROJECT_ASSETS_PATH'] = self.root().project().get_assets_path()
            environ['PROJECT_SHOTS_PATH'] = self.root().project().get_shots_path()
        except (AttributeError, NotImplementedError):
            pass
        environ['PROJECT_PATH'] = self.root().project().path()

        path = compute_smart_path(path, environ)
        abs_path = os.path.abspath(path)
        directory = os.path.dirname(path)
        if not os.path.isdir(directory):
            return
        if not self.SEQ_MATCHER:
            self.SEQ_MATCHER = re.compile(r'(\_|\.)(#+|%0\dd|\d+)\.')

        first, last = -1, -1
        basename = os.path.basename(path)

        if os.path.splitext(basename)[-1] in ('.jpeg', '.png', '.exr', '.jpg', '.bmp',):
            match = self.SEQ_MATCHER.search(path)
            if match:
                pattern = self.SEQ_MATCHER.sub(r'.(\\d+).', basename)
                if r'\d' in pattern:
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
        self.corresponding_object.set(corresponding_object)
        self.touch()

    def configure_from_dependency(self, path, dependency):
        self.pattern.set(path)
        self.first.set(dependency.first.get())
        self.last.set(dependency.last.get())
        self.full_path.set(os.path.join(os.path.dirname(os.path.abspath(path)),
                                        os.path.basename(dependency.full_path.get())))
        self.corresponding_object.set(dependency.corresponding_object.get())
        self.touch()

    def compute_child_value(self, child_value):
        path = self.full_path.get().replace('\\', '/')
        dirname, basename = os.path.split(path)
        try:
            basename, extension = basename.rsplit('.', 1)
        except ValueError:
            extension = None

        if child_value is self._path:
            self.root_path.set('')
            self.dirname.set(dirname)
            self.basename.set(basename)
            self.extension.set(extension)
            self._path.set(path)
            self.display_name.set(path)
            return
        if child_value in (
        self.dirname, self.basename, self.padding, self.extension, self.full_path,
        self._path, self.display_name):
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
    CHOICES = [DisplayModeChoice.ALL_EXISTENCES, DisplayModeChoice.EXISTING,
               DisplayModeChoice.NOT_EXISTING]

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
    reversioned = flow.Child(SetReversionPatternAction)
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


class StaticDependencyBrowser(flow.Map):
    _file = flow.Parent()

    _files = flow.HashParam()
    _display_mode = flow.Param(DisplayModeChoice.default(), DisplayModeChoice)
    _filter = flow.Param('')
    _last_id = flow.Param(0)

    @classmethod
    def mapped_type(cls):
        return DependencyItem

    def has_mapped_name(self, name):
        return name in self._files.keys()

    def _filter_items(self, items):
        display_mode = self._display_mode.get()

        if DisplayModeChoice.DIR_ONLY in display_mode:
            items = [(key, entry) for key, entry in items
                     if os.path.isdir(entry) or len(os.path.splitext(entry)) <= 1]
        elif DisplayModeChoice.FILE_ONLY in display_mode:
            items = [(key, entry) for key, entry in items if len(os.path.splitext(entry)) > 1]
        if DisplayModeChoice.EXISTING in display_mode:
            items = [(key, entry) for key, entry in items if os.path.exists(entry)]
        elif DisplayModeChoice.NOT_EXISTING in display_mode:
            items = [(key, entry) for key, entry in items if not os.path.exists(entry)]
        if self._filter.get():
            from fnmatch import fnmatch
            pattern = self._filter.get()
            items = [(key, entry) for key, entry in items if fnmatch(entry, pattern)]
        return items

    def mapped_names(self, page_num=0, page_size=None):
        result = [(key, entry) for key, entry in self._files.get()]
        result = self._filter_items(result)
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
        self.clear()
        if isinstance(dependencies, dict):
            dependencies = dependencies.items()
        i = 0
        for i, (path, positions) in enumerate(dependencies):
            entry_name = 'C%04i' % i
            self._files.set_key(entry_name, path)
            entry = self.add(entry_name)
            entry.configure_from_path(path)
            entry.positions.set(positions)
        self._last_id.set(i)

    def get_item(self, path):
        path = os.path.realpath(path)
        for key, entry in self._files.get():
            try:
                entry_path = os.path.realpath(entry)
            except OSError:
                continue
            if path == entry_path:
                return self.get_mapped(key)
        return None

    def add_item_from(self, path, flow_object):
        entry = None

        for item in self.mapped_items():
            try:
                if item.corresponding_object.get() is flow_object:
                    entry = item
                    break
            except flow.RefSourceError:
                self.remove(item.name())

        if not entry:
            i = max(self._last_id.get(), len(self.mapped_names())) + 1
            entry_name = 'C%04i' % i
            attempt = 0
            while attempt < 50:
                try:
                    self._files.set_key(entry_name, path)
                    entry = self.add(entry_name)
                except ValueError as e:
                    print(e)
                    self._files.del_key(entry_name)
                    i += 1
                    attempt += 1
                    entry_name = 'C%04i' % i
                else:
                    break
            self._last_id.set(i)
            if not entry:
                return None
        else:
            self._files.set_key(entry.name(), path)
        entry.configure_from_path(path)
        entry.corresponding_object.set(flow_object)
        return entry

    def summary(self):
        summary = str(self._display_mode)
        if self._filter.get():
            summary = summary + ' | filter: ' + self._filter.get()
        return summary

    def clear(self):
        super(StaticDependencyBrowser, self).clear()
        self._files.set({})


class DependencyBrowser(StaticDependencyBrowser):
    _dependencies_group = flow.Parent()
    _file = flow.Parent(2)

    lock = flow.Computed().ui(editor='bool')
    last_update = flow.Param(0).ui(editor='datetime').ui(editable=False, hidden=True)
    update_dependencies = flow.Child(UpdateDependencies)
    set_display_mode = flow.Child(SetDisplayMode).ui(label="Display Mode...")

    def compute_child_value(self, child_value):
        if child_value is self.lock:
            self.lock.set(self._dependencies_group.lock.get())
        else:
            return super(DependencyBrowser, self).compute_child_value(child_value)

    def set(self, dependencies):
        import time

        super(DependencyBrowser, self).set(dependencies)
        self.last_update.set(time.time())

    def update(self, force=False):
        if not force:
            last_modification = self._file.modification_date()
            if last_modification < self.last_update.get():
                return
        self.set(self._file.list_dependencies())


class LocalDependecyItem(DependencyItem):
    original_pattern = flow.Param("").ui(editable=False)

    def update_file(self):
        import shutil
        import logging

        logger = logging.getLogger('kabaret.smks_studio.file')
        destination_path = os.path.dirname(self.full_path.get())
        source_path = self.original_pattern.get()
        if self.is_seq():
            destination_path = os.path.dirname(destination_path)
            source_path = os.path.dirname(source_path)

        if_exists_behavior = UPDATE_IF_EXISTS

        try:
            if os.path.isfile(source_path):
                copy_file(source_path, destination_path,
                          destination_name=os.path.basename(source_path).replace("=", "__"),
                          if_exists_behavior=if_exists_behavior, logger=logger.debug)
            else:
                copy_folder(source_path, destination_path,
                            destination_name=os.path.basename(source_path).replace("=", "__"),
                            if_exists_behavior=if_exists_behavior, logger=logger.debug)
        except (IOError, shutil.Error):
            pass


class LocalDependencyBrowser(StaticDependencyBrowser):
    _users_entries = flow.HashParam()
    last_update = flow.Param(0).ui(editor='datetime').ui(editable=False, hidden=True)
    _last_entry = flow.Param(0, flow.values.IntValue)

    @classmethod
    def mapped_type(cls):
        return LocalDependecyItem

    def set(self, dependencies):
        logging.getLogger('kabaret.organ').debug(
            "WARNING! LocalDependencyBrowser.set() should not be used")
        return

    def mapped_names(self, page_num=0, page_size=None):
        try:
            entries = self._users_entries.get_key(self._file.session_uid())
        except:
            entries = []
        return entries

    def rows(self):
        try:
            entries = self._users_entries.get_key(self._file.session_uid())
        except:
            entries = []
        result = [(key, self._files.get_key(key)) for key in entries]
        result = self._filter_items(result)
        return (self.row(self.get_mapped(name)) for name, item in result)

    def new_entry(self):
        id = self._last_entry.get()
        while self.has_mapped_name('C%04i' % id):
            id = id + 1
        self._last_entry.set(id)
        return 'C%04i' % id

    def add_item(self, path, original_dependency):
        entry = self.get_item(path)
        if not entry:
            try:
                entries = self._users_entries.get_key(self._file.session_uid())
            except:
                entries = []
            entry_name = self.new_entry()
            self._files.set_key(entry_name, path)
            entries.append(entry_name)
            entry = self.add(entry_name)
            self._users_entries.set_key(self._file.session_uid(), entries)
            entry.configure_from_dependency(path, original_dependency)

        entry.original_pattern.set(original_dependency.pattern.get())

    def get_item(self, path):
        try:
            entries = self._users_entries.get_key(self._file.session_uid())
        except:
            entries = []
        path = os.path.realpath(path)
        for key in entries:
            entry = self._files.get_key(key)
            if path == os.path.realpath(entry):
                return self.get_mapped(key)
        return None

    def add_custom_item(self, path, full_path, first, last, original_path, corresponding_object):
        if not self.get_item(path):
            try:
                entries = self._users_entries.get_key(self._file.session_uid())
            except:
                entries = []

            entry_name = self.new_entry()
            self._files.set_key(entry_name, path)
            entry = self.add(entry_name)
            entry.pattern.set(path)
            entry.first.set(first)
            entry.last.set(last)
            entry.full_path.set(full_path)
            try:
                corresponding_object.oid()
            except AttributeError:
                corresponding_object = self.root().get_object(corresponding_object)
            entry.corresponding_object.set(corresponding_object)
            entry.original_pattern.set(original_path)
            entries.append(entry_name)
            self._users_entries.set_key(self._file.session_uid(), entries)

    def clear(self):
        names = self.mapped_names()
        for name in names:
            self._files.del_key(name)
            self.remove(name)
        self._users_entries.set_key(self._file.session_uid(), [])

    def update(self, force=False):
        import time
        if not force:
            last_modification = self._file.modification_date()
            if last_modification < self.last_update.get():
                return
        actual_dependencies = self._file.list_dependencies()
        for key, value in actual_dependencies.items():
            if not self._file.local_pulled_dependencies.get_item(key):
                inputs = self._file.find_matching_inputs(os.path.dirname(key))
                if inputs:
                    for input in inputs:
                        self.add_custom_item(input[0].replace('\\', '/'), *input)
        self.last_update.set(time.time())

    def clear_and_trash(self):
        import shutil

        trash_dst = os.path.join(self.root().project().local_trash_path(),
                                 os.path.basename(self._file.path()))
        for item in self.mapped_items():
            try:
                if item.is_seq():
                    to_delete = os.path.dirname(item.full_path.get())
                else:
                    to_delete = item.full_path.get()
                dst = os.path.join(trash_dst, os.path.basename(to_delete))
                if os.path.isdir(to_delete):
                    try:
                        os.makedirs(dst)
                    except OSError:
                        pass
                shutil.move(to_delete, dst)
            except (OSError, IOError) as e:
                logging.debug(str(e))
        shutil.make_archive(trash_dst, "gztar", trash_dst)
        shutil.rmtree(trash_dst)
        names = self.mapped_names()
        for name in names:
            self._files.del_key(name)
            self.remove(name)
        self._users_entries.set_key(self._file.session_uid(), [])


class PackageAction(RunJobAction):
    _file = flow.Parent(2)
    _dependencies = flow.Parent()

    destination_folder = flow.Param("")
    force = flow.Param(False).ui(editor="bool")

    CANCEL, OK = 'Cancel', 'Let\'s Do This Bro !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            "This action will fetch all dependencies of %s and bring it into %s folder.<br/>\n"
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


class PackageJob(PythonLocalJob):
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

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, 100, 'Updating Dependencies')
        if not self._file.is_local():
            self._dependencies.list.update()
        else:
            worker.message("Skip dependencies scanning while local mode is active.")

        dependencies = self._dependencies.get_dependencies_positions()

        if not dependencies:
            worker.message("Nothing to do.")
            return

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

        package_replacements = self._file.package(dependencies_folder, filter, self.force.get(),
                                                  lambda progress, message:
                                                  self.watch_progress(worker, 10 + progress * 55,
                                                                      message))

        for old_path, new_path in package_replacements:
            positions = dependencies[old_path]
            for position in positions:
                if position not in replacements:
                    replacements[position] = set()
                replacements[position].add((old_path, new_path))
            new_dependencies.append((new_path, positions))

        self._file.replace_paths_in_file(replacements,
                                         lambda progress, message:
                                         self.watch_progress(worker, 75 + progress * 20, message))

        self._dependencies.set(new_dependencies)
        self._dependencies.list.touch()
        self._file.touch()
        worker.set_progress(100, 100, "Done.")


class PackageJobs(SingleRunningJobs):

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

    _file = flow.Parent()

    lock = flow.BoolParam().ui(editable=False)
    list = flow.Child(DependencyBrowser)
    update_dependencies = flow.Child(UpdateDependenciesList)
    package_dependencies = flow.Child(PackageAction)
    package_jobs = flow.Child(PackageJobs).ui(hidden=True)

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(
            UserType.SUP)

    def get_dependencies_positions(self):
        result = dict()
        for item in self.list.mapped_items():
            result[item.pattern.get()] = item.positions.get()
        return result

    def clear(self):
        self.lock.set(False)
        self.list.clear()

    def set(self, dependencies, force=False):
        if not self.lock.get() or force:
            self.list.set(dependencies)

    def get(self):
        return self.list.mapped_items()

    def update(self, force=False):
        if not self.lock.get() or force:
            self.list.update(force)

    def get_item(self, path):
        return self.list.get_item(path)


class PullAction(RunJobAction):
    ICON = 'pull'

    _file = flow.Parent()

    pull_work = flow.Param(False).ui(editor='bool')
    clear_local_dependencies = flow.SessionParam(False).ui(editor='bool')

    CANCEL, OK, FORCE = 'Cancel', 'Ok', 'Run Anyway'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self._get_jobs('').running_job.get():
            self.message.set("<font color='#AA5555'><b>A job is already running !</b></font>")
            return [self.CANCEL, self.FORCE]
        buttons = super(PullAction, self).get_buttons()
        message = [
            "This action pull all dependencies to your local workspace and update work file to refer to"
            " the new paths."]
        if self._file._user_who_pulled.get():
            message.append(
                "<font color='orange'>The following sessions have already pulled this asset:</font>%s<br/>\n" %
                "\n<br/>".join([" - %s" % user for user in self._file._user_who_pulled.get()]))
        message.append(
            "Tick 'Pull Work' to pull <font color='#BBB'>%s</white> into \n<font color='#BBB'>%s</white>"
            % (self._file.path(), self._file.local_file.get()))
        self.message.set("<br/>\n".join(message))
        return buttons

    def _get_jobs(self, button):
        return self._file.pull_jobs

    def _configure_job(self, job, button):
        job.only_dependencies.set(not self.pull_work.get())

    def run(self, button):
        import time

        if button == self.CANCEL:
            return
        if button == self.FORCE:
            self._get_jobs('').unlock(5)
        if self.clear_local_dependencies.get():
            self._file.local_pulled_dependencies.clear()
        result = super(PullAction, self).run(button)
        time.sleep(5)
        if result:
            return result.update(self.get_result(goto=self._file.oid()))
        return self.get_result(goto=self._file.oid())
    #
    # def allow_context(self, context):
    #     return self._file.path_extension() == ".aep"  # for now allow push/pull only for afterFX


class UpdateLocalDependencies(RunJobAction):
    ICON = 'pull'

    _file = flow.Parent()

    force = flow.Param(False).ui(editor='bool')
    CANCEL, OK, FORCE = 'Cancel', 'Ok', 'Run Anyway'

    def allow_context(self, context):
        if not super(UpdateLocalDependencies, self).allow_context(context):
            return False
        return self._file.is_local()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self._get_jobs('').running_job.get():
            self.message.set("<font color='#AA5555'><b>A job is already running !</b></font>")
            return [self.CANCEL, self.FORCE]
        buttons = super(UpdateLocalDependencies, self).get_buttons()
        self.message.set("Update %s" % self._file.local_dependencies_path())
        return buttons

    def _get_jobs(self, button):
        return self._file.pull_jobs

    def _configure_job(self, job, button):
        job.only_dependencies.set(True)
        job.force.set(self.force.get())

    def run(self, button):
        if button != self.CANCEL:
            if button == self.FORCE:
                self._get_jobs('').unlock(5)
            return super(UpdateLocalDependencies, self).run(button)


class TrashLocalAction(flow.Action):
    ICON = ('icons.gui', 'opened_garbage')

    _file = flow.Parent()
    clear_local_dependencies = flow.SessionParam(False).ui(editor='bool')

    CANCEL, OK = 'Cancel', 'Trash'

    def allow_context(self, context):
        return os.path.exists(self._file.local_path())

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            "You're about to remove the pulled asset. <b>Are you sure to continue ?</b>")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.clear_local_dependencies.get():
            self._file.local_pulled_dependencies.clear()
            self._file.local_pulled_dependencies.touch()
        self._file.trash_local()


class PushAction(RunJobAction):
    ICON = 'push'

    _file = flow.Parent()

    remove_local = flow.Param(False).ui(editor='bool')

    CANCEL, OK, FORCE = 'Cancel', 'Ok', 'Run Anyway'

    def allow_context(self, context):
        return self._file.is_local()

    def get_buttons(self):
        if self._get_jobs('').running_job.get():
            self.message.set("<font color='#AA5555'><b>A job is already running !</b></font>")
            return [self.CANCEL, self.FORCE]
        buttons = super(PushAction, self).get_buttons()
        self.message.set("Push the current work to server")
        return buttons

    def _get_jobs(self, button):
        return self._file.push_jobs

    def _configure_job(self, job, button):
        job.remove_local.set(self.remove_local.get())

    def run(self, button):
        import time
        if button == self.CANCEL:
            return
        if button == self.FORCE:
            self._get_jobs('').unlock(5)
        result = super(PushAction, self).run(button)
        time.sleep(5)
        if result:
            return result.update(self.get_result(goto=self._file.oid()))
        return self.get_result(goto=self._file.oid())


class PullJob(PythonLocalJob):
    _file = flow.Parent(2)
    _jobs = flow.Parent()

    only_dependencies = flow.Param(False).ui(editor="bool", editable=False)
    force = flow.Param(False).ui(editor="bool", editable=False)

    def start(self):
        super(PullJob, self).start()

    def final(self):
        super(PullJob, self).final()
        self._file.filename.touch()
        self._file.touch()

    def watch_progress(self, worker, progression, message):
        worker.set_progress(progression * 100, 100, message)

    def run_job(self, worker):
        """
        NOTE: I have removed dependencies pull for now, it is not robust enough
        :param worker:
        :return:
        """
        worker.set_log_filename(self.get_log_filename())

        worker.set_progress(0, 100, 'Pulling')
        self._file.local_pulled_dependencies.clear()

        self._file.pull_to_local(
            progress_visitor=functools.partial(self.watch_progress, worker)
        )


class PullJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return PullJob


class PushJob(PythonLocalJob):
    _file = flow.Parent(2)
    _jobs = flow.Parent()

    remove_local = flow.Param(False).ui(editor='bool', editable=False)

    def get_log_filename(self):
        log_path = os.path.normpath(
            self._file.path() + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def start(self):
        super(PushJob, self).start()

    def final(self):
        super(PushJob, self).final()
        self._file.filename.touch()
        self._file.touch()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._file.push_to_remote(self.remove_local.get(),
                                  functools.partial(self.watch_progress, worker))


class PushJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return PushJob


class OverridePathAction(SmksAction):
    _file = flow.Parent()

    new_path = flow.Param('').ui(editor='path')

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType

        if not super(OverridePathAction, self).allow_context(context):
            return False
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Override path of %r.<br/>"
                         "<font color='orange'><b>I hope you know what you're doing !</b></font>"
                         % self._file.oid())
        return super(OverridePathAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        new_path = self.new_path.get()
        if new_path and not os.path.isfile(new_path):
            self.message.set(
                "<font color='#F05656'>You're file %r does not exists<font>" % new_path)
            return self.get_result(close=False)
        self._file._overridden_path.set(new_path)
        return self.get_result(goto=self._file.oid())


class InjectFileAction(SmksAction):
    """
    Choose an external file and replace the current content by this new one
    """
    ICON = 'inject'

    _file = flow.Parent()

    source_file = flow.Param('').ui(editor='path', mode='r')
    validate = flow.SessionParam(False).ui(editor='bool')

    OK = 'Inject !'

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType

        if not super(InjectFileAction, self).allow_context(context):
            return False
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(
            UserType.LEAD_ARTIST)

    def needs_dialog(self):
        return True

    def run(self, button):

        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not os.path.isfile(src):
            self.message.set("<font color='#AA5555'>%r is not a valid path</font>" % src)
            return self.get_result(close=False)

        self._file.inject(src, self.validate.get())


class LocalModeValue(flow.values.ChoiceValue):
    """
    Flag to indicate if File should be used locally or from server
    """

    REMOTE = -1
    AUTO = 0
    LOCAL = 1

    CHOICES = dict({
        'Only Remote': REMOTE,
        'Automatic': AUTO,
        'Only Local': LOCAL
    })

    DEFAULT_VALUE = REMOTE

    def choices(self):
        return self.CHOICES.keys()

    def get_mode(self):
        return self.CHOICES[self.get()]


class CopyWritePath(flow.Action):
    _file = flow.Parent()

    def allow_context(self, context):
        try:
            from qtpy import QtWidgets
        except ImportError:
            return False
        if 'details' in context:
            return False
        return True

    def run(self, button):
        try:
            from qtpy import QtWidgets
        except ImportError:
            raise RuntimeError("Copy/Paste is not available without GUI")
        QtWidgets.QApplication.clipboard().setText(self._file.working_path())


class ExploreServerAction(ExploreEditAction):

    def _get_edited_path(self, button):
        file = self._get_edited_object()
        return file.path()


class File(Versionable, FileMixin):
    ICON = 'file'

    IS_TEXT_FILE = False

    _parent = flow.Parent()

    filename = flow.Computed()
    _basename = flow.Param("")
    _overridden_path = flow.Param("")

    local_file = flow.Computed(cached=True).ui(hidden=True)
    local_pulled_dependencies = flow.Child(LocalDependencyBrowser).ui(hidden=True)
    _user_who_pulled = flow.OrderedStringSetParam()

    # historically a boolean but switched to an enum
    force_local = flow.Param(LocalModeValue.DEFAULT_VALUE, UserValue).ui(editable=False,
                                                                         hidden=True)

    with flow.group("File"):
        explore = flow.Child(ExploreEditAction)
        explore_server = flow.Child(ExploreServerAction)
        copy_write_path = flow.Child(CopyWritePath)
        inject_file = flow.Child(InjectFileAction)
        override_path = flow.Child(OverridePathAction)
        dependencies = flow.Child(Dependencies)

    with flow.group('Local Mode'):
        pull_action = flow.Child(PullAction).ui(label="Pull to Local").ui(hidden=True)
        trash_local_file = flow.Child(TrashLocalAction).ui(hidden=True)
        push_action = flow.Child(PushAction).ui(label="Push to Server", hidden=True)
        pull_jobs = flow.Child(PullJobs).ui(hidden=True)
        update_local_dependencies_jobs = flow.Child(PullJobs).ui(hidden=True)
        push_jobs = flow.Child(PushJobs).ui(hidden=True)

    def __init__(self, parent, name):
        super(File, self).__init__(parent, name)

        # historically force_local param was a boolean, if value is still a boolean
        # remove set value to get LocalModeValue.DEFAULT_VALUE
        if isinstance(self.force_local.get(), bool):
            self.force_local.revert_to_default()

    def touch(self):
        self.sum_up.touch()
        return super(File, self).touch()

    def compute_child_value(self, child_value):
        if child_value is self.filename:
            self.filename.set(self.working_path())
        elif child_value is self.local_file:
            self.local_file.set(self.local_path())
        else:
            super(File, self).compute_child_value(child_value)

    def path_basename(self):
        basename = self._basename.get()
        if basename:
            ext = self.path_extension()
            ext = ext and ('.' + ext) or ''
            return basename + ext
        return super(File, self).path_basename()

    def get_environment_namespace(self):
        try:
            return self._parent.get_environment_namespace()
        except AttributeError:
            return None

    def is_folder(self):
        return False

    def available_inputs(self):
        return dict()

    def object_from_path(self, path):
        basename = os.path.basename(path)
        base = basename.split('=')[-1].split('.', 1)[0]
        if base == self.path_basename().split('.', 1)[0] and basename.endswith(
                self.path_extension()):
            return self
        return None

    def find_matching_inputs(self, path):
        from smks_studio.utils.file import seq_matcher

        matcher = seq_matcher()
        available_inputs = self.available_inputs()
        result = []
        for root, folder, files in os.walk(path):
            medias = {}
            for file in sorted(files):
                basename = file
                path = os.path.join(root, file)
                if not file.endswith('mov') and not file.endswith('avi'):
                    match = matcher.search(file)
                    if match:
                        basename = basename.split(match.group(), 1)[0]
                        frame = int(match.group(2))
                        if basename not in medias:
                            medias[basename] = (basename, path, frame, frame)
                        else:
                            product = medias[basename]
                            medias[basename] = (
                            basename, product[1], min(frame, product[2]), max(frame, product[3]))
                else:
                    medias[basename] = (basename, path, -1, -1)

            for basename, file, start, end in medias.values():
                matched_product = available_inputs.get(basename)
                if matched_product:
                    result.append((file, start, end, matched_product[1].replace('\\', '/'),
                                   matched_product[4]))
        return result

    def get_edit_action(self):
        for relation in reversed(self._mng.relations()):
            attribute = getattr(self, relation.name)
            if isinstance(attribute, EditAction):
                return attribute
        return None

    def inject(self, path, validate=False):
        import shutil
        if not self.is_versioned():
            self.add_to_versioning()
        shutil.copyfile(path, self.path())
        self.do_publish("Copy from %s" % os.path.basename(path), validate)
        self.touch()
        self._mng.parent.touch()

    def list_dependencies(self):
        """
        :return: dict which associate dependencies path with some data helping for path replacement, by default these
        data is the different locations in byte in the file
        """
        import re
        import sys
        import logging
        path = self.original_path()
        if not os.path.isfile(path) or not self.IS_TEXT_FILE:
            return []

        dependencies = dict()

        if sys.platform == "win32":
            matcher = re.compile(r"([a-zA-Z]:([\\/]+)|\$)"
                                 r"(\w[\w&=\-. \[\]]*[\\/]+)+"
                                 r"\w[\w& =#\-]+[\w&.#\-\[\]%]*\w(\.\w+)?")
        begin_matcher = re.compile(r"(([a-zA-Z]:([\\/]+))|/\w)"
                                   r"\w[\w&\-. ]*")
        logger = logging.getLogger('kabaret.smks_studio.file')

        current_text = ''
        current_content = []
        current_start = 0
        step = 8
        with open(path, "rb") as fp:
            while 1:
                data = fp.read(step)
                if not data:
                    break
                try:
                    data = data.decode('utf-8')  # from binary to text
                except UnicodeError:
                    current_content.append('\n')
                    current_text = ''.join(current_content).strip()
                else:
                    current_content.append(data)
                    if len(current_content) > 1024:
                        current_text = ''.join(current_content).strip()
                        match = begin_matcher.search(current_text)
                        if match:
                            start, end = match.start(0), match.end(0)
                            current_content = current_content[start // step:]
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
                        start, end = match.start(0), match.end(0)
                        if end < limit:
                            dependencies[match.group()] = dependencies.get(match.group(), []) + [
                                current_start]
                    if end and end >= limit:
                        current_content = current_content[start // step:]
                    else:
                        current_content = []
                        current_start = fp.tell()
                    current_text = ''
            if current_content:
                for match in matcher.finditer(''.join(current_content)):
                    if not os.path.exists(match.group()):
                        logger.debug("Cannot find %r" % match.group())
                    dependencies[match.group()] = dependencies.get(match.group(), []) + [
                        current_start]
        return dependencies

    def summary(self):
        return self.file_sum_up()

    def local_file_is_outdated(self):
        local_date = File.file_modification_date(self.local_file.get())
        remote_date = File.file_modification_date(self.original_path())
        return int(remote_date) - int(local_date) > 25

    def is_local(self):
        """
        :return: True if this file should be used locally, False if it's from server
        """
        local_mode = self.force_local.get()
        if local_mode == LocalModeValue.REMOTE:
            return False
        if os.path.exists(self.local_file.get()):
            if local_mode:
                return True
            if not self.local_file_is_outdated():
                return True
        return False

    def can_publish(self):
        vs_system = self.root().project().versioning_system()
        if self.is_local():
            locker, is_you = vs_system.get_locker(self)
            if not locker or is_you:
                local_date = File.file_modification_date(self.local_file.get())
                remote_date = File.file_modification_date(self.original_path())
                if int(local_date) - int(remote_date) > 25:
                    return True, ""
                else:
                    return False, "Your file version is outdated or not modified"
        return super(File, self).can_publish()

    def run_push_job(self, remove_local=False, wait=False, raise_error=False):
        job = self.push_jobs.create_job()
        job.remove_local.set(remove_local)
        job.notify_end.set(False)
        job.submit()
        if wait:
            job.wait(raise_error=raise_error)

    def push_and_publish(self, publish_message, also_validate=False):
        logger = logging.getLogger('kabaret.smks_studio.push')
        logger.info(
            "Uploading file before publishing...\nprogress:0"
        )
        time.sleep(1)
        self.run_push_job(remove_local=False, wait=True, raise_error=True)
        logger.info(
            "Upload ended. Publishing {}\nprogress:50".format(self.path_basename())
        )
        time.sleep(1)
        super(File, self).do_publish(publish_message, also_validate)
        logger.info("Published\nprogress:100")

    def do_publish(self, publish_message, also_validate=False):
        import threading
        if self.is_local():
            thread = threading.Thread(
                target=self.push_and_publish,
                args=[publish_message, also_validate]
            )
            thread.start()
        else:
            return super(File, self).do_publish(publish_message, also_validate)

    def path(self):
        overridden = self._overridden_path.get()
        if overridden:
            return overridden
        return FileMixin.path(self)

    def working_path(self, local_mode=LocalModeValue.AUTO):
        """
        path where we should save when working on this file

        :param local_mode: option to know if this function should return local or remote path.
        Should be one of these options:
        LocalModeValue.REMOTE
        LocalModeValue.AUTO  -> by default, you should let this option normally
        LocalModeValue.LOCAL
        :return:
        """
        path = self.path()

        if local_mode == LocalModeValue.AUTO:
            project = self.root().project()
            if project.is_push_pull_mode_activated():
                if os.path.exists(self.local_file.get()):
                    path = self.local_file.get()
        elif local_mode == LocalModeValue.LOCAL:
            path = self.local_file.get()

        directory = os.path.dirname(path)
        if not os.path.isdir(directory):
            os.makedirs(directory)
        return path

    def original_path(self):
        return FileMixin.path(self)

    def local_path(self):
        project = self.root().project()
        return self.original_path().replace(project.path(), project.local_path())

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def pull_dependencies(self, progress_visitor=None):
        """
        :param progress_visitor: visitor function called to notify the progression of the pulling process.
        take two arguments: progression (0-100) and message
        :type progress_visitor: function, optional
        """
        # TODO: remake this function
        return

        self.dependencies.update()

        if progress_visitor is None:
            progress_visitor = _void_progress_visitor

        dependencies = self.dependencies.get()
        if dependencies:
            dependencies_path = self.local_dependencies_path()
            try:
                os.makedirs(dependencies_path)
            except OSError:
                pass

            changes = dict({
                0: self.package(dependencies_path,
                                progress_visitor=lambda progress, message: progress_visitor(
                                    progress * 0.45, message))
            })

            self.replace_paths_in_file(changes, lambda progress, message: progress_visitor(
                70 + progress * 0.20, message))

            progress_visitor(95, "Updating local dependencies list...")
            for old_path, new_path in changes[0]:
                self.local_pulled_dependencies.add_item(new_path,
                                                        self.dependencies.get_item(old_path))
            self.local_pulled_dependencies.update()
            self.local_pulled_dependencies.touch()
            progress_visitor(100, "Updated.")

    @classmethod
    def session_uid(cls):
        import platform
        return '%s@%s' % (
            getpass.getuser(),
            platform.node()
        )

    def pull_to_local(self, pull_dependencies=True, progress_visitor=None):
        """
        :param progress_visitor: visitor function called to notify the progression of the pulling process.
        take two arguments: progression float (0-1) and message
        :type progress_visitor: (float, str) -> None
        """
        if not progress_visitor:
            progress_visitor = lambda *args: None

        local_path = self.local_file.get()
        if self.is_versioned():
            # faster for Reversion
            original_path = self.get_version_path(
                version=self.versioning_system().get_work_version(),
                in_repo=True)
        else:
            original_path = self.original_path()

        return self._pull(original_path, local_path, False, pull_dependencies, progress_visitor)

    def pull_empty(self, progress_visitor=None):
        """
        :param progress_visitor: visitor function called to notify the progression of the pulling process.
        take two arguments: progression (0-100) and message
        :type progress_visitor: function, optional
        """
        if not progress_visitor:
            progress_visitor = lambda *args: None

        local_path = self.local_file.get()
        directory = os.path.dirname(local_path)
        try:
            os.makedirs(directory)
        except OSError:
            pass

        with open(local_path, 'w'):
            pass

        self.filename.touch()
        self.touch()

        # self.pull_dependencies(progress_visitor)

        self._user_who_pulled.add(self.session_uid(), 0)
        return local_path

    def pull_valid(self, pull_dependencies=False, progress_visitor=None, force_local=False):
        """
        :param progress_visitor: visitor function called to notify the progression of the pulling process.
        take two arguments: progression (0-100) and message
        :type progress_visitor: function, optional
        :rtype: str
        :return: the local file path
        """

        if not progress_visitor:
            progress_visitor = lambda *args: None

        local_path = self.local_file.get()
        original_path = self.get_direct_read_path()
        return self._pull(original_path, local_path, force_local, pull_dependencies,
                          progress_visitor)

    def _pull(self, original_path, local_path, force_local, pull_dependencies, progress_visitor):
        directory = os.path.dirname(local_path)
        try:
            os.makedirs(directory)
        except OSError:
            pass

        progress_visitor(0, "Pull remote file %s" % original_path)
        local_date = file_modification_date(local_path)
        original_date = file_modification_date(original_path)
        if local_date - original_date > 10:
            progress_visitor(100, "The local version is more recent than the remote one")
            time.sleep(0.1)

        elif local_date - original_date < -1:
            copy_file(original_path, local_path,
                      logger=progress_visitor)

        if force_local:
            self.force_local.set(LocalModeValue.LOCAL)
        else:
            self.force_local.set(LocalModeValue.AUTO)

        self.filename.touch()
        self.touch()

        if pull_dependencies:
            self.pull_dependencies(progress_visitor)
        self._user_who_pulled.add(self.session_uid(), 0)
        return local_path

    def replace_paths_in_file(self, replacements, progress_visitor=None):
        """
        :param replacements: dict of (file position, iterable replacements (old, new))
        """
        import codecs

        if not self.IS_TEXT_FILE:
            return

        result = []
        path = self.working_path()
        try:
            targeted_search_n_replace(path, replacements, result, progress_visitor)
        except:
            return
        if progress_visitor:
            progress_visitor(99, "Writing file %r" % path)
        if result:
            with codecs.open(path, "wb", "latin1") as fp:
                for data in result:
                    fp.write(data)

    def notify_dependency(self, path, dependency_object):
        self.dependencies.list.add_item_from(path, dependency_object)

    def notify_local_dependency(self, path, dependency_object):
        original_dependency = self.dependencies.list.add_item_from(
            dependency_object.get_direct_read_path(), dependency_object)
        self.local_pulled_dependencies.add_item(path, original_dependency)

    def copy_dependency(self, destination_root_path, dependency, force=False):
        import re
        import shutil
        import logging
        import hashlib

        logger = logging.getLogger('kabaret.smks_studio.file')

        corresponding_object = dependency.corresponding_object.get()
        separator_regex = re.compile(r"[\\/]+")
        path = dependency.full_path.get() or dependency.pattern.get()
        pattern = dependency.pattern.get()
        separator = separator_regex.search(pattern)
        if separator:
            separator = separator.group()
        else:
            return path

        if corresponding_object:
            try:
                new_path = corresponding_object.pull_to_local()
            except Exception as e:
                print(e)
                new_path = corresponding_object.path()
            return separator.join(new_path.replace('\\', '/').split('/'))

        destination_name = os.path.basename(path).replace("=", "__")
        if dependency.is_seq():
            destination_name = os.path.basename(path).split('.', 1)[0]
            if len(destination_name) > 10:
                destination_name = str(hashlib.sha224(destination_name.encode()).hexdigest())[:10]
            destination_path = destination_root_path
            path = os.path.dirname(path)
        else:
            destination_path = os.path.join(destination_root_path,
                                            os.path.basename(os.path.dirname(path)))

        if force:
            if_exists_behavior = REPLACE_IF_EXISTS
        else:
            if_exists_behavior = UPDATE_IF_EXISTS

        try:
            os.makedirs(destination_path)
        except OSError:
            pass
        try:
            if os.path.isfile(path):
                new_path = copy_file(path, destination_path,
                                     destination_name=destination_name,
                                     if_exists_behavior=if_exists_behavior, logger=logger.debug)
            else:
                new_path = copy_folder(path, destination_path,
                                       destination_name=destination_name,
                                       if_exists_behavior=if_exists_behavior, logger=logger.debug)
        except (IOError, shutil.Error) as e:
            logger.warning(str(e))
            new_path = pattern
        else:
            if dependency.is_seq():
                new_path = os.path.join(new_path, os.path.basename(pattern))
            new_path = separator.join(new_path.replace('\\', '/').split('/'))
        return new_path

    def package(self, destination_path, checker=None, force=False, progress_visitor=None):
        return
        # TODO: this function has been disabled for now, we just pull work file
        if not self.is_local():
            self.dependencies.update()

        if progress_visitor is None:
            progress_visitor = _void_progress_visitor

        replacements = set()
        dependencies = self.dependencies.get()

        end = len(dependencies)
        for i, dependency in enumerate(dependencies):
            progress_visitor((100 * i) / end, "Copying %r" % dependency.full_path.get())
            if not os.path.exists(dependency.full_path.get()):
                progress_visitor((100 * (i + 0.5)) / end, "\tSkipped.")
                continue
            if not checker or checker(dependency):
                new_path = self.copy_dependency(destination_path, dependency, force)
                progress_visitor((100 * (i + 0.5)) / end, "%s copied into %s" %
                                 (dependency.full_path.get(), new_path))
            else:
                progress_visitor((100 * (i + 0.5)) / end, "\tSkipped.")
                new_path = dependency.pattern.get()
            if os.path.exists(os.path.dirname(new_path)):
                replacements.add((dependency.pattern.get(), new_path))
        return replacements

    def update_local_dependencies(self, force, progress_visitor=False):
        if not self.is_local():
            return
        logger = logging.getLogger('kabaret.smks_studio.files')
        update_thread = UpdateFilesThread(progress_visitor)
        update_thread.start()
        for dependency in self.local_pulled_dependencies.mapped_items():
            logger.debug("Check %s %s" % (dependency.full_path.get(), dependency.dirty.get()))
            if force or dependency.dirty.get():
                update_thread.dependencies_to_update.put(dependency)
        update_thread.stop()
        return update_thread

    def run_update_local_dependencies(self, force=False):
        do_it = force or any(
            dependency.dirty.get() for dependency in self.local_pulled_dependencies.mapped_items())
        if do_it:
            self.pull_action.show_console.set(True)
            self.pull_action.run('')
            return True
        return False

    def trash_local(self):
        import shutil

        if self.is_local():
            local_file = self.local_file.get()

            file_path, file_ext = os.path.splitext(local_file)
            trash_dst = os.path.join(self.root().project().local_trash_path(),
                                     file_path + '%04d' + file_ext)

            if os.path.exists(trash_dst):
                os.remove(trash_dst)

            shutil.move(local_file, trash_dst)
            self._user_who_pulled.remove(self.session_uid())

    def push_to_remote(self, remove_local, progress_visitor=None):
        local_path = self.local_path()
        original_path = self.original_path()

        if self.local_file_is_outdated():
            raise RuntimeError("You local version is outdated !")

        changements = dict({0: set()})
        for dependency in self.local_pulled_dependencies.mapped_items():
            changements[0].add((dependency.pattern.get(), dependency.original_pattern.get()))

        progress_visitor(0, "Retrieve original dependencies")
        self.replace_paths_in_file(changements, progress_visitor)

        progress_visitor(15, "Pushing {} to {}".format(local_path, original_path))
        if os.path.abspath(local_path) != os.path.abspath(original_path):
            try:
                os.makedirs(os.path.dirname(original_path))
            except OSError:
                pass
            copy_file(local_path, original_path,
                      logger=lambda x, msg: progress_visitor(25 + x * 75, msg))
        if remove_local:
            self.trash_local()

        self.touch()
        self.filename.touch()


class CreateFolderAction(SmksAction):
    """
    Create new folder and add it to versioning
    """

    SHOW_IN_PARENT_INLINE = False

    _CREATE_BUTTON = 'Create Folder'
    _folder = flow.Parent()

    def allow_context(self, context):
        return not os.path.exists(self._folder.path())

    def run(self, button):
        self.message.set('Creating Path %r' % (self._folder.path()))
        self._folder.path_ensure_exists()
        self._folder.add_to_versioning()
        self.message.set('Path created and added to versioning')
        self._folder.touch()

        return self.get_result(close=True)


class ExploreFolderEditAction(ExploreEditAction):

    def _get_edited_path(self, button):
        path = self._file.dirname.get()
        if not os.path.exists(self._file.path()):
            path = os.path.dirname(path)
        return path.replace('/', '\\')


class CreateNewVersionAction(SmksAction):
    """
    Create a new version of the folder and also add it to versioning if it's not already done
    """

    _task = flow.Parent(2)
    _folder = flow.Parent()

    OK = 'Create'
    DEFAULT_MESSAGE = "Create a new version"

    def allow_context(self, context):
        return bool(self._folder.is_versioned())

    def run(self, button):
        version = self._folder.compute_new_version()
        self._folder.create_new_version(version, False)


class Folder(Versionable, FolderMixin):
    ICON = 'folder'

    dirname = flow.Computed()
    _basename = flow.Param("")
    _overridden_path = flow.Param("")

    create = flow.Child(CreateFolderAction)
    create_new_version_action = flow.Child(CreateNewVersionAction).ui(label="Create New Version")

    explore = flow.Child(ExploreFolderEditAction)

    def compute_child_value(self, child_value):
        if child_value == self.dirname:
            self.dirname.set(self.path())
        else:
            super(Folder, self).compute_child_value(child_value)

    def path(self):
        overridden = self._overridden_path.get()
        if overridden and os.path.isfile(overridden):
            return overridden
        return FolderMixin.path(self)

    def working_path(self):
        return self.path()

    def get_valid_dirname(self):
        return self.get_valid_filename()

    def path_basename(self):
        _basename = self._basename.get()
        if _basename:
            return _basename
        return super(Folder, self).path_basename()

    def is_folder(self):
        return True

    def summary(self):
        return self.file_sum_up()

    def add_to_versioning(self):
        path = self.path()
        if not os.path.isdir(path):
            os.makedirs(path)

        return super(Folder, self).add_to_versioning()

    @classmethod
    def ensure_folder_usable(cls, path, max_time=5.0):
        import time
        import datetime

        sleep_time = 0
        error = None

        check_file = os.path.join(path, '.' + os.path.basename(path))
        while sleep_time < max_time:
            try:
                with open(check_file, 'w') as fp:
                    fp.write(datetime.datetime.now().isoformat().replace('T', ' '))
            except (OSError, IOError) as e:
                time.sleep(0.5)
                sleep_time = sleep_time + 0.5
                error = e
            else:
                break
        if not os.path.isfile(check_file):
            raise RuntimeError("Cannot use %r: %s" % (path, str(error)))
        return path

    def create_new_versions(self, versions, also_validate, in_repo=False,
                            inherit_previous_version=False, message=''):
        # TODO: remove also_validate option
        path = self.path()
        if not os.path.isdir(path):
            os.makedirs(path)

        vs_system = self.root().project().versioning_system()
        head_version = vs_system.get_head_version()
        valid_version = vs_system.get_valid_version()

        if not vs_system.is_versioned(self):
            vs_system.add_to_versioning(self)
            if also_validate:
                vs_system.add_version_to_version(self, valid_version, head_version)
        else:
            old_version_path = ''
            if valid_version:
                old_version_path = vs_system.get_path(self, version=valid_version, in_repo=True)

            vs_system.publish(self, message or "New Version", also_validate)

            if inherit_previous_version and valid_version:
                head_version_path = vs_system.get_path(self, version=head_version, in_repo=True)

                if os.path.isdir(old_version_path):
                    # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
                    copy_folder(old_version_path, head_version_path,
                                logger=logging.getLogger("kabaret.smks_studio.files").info,
                                if_exists_behavior=UPDATE_IF_EXISTS,
                                skip_pattern=".*")
                    logging.getLogger("kabaret.smks_studio.dev"). \
                        debug(
                        'Copied folder : {} to {}'.format(old_version_path, head_version_path))

        head_rev = vs_system.get_version_revision(self, head_version)
        work_rev = vs_system.get_version_revision(self, "WORK")

        versioned_path = ''
        for version in versions:
            if head_rev:
                vs_system.add_version_to_revision(self, version, head_rev)
            elif work_rev:
                vs_system.add_version_to_revision(self, version, work_rev)

            versioned_path = vs_system.get_path(self, version=version, in_repo=in_repo)

            self.ensure_folder_usable(versioned_path)

        return versioned_path

    def create_new_version(self, version, also_validate, in_repo=False,
                           inherit_previous_version=False, message=''):
        if not version:
            version = self.compute_new_version()

        return self.create_new_versions([version], also_validate, in_repo,
                                        inherit_previous_version=inherit_previous_version,
                                        message=message)

    def ensure_version_exists(self, version, in_repo=False, inherit_previous_version=False):
        vs_system = self.root().project().versioning_system()
        try:
            versioned_path = vs_system.get_path(self, version=version, in_repo=in_repo)
            self.ensure_folder_usable(versioned_path, max_time=0.75)
        except:
            return self.create_new_version(version, False, in_repo,
                                           inherit_previous_version=inherit_previous_version)
        else:
            return versioned_path

    def trash_local(self):
        return
