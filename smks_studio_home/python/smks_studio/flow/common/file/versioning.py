"""
Version System Interface

See https://docs.google.com/document/d/1C6ls4Y-wbpC--SX9hgNx7i-3NHeCnBgV6nYEdhHELhQ/edit?usp=sharing
to learn more about versioning

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
import logging
import os
import time
from collections import OrderedDict

from kabaret import flow
from kabaret.app import resources
from six import string_types as basestring

from smks_kabaret import flow as smks_flow
from smks_kabaret.flow.user import UserType
from smks_kabaret.utils import find_attr_in_parents
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.task.status import PublishTrackedTask
from ..action.edit_action import ExploreEditAction, ExtensionBasedEditAction

_TestFile = None


def TestFile():
    """
    :return: a pseudo class which simulate a file
    """
    global _TestFile
    from .file import File

    if not _TestFile:
        class __Test(File):
            def path_dirname(self):
                return os.path.join(super(_TestFile, self).path_dirname(), 'D_' + self.path_basename())

        _TestFile = __Test
    return _TestFile


class TestFiles(flow.Map, FolderMixin):

    @classmethod
    def mapped_type(cls):
        return TestFile()

    def _get_mapped_item_type(self, mapped_name):
        return TestFile()

    def path(self):
        return os.path.join(self.root().project().path(), '.unit_test')


class VersioningUnitTest(smks_flow.SmksAction):
    _vs_system = flow.Parent()
    _test_files = flow.Child(TestFiles)

    DEFAULT_MESSAGE = "Create files and version them"
    OK = 'Test'
    USER_RESTRICTION = UserType.TECH

    files_count = flow.Param(10)
    iterations = flow.Param(100)
    file_size = flow.Param(10000)
    max_threads = flow.Param(5)
    verbose = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(VersioningUnitTest, self).__init__(parent, name)
        self._threads = []
        self.read_profiling = []
        self.write_profiling = []
        self.errors = []

    def _unit_test(self, i, iterations, verbose):
        import threading
        import random
        import time

        vs_system = self._vs_system

        id = i + random.randint(0, 10)
        file_size = self.file_size.get()

        try:
            file = self._test_files.get_mapped("File%03d" % id)
        except flow.MappedNameError:
            file = self._test_files.add("File%03d" % id)

        try:
            read_file = self._test_files.get_mapped("File%03d" % (id - 1))
        except flow.MappedNameError:
            read_file = None

        try:
            for j in range(iterations):
                result = []
                result.append("add_to_versioning: %s" % str(vs_system.add_to_versioning(file)))
                result.append("get_locker: %s" % str(vs_system.get_locker(file)))
                result.append("can_edit: %s" % str(vs_system.can_edit(file)))
                result.append("can_steal: %s" % str(vs_system.can_steal(file)))

                attempt = 0
                while not vs_system.can_edit(file)[0] and attempt < 5:
                    time.sleep(1)
                    attempt += 1

                if not vs_system.can_edit(file)[0]:
                    continue

                size = file_size
                size = random.randint(int(size * 0.5), int(size * 1.5))
                read_path = None

                if vs_system.can_publish(file)[0]:
                    print("Publishing file %s" % file.path())
                    threading.Thread(target=vs_system.publish, args=(file, "UNIT TEST %d" % j, True)).start()

                    start = time.time()
                    read_path = file.get_direct_read_path()
                    print("Making file %s of size: %sko" % (read_path, size))

                    if read_path and os.path.isfile(read_path):
                        with open(read_path, 'r') as fp:
                            fp.read(size)
                    with open(file.path(), 'r') as fp:
                        fp.read(int(size / 2))
                    with open(read_path, 'r') as fp:
                        fp.read(size)
                    end = time.time()
                    self.read_profiling.append(end - start)

                if verbose:
                    print("Making file %s of size: %sko" % (file.path(), size))

                start = time.time()
                with open(file.path(), 'w') as fp:
                    for k in range(size):
                        fp.write("*" * 800 + '\n')
                        fp.write("." * 800 + '\n')
                end = time.time()
                self.write_profiling.append(end - start)

                result.append("lock: %s" % str(vs_system.lock(file)))
                result.append("get_locker: %s" % str(vs_system.get_locker(file)))
                result.append("can_edit: %s" % str(vs_system.can_edit(file)))
                result.append("can_steal: %s" % str(vs_system.can_steal(file)))

                if read_file:
                    start = time.time()
                    with open(read_file.path(), 'r') as fp:
                        fp.read(size)
                    end = time.time()
                    self.read_profiling.append(end - start)

                start = time.time()
                with open(file.path(), 'w') as fp:
                    for k in range(size):
                        fp.write("." * 800 + '\n')
                        fp.write("*" * 800 + '\n')
                end = time.time()
                self.write_profiling.append(end - start)

                if verbose:
                    print('\n'.join(result))

            result = []
            result.append("publish: %s" % str(vs_system.get_history(file)))
            result.append("publish: %s" % str(vs_system.get_version_revision(file, vs_system.get_valid_version())))

            if verbose:
                print('\n'.join(result))

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.errors.append(e)

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return

        verbose = self.verbose.get()
        iterations = self.iterations.get()
        max_threads = self.max_threads.get()
        self._threads = []
        self.read_profiling = []
        self.write_profiling = []
        self.errors = []

        for i in range(self.files_count.get()):
            if len(self._threads) > max_threads:
                previous_thread = self._threads.pop(0)
                previous_thread.join()
            thread = threading.Thread(target=self._unit_test, args=[i, iterations, verbose])
            thread.start()
            self._threads.append(thread)

        time.sleep(1)

        for thread in self._threads:
            thread.join()

        logging.getLogger("kabaret.smks_studio.versioning").info(
            "Unit test ended.\nBenchmark for size:%sko\nRead time: %s\nWrite time: %s\nErrors: %s" %
            (
                self.file_size.get(),
                sum(self.read_profiling) / len(self.read_profiling),
                sum(self.write_profiling) / len(self.write_profiling),
                len(self.errors)
            )
        )


class VersioningSystem(smks_flow.SmksObject):
    unit_test = flow.Child(VersioningUnitTest)

    def is_versioned(self, file):
        """
        return True if the file is registered in the versioning system
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def is_unnamed_version(self, revision_id):
        """
        Return True if the revision is not an official version (generally a basic save)
        """
        raise NotImplementedError()

    def add_to_versioning(self, file):
        """
        Register the file in the versioning system
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def get_locker(self, file):
        """
        Return a tuple (locker login: str, can edit: bool) telling who is the current locker and if the current user
        can edit
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def can_edit(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the file can be edited.
        If it's not possible, the second value tell why.
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def lock(self, file):
        """
        Lock the file and make it available to write
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def on_edit(self, file, process):
        """
        callback called when the file is going to be opened, the system can lock the file and/or run a watcher and
        should return the file path is it's different to the original path
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :type process: subprocess.Popen
        """
        raise NotImplementedError

    def can_steal(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be stolen.
        If it's not possible, the second value tell why.
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def steal(self, file):
        """
        unlock the file and give the lock to the current user
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def can_trash_work(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be trash and
        if the last public revision can be retrieve. If it's not possible, the second value tell why.
        :type  file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def trash_work(self, file):
        """
        Trash the current work and replace it with the last public revision
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def can_publish(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be published.
        If it's not possible, the second value tell why.
        :type file: smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def publish(self, file, message, also_validate, version_name=""):
        """
        Create a new Version of the file and make it available.
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :param version_name: if not empty, a version will be associated to this
        new revision
        :return: Action.get_result() to indicate the next action if there's one
        """
        raise NotImplementedError()

    def add_version_to_revision(self, file, version_id, revision):
        """
        Add a new version to a revision, if the version is already assigned, reassign it to the given revision
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :param version_id: new version
        """
        raise NotImplementedError()

    def remove_version_from_revision(self, file, version_id, revision):
        """
        Remove a existing version from a revision
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :param version_id: new version
        """
        raise NotImplementedError()

    def get_version_revision(self, file, version_id):
        """
        Return the revision corresponding to the given version
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :param version_id: requested version
        :return: the id of the revision assigned to the given version, if no revision is found, return an empty string
        """
        raise NotImplementedError()

    def get_revision_versions(self, file, revision_id):
        """
        Return the revision corresponding to the given version
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :param version_id: requested version
        :return: the id of the revision assigned to the given version, if no revision is found, return an empty string
        """
        raise NotImplementedError()

    def get_history(self, file, **kwargs):
        """
        Return the revisions list
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :return: list of tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        :rtype: list
        """
        raise NotImplementedError()

    def get_revision_entry(self, file, revision):
        """
        return revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        raise NotImplementedError()

    def get_versions(self, file):
        """
        Return the versions list ordered by time
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :return: list of versions id
        :rtype: list
        """
        raise NotImplementedError()

    def validate_revision(self, file, rev_id):
        """
        flag the given revision as valid version
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :return: Action.get_result() to indicate the next action if there's one
        """
        self.add_version_to_revision(file, self.get_valid_version(), rev_id)

    def get_head_version(self):
        """
        return the public version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return 'HEAD'

    def get_work_version(self):
        """
        return the public version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return 'WORK'

    def get_valid_version(self):
        """
        return the valid version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return 'VALID'

    def revision_is_valid(self, file, rev_id):
        """
        return True if the revision is valid
        :param file: smks_studio.flow.common.file.file.File object
        """
        raise NotImplementedError()

    def get_version_from_path(self, path):
        """
        analyse path and try to find the version name of the given file
        or folder
        :param str path: path to format
        """
        raise NotImplementedError()

    def get_next_version(self, file, default_prefix='V'):
        '''
        Returns the next version following the given ones.
        (incremetal_versions must be ordered like the return value of get_versions())
        '''
        versions = self.get_versions(file)
        if not versions:
            return default_prefix + '001'
        prefix = default_prefix
        last = 0
        for v in versions:
            try:
                _last = int(v[1:])
            except (ValueError, TypeError):
                pass
            else:
                if _last > last:
                    last = _last
                    prefix = v[0]
        return '%s%03d' % (prefix, last + 1)

    def get_direct_read_path(
        self, file, revision_path=False, in_repo=True, ensure_version=False, version=""
    ):
        """
        return the read path of the file
        :param file: smks_studio.flow.common.file.file.File object
        :param revision_path: if True, should return the revision path rather than the version symlink
        :param in_repo: if True, return the repo path, especially for RVS, it returns the real
        physical path which is faster to read because it does go through the FUSE system
        :param ensure_version: In current supa systems, read version is named "VALID", if ensure_version
        is True, ensure to get "VALID" version and if not exists it raise an error, otherwise it
        returns the last available version
        :param str version: get the path for the specified version, if empty or None,
        will get the valid version by default
        """
        version = version or self.get_valid_version()
        if revision_path:
            path = self.get_path(file, revision=self.get_version_revision(file, version), in_repo=in_repo)
        else:
            path = self.get_path(file, version=version, in_repo=in_repo)
        if not path or not os.path.exists(path):
            if ensure_version:
                raise RuntimeError("Cannot find any \"{}\" version of {}".format(version, file))
            path = self.get_path(file, version=self.get_head_version(), in_repo=in_repo)
        return path

    def get_direct_write_path(self, file, revision_path=False, in_repo=False):
        """
        return the write path of the file
        :param file: smks_studio.flow.common.file.file.File object
        :param ensure_exists: if True, should create the file before returning the path
        """
        if not self.is_versioned(file):
            return file.path()
        version = self.get_work_version()
        if revision_path:
            return self.get_path(file, revision=self.get_version_revision(file, version), in_repo=in_repo)
        return self.get_path(file, version=version, in_repo=in_repo)

    def get_path(self, file, version=None, revision=None, in_repo=False):
        """
        Returns the versioned file at the given version or revision.
        If in_repo is True, the path will be the repo path (not managed by rvs, but faster)
        """
        raise NotImplementedError()

    def add_version_to_version(self, file, new_version, target_version):
        self.add_version_to_revision(file, new_version, self.get_version_revision(file, target_version))

    def get_revision_path(self, file, revision, in_repo=False):
        return self.get_path(file, revision=revision, in_repo=in_repo)

    def get_valid_path(self, file, in_repo=False):
        return self.get_path(file, version=self.get_valid_version(), in_repo=in_repo)

    def is_validated(self, file):
        head_revision = self.get_version_revision(file, self.get_head_version())
        return self.revision_is_valid(file, head_revision)

    def validate_version(self, file, version):
        revision_name = self.get_version_revision(file, version)
        if revision_name is None:
            raise ValueError('Could not validate version %r (version not found).' % version)
        return self.validate_revision(file, revision_name)

    def get_head_revision(self, file):
        '''
        Returns last revision
        '''
        return self.get_version_revision(file, self.get_head_version())

    def file_sum_up(self, file):
        """
        Return a html formatted text describing the file status
        """
        text = ['Available']

        if not self.is_versioned(file):
            image = resources.get('icons.flow', 'dead_file')
            text[0] = "<font color='#C42'> Not reversioned</font>"
        else:
            locker, is_you = self.get_locker(file)
            if locker:
                if is_you:
                    owner = ("edit", "#9FB", "<b>You are working on</b>")
                else:
                    owner = ("lock", "#F85", locker)
                image = resources.get('icons.flow', owner[0])
                text[0] = "<font color='%s'> %s</font>" % (owner[1], owner[2])
            else:
                image = resources.get('icons.flow', 'unlock')
                if self.can_publish(file)[0]:
                    text[0] = "<font color='#FE7'>Modified.</font>"
                else:
                    text[0] = "<font color='#9BA'> Available</font>"
                    if not self.is_validated(file):
                        text[0] += "<br/><font color='#F85'> Last version not validated.</font>"
                    else:
                        text[0] += "<br/><font color='#5F8'> Valid.</font>"
        sum_up = '<table><tr>'

        if image:
            sum_up += '<td valign=\"middle\"><img src="%s" height="20"/></td>' % image
        sum_up += "<td valign=\"middle\"> %s</font></td></tr>" % text[0]
        for t in text[1:]:
            sum_up += "<tr><td valign=\"middle\"> %s</font></td></tr>" % t

        sum_up += "</table>"
        return sum_up

    def ensure_versioned(self, file):
        if not self.is_versioned(file):
            self.add_to_versioning(file)


class VersionEditAction(ExtensionBasedEditAction):
    ICON = "edit_file"
    _entry = flow.Parent()

    def _get_edited_path(self, button):
        return self._entry.get_filename()


class VersionExploreAction(ExploreEditAction):
    _entry = flow.Parent()

    def _get_raw_path(self):
        return self._entry.get_filename()


class ValidateAction(smks_flow.SmksAction):
    ICON = 'validate'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    REVALIDATE, OK = "Revalidate", "Validate"
    DEFAULT_MESSAGE = 'This will make this revision used by all dependencies.'

    def get_buttons(self):
        vs_system = self.root().project().versioning_system()

        if vs_system.get_valid_version() in self._entry.versions.get():
            self.message.set('This revision is already validated.')
            return [self.CANCEL, self.REVALIDATE]

        return super(ValidateAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        vs_system = self.root().project().versioning_system()

        vs_system.validate_revision(self._history._file, self._entry._id)

        self._history._file.touch()  # update parent summary
        self._history.touch()
        return self._history._file.trigger_on_validate()


class UseThisVersionAsWorkAction(smks_flow.SmksAction):
    ICON = 'reset'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    publish = flow.SessionParam(False).ui(editor='bool')

    CANCEL, OK = 'Cancel', 'Overwrite gro !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        timestamp = self._entry.timestamp.get()
        self.message.set("<font color='orange'><b>You are going to overwrite the current"
                         "version with this one (from %s)</b></font>" %
                         time.strftime("%a, %d %b %Y %H:%M:%S", time.localtime(timestamp)))
        return [self.CANCEL, self.OK]

    def run(self, button):
        from smks_studio.utils.file import copy_folder, copy_file
        if button == self.CANCEL:
            return

        file = self._history._file
        source = self._entry.get_filename()

        if os.path.isdir(source):
            copy_folder(source, file.path())
        else:
            try:
                path = file.file_path()
            except AttributeError:  # Compatibility for Work and Product
                path = file.path()
            copy_file(source, path)

        if self.publish.get():
            versions = self._entry.versions.get()
            if versions:
                message = "Reset to %s" % versions[0]
            else:
                timestamp = self._entry.timestamp.get()
                message = "Reset to %s" % time.strftime("%d %b %H:%M", time.localtime(timestamp))
            file.do_publish(message, False)
        file.touch()
        return self.get_result(goto=file.oid(), goto_target="Versa")


class AddVersionAction(smks_flow.SmksAction):
    ICON = 'add'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    new_versions = flow.Param('')
    OK = 'Add'
    DEFAULT_MESSAGE = 'Enter the names of the versions to add here (separated with space):'

    def run(self, button):
        if button is self.CANCEL:
            return

        vs_system = self.root().project().versioning_system()

        vs_system.add_version_to_revision(self._history._file, self.new_versions.get(), self._entry._id)

        self._history._file.touch()  # update parent summary
        self._history.touch()


class RemoveVersionAction(smks_flow.SmksAction):
    ICON = 'delete'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    def get_buttons(self):
        versions = self._entry.versions.get()
        if versions:
            self.message.set('Click the Version to remove')
            return [self.CANCEL] + versions.split(', ')
        else:
            self.message.set('No version to remove here.')
            return [self.CANCEL]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return

        vs_system = self.root().project().versioning_system()

        vs_system.remove_version_from_revision(self._history._file, button, self._entry._id)

        self._history._file.touch()  # update parent summary
        self._history.touch()


class VersionHistoryEntry(flow.Object):
    _history = flow.Parent()

    timestamp = flow.Computed().ui(editor="datetime")
    owner = flow.Computed()
    message = flow.Computed()
    versions = flow.Computed()

    validate = flow.Child(ValidateAction)
    use_this_as_work = flow.Child(UseThisVersionAsWorkAction)
    add_version = flow.Child(AddVersionAction)
    remove_version = flow.Child(RemoveVersionAction)

    explore = flow.Child(VersionExploreAction)
    edit = flow.Child(VersionEditAction)

    def __init__(self, parent, name):
        super(VersionHistoryEntry, self).__init__(parent, name)
        self._id = 0

    def set_id(self, id):
        self._id = id

    def compute_child_value(self, child_value):
        if child_value in (self.timestamp, self.owner, self.message, self.versions):
            return
        super(VersionHistoryEntry, self).compute_child_value(child_value)

    def get_filename(self):
        vs_system = self.root().project().versioning_system()
        if isinstance(self._id, basestring) and len(os.path.split(self._id)[0]) > 0:  # is a path
            return self._id
        return vs_system.get_path(self._history._file, revision=self._id)

    def get_dirname(self):
        vs_system = self.root().project().versioning_system()
        return os.path.dirname(vs_system.get_path(self._history._file, revision=self._id))

    def path(self):
        return self.get_filename()


class ToggleRevisions(flow.Action):
    _history = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._history._show_revisions = not self._history._show_revisions
        self._history.refresh_cache()
        self._history.touch()
        return self.get_result(refresh=True)

    def _fill_ui(self, ui):
        ui["label"] = "Show Revisions" if not self._history._show_revisions else "Hide Revisions"


class FileHistory(flow.DynamicMap):
    ICON = 'rvs_rev'

    _file = flow.Parent(2)
    toggle_revisions = flow.Child(ToggleRevisions)

    @classmethod
    def mapped_type(cls):
        return VersionHistoryEntry

    def __init__(self, parent, name):
        super(FileHistory, self).__init__(parent, name)
        self._entries = OrderedDict()
        self._show_revisions = False
        self._vs_system = self.root().project().versioning_system()

    def columns(self):
        return ['Time', 'Versions', 'Owner', 'Message']

    def get_valid_version_history_entry(self):
        """
        Gets the valid VersionHistoryEntry
        If no valid version, returns None
        :return: valid version history entry or None
        :rtype: VersionHistoryEntry or None
        """
        for i in self.mapped_items():
            versions = i.versions.get()
            if "VALID" in versions:
                return i

    def clear_cache(self):
        '''
        Remove all Objects from the Map.
        '''
        self._entries = OrderedDict()

    def refresh_cache(self):
        if not self._vs_system.is_versioned(self._file):
            return

        rows = self._vs_system.get_history(self._file, with_revisions=self._show_revisions)
        self._entries = dict()

        for index, row in enumerate(rows):
            entry_name = 'H_%04d' % index
            self._entries[entry_name] = row

    def ensure_cache_is_updated(self):
        if self._entries is None:
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entries

    def mapped_names(self, page_num=0, page_size=None):
        self.refresh_cache()
        return self._entries.keys()

    def _configure_child(self, child):
        if not child._id:
            entry = self._entries[child.name()]
            child.set_id(entry[0])
            child.timestamp.set(entry[1])
            child.owner.set(entry[2])
            child.message.set(entry[3])
            child.versions.set(entry[4])

    def get_mapped(self, name):
        if not self._entries:
            self.refresh_cache()
        return super(FileHistory, self).get_mapped(name)

    def _get_mapped_item_type(self, mapped_name):
        try:
            return self._file.version_entry_type()
        except AttributeError:
            return super(FileHistory, self)._get_mapped_item_type(mapped_name)

    def _fill_row_cells(self, row, item):
        row.update(
            dict(
                Time=time.ctime(item.timestamp.get()),
                Versions=str(item.versions.get()),
                Owner=item.owner.get(),
                Message=item.message.get().strip().replace('\n', ' | '),
            )
        )

    def _fill_row_style(self, style, item, row):
        vers = item.versions.get()
        if isinstance(vers, basestring):
            vers = [v.strip() for v in vers.split(',')]
        if 'VALID' in vers:
            style['icon'] = 'rvs_valid'
        elif "WORK" in vers:
            style['icon'] = 'rvs_work'
        elif self._vs_system.is_unnamed_version(item._id):
            style['icon'] = 'rvs_unnamed_ver'
        else:
            style['icon'] = 'rvs_ver'


class HistoryGroup(flow.Object):
    _file = flow.Parent()

    versions = flow.Child(FileHistory).ui(expanded=True)

    def columns(self):
        return self.versions.columns()

    def clear_cache(self):
        self.versions.clear_cache()

    def has_mapped_name(self, name):
        return self.versions.has_mapped_name(name)

    def mapped_names(self, page_num=0, page_size=None):
        return self.versions.mapped_names(page_num, page_size)

    def get_mapped(self, name):
        return self.versions.get_mapped(name)

    def mapped_items(self):
        return self.versions.mapped_items()


class VersioningAction(smks_flow.SmksAction):

    def allow_context(self, context):
        try:
            system = self.root().project().versioning_system()
        except (NotImplementedError, AttributeError):
            return False
        return system is not None

    def get_versioning_system(self):
        return self.root().project().versioning_system()


class AddToVersioningAction(VersioningAction):
    _file = flow.Parent()

    DEFAULT_MESSAGE = 'This file is not under versioning\nAdd it ?'
    CANCEL, OK = 'Cancel', 'Add to versioning'

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType

        if self._file.is_versioned():
            return False

        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.TECH):
                return False
        return True

    def run(self, button):
        self.get_versioning_system().add_to_versioning(self._file)
        self._file.touch()


class StealWorkAction(VersioningAction):
    """
    Get the lock and the work done since the last published version
    """
    ICON = 'steal'

    _file = flow.Parent()

    OK = "Let it be mine !!"

    def allow_context(self, context):
        if not super(StealWorkAction, self).allow_context(context):
            return False
        vs_system = self.get_versioning_system()

        if not vs_system.is_versioned(self._file):
            return False

        locker, is_you = vs_system.get_locker(self._file)
        if is_you:
            return False

        if locker is None:
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        vs_system = self.get_versioning_system()

        if not vs_system.is_versioned(self._file):
            self.set_error_message('File is not versioned!')
            return [self.CANCEL]

        locker, is_you = vs_system.get_locker(self._file)
        if is_you:
            self.set_error_message('You already have the Lock!')
            return [self.CANCEL]

        if locker is None:
            self.set_error_message('Nobody has the Lock, can\'t steal it!')
            return [self.CANCEL]

        self.message.set('%r has the lock.' % locker)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return

        vs_system = self.get_versioning_system()

        success, msg = vs_system.steal(self._file)

        if not success:
            self.set_error_message('ERROR: ' + msg)
            return self.get_result(close=False)

        self._file.touch()
        self._file._mng.parent.touch()
        return self.get_result(refresh=True)


class TrashWorkAction(VersioningAction):
    """
    Trash the work done since the last published version
    """
    ICON = ('icons.gui', 'opened_garbage')

    SHOW_IN_PARENT_INLINE = False

    _file = flow.Parent()

    DEFAULT_MESSAGE = "You're going to trash your current work. \nAre you sure to this ?"
    CANCEL, OK = 'Cancel', 'Yes, I am!'

    def allow_context(self, context):
        if not super(TrashWorkAction, self).allow_context(context):
            return False

        vs_system = self.get_versioning_system()
        if not vs_system.is_versioned(self._file):
            return False

        return vs_system.can_trash_work(self._file)[0]

    def get_buttons(self):
        vs_system = self.get_versioning_system()
        file = self._file.path()

        if not vs_system.is_versioned(self._file):
            self.set_error_message('The file is not versioned.')
            return [self.CANCEL]

        ok, why = vs_system.can_trash_work(self._file)
        if not ok:
            self.set_error_message("The system can't trash the current work:\n%s" % why)
            return [self.CANCEL]

        return super(TrashWorkAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        vs_system = self.get_versioning_system()

        success, msg = vs_system.trash_work(self._file)

        if not success:
            self.set_error_message('ERROR: ' + msg)
            return self.get_result(close=False)

        self._file.touch()
        self._file._mng.parent.touch()
        return self.get_result(refresh=True)


class OpenHistoryAction(VersioningAction):
    ICON = 'time'

    _file = flow.Parent()
    history = flow.Child(FileHistory).ui(expanded=True)

    OK = 'Close'

    def allow_context(self, context):
        if not super(OpenHistoryAction, self).allow_context(context):
            return False
        return self.get_versioning_system().is_versioned(self._file)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def run(self, button):
        return self.get_result()


class ValidateValue(flow.values.BoolValue):
    _publish_action = flow.Parent()  # type: PublishWorkAction

    def _fill_ui(self, ui):
        can_validate, why = self._publish_action.can_validate_and_why()
        ui["editable"] = ui.get("editable", True) and can_validate
        if not can_validate:
            ui["tooltip"] = "{}<br/>" \
                            "<font color=\"red\">{}</font>".format(ui.get("tooltip", ""), why)

    def get(self):
        if not self._publish_action.can_validate_and_why()[0]:
            return False
        return super(ValidateValue, self).get()


class ExtraMessageValue(flow.values.ComputedValue):

    _publish_action = flow.Parent()  # type: PublishWorkAction

    def get(self):
        try:
            value = self._publish_action.get_additional_publish_message()
        except Exception as e:
            print(e)
            value = ""
        return value

    def _fill_ui(self, ui):
        ui["editor"] = "label"
        if not self.get():
            ui["hidden"] = True


class PublishWorkAction(VersioningAction):
    """
    Release the lock and Make your work available for everyone
    """
    ICON = 'rvs_publish'
    _file = flow.Parent()

    publish_message = flow.Param('')
    extra_message = flow.Computed(computed_value_type=ExtraMessageValue).ui(
        tooltip="Automatic extra comment from pipe", editor="label", format="markdown",
        label="Extra Comment", icon="message"
    )
    validate = flow.Param(True, ValidateValue).ui(
        editor='bool', icon="validate",
        tooltip="Add special flag which make the published version usable in the "
                "following steps"
    )

    on_validate_options = smks_flow.SmksRelative(cached=True).ui(hidden=True)

    _PUBLISH_BUTTON = 'Publish'
    _CANCEL_BUTTON = 'Cancel'

    DEFAULT_MESSAGE = 'Make your work available:'
    CANCEL, OK = _CANCEL_BUTTON, _PUBLISH_BUTTON

    def _file_object(self):
        return self._file

    def allow_context(self, context):
        if not super(PublishWorkAction, self).allow_context(context):
            return False
        return self._file_object().is_versioned()

    def get_child_relative_oid(self, relation):
        """
        :param kabaret.flow.object._Relation relation:
        """
        # find on_validate_options from parents
        if relation is PublishWorkAction.on_validate_options:
            relative = None
            try:
                relative = self._file.on_validate_options
            except AttributeError:
                options_getter = find_attr_in_parents(self, "get_on_validate_options", 2)
                if options_getter:
                    relative = options_getter()
            return relative.oid() if relative else None
        return None

    def get_additional_publish_message(self):
        """
        some info which can add in a publishing message given the state of the work.
        Can especially be used to give the last sanity check result.
        """
        parent = self._file
        while parent:
            try:
                message = parent.get_additional_publish_message()
            except NotImplementedError:
                message = ""
            if message:
                return message
            parent = parent._mng.parent
        return ""

    def can_validate_and_why(self):
        """
        :return: a tuple (bool, str) which tell if we can validate the work. First value
        is True if it is possible otherwise False. The second one tell why.
        For example if a sanity check returns some errors, it can return (False, "The sanity check
        failed !")
        """
        parent = self._file
        while parent:
            try:
                can_validate = parent.can_validate_and_why()
            except NotImplementedError:
                can_validate = None
            if can_validate is not None:
                return can_validate
            parent = parent._mng.parent
        return True, ""

    def get_buttons(self):
        file = self._file_object()

        ok, why = file.can_publish()
        if not ok:
            self.set_error_message('Sorry, you cannot publish this.\n%s' % why)
            return [self._CANCEL_BUTTON]
        else:
            self.set_error_message("")

        return super(PublishWorkAction, self).get_buttons()

    def run(self, button):
        import string

        if button is self.CANCEL:
            return

        publish_message = str(self.publish_message.get())
        also_validate = self.validate.get()

        if not publish_message:
            self.set_error_message('Please Enter a Publish Message!')
            return self.get_result(close=False)

        printable = set(string.printable)
        for x in publish_message:
            if x not in printable:
                self.message.set("<font color='#F05656'>You cannot use %r in your message !</font>" % x)
                self.publish_message.set('')
                return self.get_result(close=False)

        result = self._file.do_publish(publish_message, also_validate)
        self._file.touch()
        self._file._mng.parent.touch()
        return result


class ValidateLastVersionAction(VersioningAction):
    """
    Flag the current version for using it for the next steps
    """
    _file = flow.Parent()

    ICON = 'validate'

    OK = 'Validate'
    PUBLISH = "Publish n Validate"
    DEFAULT_MESSAGE = 'Validate the last available version ?'

    def allow_context(self, context):
        if not super(ValidateLastVersionAction, self).allow_context(context):
            return False
        vs_system = self.get_versioning_system()
        return vs_system.is_versioned(self._file) and not vs_system.get_locker(self._file)[0]

    def get_buttons(self):
        buttons = super(ValidateLastVersionAction, self).get_buttons()
        if self._file.can_publish()[0]:
            self.message.set(self.DEFAULT_MESSAGE + "\nSome works can be published, Do you want to publish it ?")
            return [self.CANCEL, self.OK, self.PUBLISH]
        return buttons

    def run(self, button):
        if button == self.CANCEL:
            return
        vs_system = self.get_versioning_system()

        if button == self.PUBLISH:
            return self._file.do_publish("Publish n Validate", True)
        else:
            try:
                result = self._file.do_validate_last_version()
            except Exception as err:
                self.set_error_message('ERROR: ' + str(err))
                return self.get_result(close=False)
            else:
                self._file.touch()
                self._file._mng.parent.touch()
                return result


class PublishFilesAction(flow.Action):
    publish_message = flow.Param('__ Publish All __')
    on_validate_options = smks_flow.SmksRelative(cached=True).ui(hidden=True)

    CANCEL, OK = "Cancel", "Publish"

    ICON = "rvs_publish"

    def allow_context(self, context):
        return True

    def get_child_relative_oid(self, relation):
        # find on_validate_options from parents
        if relation is PublishFilesAction.on_validate_options:
            relative = None
            try:
                relative = self._mng.parent.on_validate_options
            except AttributeError:
                options_getter = find_attr_in_parents(self, "get_on_validate_options", 2)
                if options_getter:
                    relative = options_getter()
            return relative.oid() if relative else None
        return None

    def needs_dialog(self):
        return True

    def files(self):
        raise NotImplementedError()

    def scenes_to_validate(self):
        scenes = self.files()
        return [
            scene
            for scene in scenes
            if os.path.exists(scene.path()) and (not scene.is_versioned() or scene.can_publish()[0])
        ]

    def get_buttons(self):
        self.message.set("Publish:" + '\n- '.join([''] + [
            "%s: %s" % (scene._mng.parent.name(), scene.name())
            for scene in self.scenes_to_validate()
        ]))
        return [self.CANCEL, self.OK]

    def run(self, button):
        error = False
        message = ''

        logger = logging.getLogger('kabaret.organ.reversion')
        vs_system = self.root().project().versioning_system()

        for scene in self.scenes_to_validate():
            # prevent pipeline trigger
            msg, ok = vs_system.publish(scene, self.publish_message.get(), True)
            if not ok:
                error = True
                message = message + '\n' + msg
            scene.touch()
            scene._mng.parent.touch()
        if error:
            self.message.set("Something went wrong:" + message)
            return self.get_result(close=False)
        return self.get_result()


class PublishAll(smks_flow.SmksAction):
    ICON = 'rvs_publish'

    _parent = flow.Parent()

    publish_message = flow.Param("").ui(
        editor="textarea",
        wrap=True,
        editable=True,
        icon="message",
        label="Comment",
        tooltip="Comment added to your publish"
    )
    extra_message = flow.Computed(computed_value_type=ExtraMessageValue).ui(
        tooltip="Automatic extra comment from pipe", editor="label", format="markdown",
        label="Extra Comment", icon="message"
    )

    status = flow.Param("", PublishTrackedTask)
    validate = flow.BoolParam(False, ValidateValue).ui(
        editor='bool', icon="validate",
        tooltip="Add special flag which make the published version usable in the "
                "following steps"
    )
    on_validate_options = smks_flow.SmksRelative("")

    thumbnail = flow.SessionParam("").ui(hidden=True)
    """can be filled programmatically to update pipe and prod tracker thumbnail"""
    additional_message = flow.SessionParam("").ui(hidden=True)
    """can be filled programmatically to add some additional message in versioning
     and prod tracker"""

    _PUBLISH_BUTTON = 'Publish'
    _CANCEL_BUTTON = 'Cancel'

    CANCEL, OK = _CANCEL_BUTTON, _PUBLISH_BUTTON

    def __init__(self, parent, name):
        super(PublishAll, self).__init__(parent, name)
        self._files_to_publish = []

    def get_child_relative_oid(self, relation):
        # find on_validate_options from parents
        if relation is PublishAll.on_validate_options:
            relative = None
            try:
                relative = self._parent.on_validate_options
            except AttributeError:
                options_getter = find_attr_in_parents(self, "get_on_validate_options", 2)
                if options_getter:
                    relative = options_getter()
            return relative.oid() if relative else None
        return None

    def action_brief(self):
        if self._files_to_publish:
            return "Publish %s and make it/them available" % \
                   ', '.join((os.path.basename(file.path()) for file in self._files_to_publish))
        return "Not available !"

    def update_targets(self):
        from smks_studio.flow.common.file.file import Versionable

        if not self._files_to_publish:
            for child in self._parent._relations:
                if isinstance(child, flow.Child):
                    if issubclass(child.related_type, Versionable):
                        self._files_to_publish.append(getattr(self._parent, child.name))

    def get_additional_publish_message(self):
        """
        some info which can add in a publishing message given the state of the work.
        Can especially be used to give the last sanity check result.
        """
        messages = []
        for file in self._files_to_publish:
            parent = file
            while parent:
                try:
                    message = parent.get_additional_publish_message()
                except (NotImplementedError, AttributeError):
                    message = ""
                if message:
                    messages.append(message)
                    break
                parent = parent._mng.parent
        return "\n\n".join(messages)

    def can_validate_and_why(self):
        """
        :return: a tuple (bool, str) which tell if we can validate the work. First value
        is True if it is possible otherwise False. The second one tell why.
        For example if a sanity check returns some errors, it can return (False, "The sanity check
        failed !")
        """
        can_validates = []
        for file in self._files_to_publish:
            parent = file
            while parent:
                try:
                    can_validate = parent.can_validate_and_why()
                except (NotImplementedError, AttributeError):
                    can_validate = None
                if can_validate is not None:
                    can_validates.append(can_validate)
                    break
                parent = parent._mng.parent
        return all(cv[0] for cv in can_validates), "\n".join(cv[1] for cv in can_validates if cv[1])

    def allow_context(self, context):
        self.thumbnail.set("")
        self.additional_message.set("")

        if not super(PublishAll, self).allow_context(context):
            return False
        self.update_targets()
        return len(self._files_to_publish) > 0

    def needs_dialog(self):
        return True

    def get_buttons(self):
        vs_system = self.root().project().versioning_system()
        messages = []
        can_publish = False

        self.update_targets()
        for file in self._files_to_publish:
            if not vs_system.is_versioned(file):
                can_publish = True
                continue
            ok, message = file.can_publish()
            if not ok:
                messages.append("%s: %s" % (file.path_basename(), message))
            else:
                can_publish = True

        if not can_publish:
            self.set_error_message('Sorry, you cannot publish this.<br/>%s' % '<br/>'.join(messages))
            return [PublishWorkAction.CANCEL]
        else:
            self.set_error_message("")
        self.message.set("Publish:")
        return [PublishWorkAction.CANCEL, PublishWorkAction.OK]

    def get_task(self):
        return self._parent.get_task()

    def apply_status(self):
        task = self._parent.get_task()
        task_status = task.task_tracker.get_tracked_tasks()[0]
        task_status.set(self.status.get())

    def update_prod_tracker(self, message, attachments=None):
        prod_tracker = self.root().project().production_tracker_client()
        # type: smks_studio.flow.common.prod_trackers.kitsu.KitsuClient
        task = self._parent.get_task()

        task_status = task.task_tracker.get_tracked_tasks()[0]
        self.apply_status()
        task_id = task_status.get_prod_tracker_id()

        if not task_id:
            self.logger.debug(
                "Can't find task {} from prod tracker, "
                "skipping status send".format(self.oid())
            )
            return
        prod_tracker.post_task_comment(
            task_id, message, status=task_status.get_status(),
            attachments=attachments
        )

    def run(self, button):
        if button == self.CANCEL:
            return
        self.update_targets()

        result = self.get_result(refresh=True)

        also_validate = self.validate.get()
        message = self.publish_message.get()
        additional_message = self.additional_message.get()
        if additional_message:
            message = "{}\n\n{}".format(message, additional_message)

        try:
            task_info = self._parent.get_additional_publish_message()
        except AttributeError as e:
            print(e)
        else:
            if task_info:
                message = "{}\n\n---\n\n{}".format(message, task_info.replace("\n", "\n> "))

        for file in self._files_to_publish:
            if not file.can_publish()[0]:
                continue
            try:
                sub_result = file.do_publish(message, also_validate, allow_hooks=True)
            except TypeError as e:
                # handle case where allow_hooks is not a valid arguments
                if "argument" not in str(e):
                    raise
                sub_result = file.do_publish(message, also_validate)
            if sub_result:
                for key, value in sub_result.items():
                    if value is not None:
                        result[key] = value
            file.touch()

        attachments = [self.thumbnail.get()]
        self.update_prod_tracker(
            message, attachments if attachments[0] and os.path.isfile(attachments[0]) else []
        )
        return result


class VersionChoice(flow.values.ChoiceValue):
    """
    ChoiceValue which list named versions of a `Versionable`
    override get_versionable to define the file from which we get the versions
    """

    STRICT_CHOICES = False
    ALLOW_NEW_VERSION = True
    _DEFAULT_VALUE = "VALID"

    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(VersionChoice, self).__init__(parent, name)
        self._versions = []
        self._last_update = 0
        self.reset()
        self._dirty = False

    @classmethod
    def get_default_value(cls):
        if cls.ALLOW_NEW_VERSION:
            return "<New Version>"
        if cls._DEFAULT_VALUE == "VALID":
            return "<Valid Version>"
        return "<Last Version>"

    def get_versionable(self):
        """
        Get the versionable object from which we get the versions
        :rtype: Versionable
        """
        raise NotImplementedError()

    def reset(self):
        self.set_default_value(self.get_default_value())
        super(VersionChoice, self).set(self.get_default_value())

    def choices(self):
        """
        get work file versions and return it with an additional option for sending a new version.
        It stores the choices in a cache (because getting versions is slow),
        but if the work file has changed between the last cache and now,
        it will refresh the choices.
        """
        from smks_studio.utils.file import file_modification_date
        scene = self.get_versionable()
        file_date = file_modification_date(scene.path())

        if file_date <= self._last_update:
            return [self.get_default_value()] + self._versions

        if not os.path.exists(scene.path()):
            return [self.get_default_value()] if self.ALLOW_NEW_VERSION else ["!NO VERSION!"]

        versions = scene.get_versions()
        self._dirty = True
        self._versions = versions
        self._last_update = file_date
        return [self.get_default_value()] + self._versions

    def _get_versions(self):
        if not self._versions:
            return self.choices()
        return self._versions

    def set(self, value):
        choices = self._versions
        if not choices or value not in choices:
            self.reset()
        else:
            super(VersionChoice, self).set(value)

    def get_version(self):
        if not self._versions:
            self._get_versions()
        value = self.get()

        if value not in self._versions:
            value = ""

            if not self.ALLOW_NEW_VERSION:
                if self._DEFAULT_VALUE == "VALID":
                    versions = self.get_versionable().get_valid_versions()
                    try:
                        value = versions[-1]
                    except IndexError:
                        raise RuntimeError("There is no VALID version")
                else:
                    versions = self._versions
                    try:
                        value = versions[0]
                    except IndexError:
                        pass

        if '(' in value:
            return value.split('(', 1)[0].strip()
        return value


class Versionable(smks_flow.SmksObject):
    """
    This flow.Object refer to a file which is versionable and use the actual
    VersioningSystem to make backup, to lock the file and get information about
    it such as versions history.
    """

    sum_up = flow.Computed(cached=False).ui(editor='label', label='')

    with flow.group('versioning'):
        add_to_versioning_action = flow.Child(AddToVersioningAction).ui(label="Add to Versioning")
        steal_work = flow.Child(StealWorkAction)
        trash_work = flow.Child(TrashWorkAction).ui(hidden=True)
        open_history = flow.Child(OpenHistoryAction)

        publish = flow.Child(PublishWorkAction)
        validate_last_version = flow.Child(ValidateLastVersionAction)

    with flow.group('Meta-Data'):
        last_modification = flow.Param(0)

    def __init__(self, parent, name):
        super(Versionable, self).__init__(parent, name)

    def __repr__(self):
        return "%s:%s" % (self.__class__.__name__, self.path())

    def versioning_system(self):
        """
        :rtype: smks_studio.flow.common.file.versioning.VersioningSystem
        """
        try:
            return self.root().project().versioning_system()
        except (AttributeError, NotImplementedError):
            return None

    def path(self):
        raise NotImplementedError()

    def is_folder(self):
        """
        :rtype: bool
        """
        raise NotImplementedError()

    def get_history(self):
        return self.open_history.history

    def compute_child_value(self, child_value):
        if child_value is self.sum_up:
            sum_up = ""
            vs_system = self.versioning_system()
            if not os.path.exists(self.path()):
                sum_up = "<font color='#C42'>File not initialized.</font>"
            if vs_system:
                if not vs_system.is_versioned(self):
                    sum_up = "<font color='#C42'>File not reversionned.</font>"
                else:
                    locker, is_you = vs_system.get_locker(self)
                    if locker:
                        if is_you:
                            owner = ("#9CA", "You")
                        else:
                            owner = ("#F85", locker)
                        sum_up = "<font color='%s'>%s lock this file.</font>" % owner
                    else:
                        if self.can_publish()[0]:
                            sum_up = "<font color='#FD9'>Modified.</font>"
                        else:
                            sum_up = "<font color='#9CA'>Available.</font>"
                            if not vs_system.is_validated(self):
                                sum_up += "<br/>\n<font color='#F85'>Last version not validated.</font>"
                            else:
                                sum_up += "<br/>\n<font color='#5F8'> Valid.</font>"
            self.sum_up.set("<h4>%s</h4>" % sum_up)
        else:
            super(Versionable, self).compute_child_value(child_value)

    def can_edit(self):
        return self.root().project().versioning_system().can_edit(self)

    def is_versioned(self):
        try:
            return self.root().project().versioning_system().is_versioned(self)
        except AttributeError:
            return False

    def get_valid_filename(self):
        return self.root().project().versioning_system().get_valid_path(self)

    def add_to_versioning(self):
        self.root().project().versioning_system().add_to_versioning(self)

    def get_versions(self):
        vs_system = self.root().project().versioning_system()
        if not vs_system.is_versioned(self):
            return []
        return vs_system.get_versions(self)

    def compute_new_version(self, default_prefix='V'):
        import re
        versions = self.get_versions()

        if versions:
            matcher = re.compile(r'(\d+)')
            for version in versions:
                try:
                    version_number = int(matcher.findall(version)[0])
                except:
                    continue
                else:
                    return "{0}{1:03d}".format(default_prefix, version_number + 1)
        return "{}001".format(default_prefix)

    def can_publish(self):
        """
        :return: a boolean telling whether the versionable can be publish or not
        and a string telling why
        :rtype: tuple[bool, str]
        """
        vs_system = self.root().project().versioning_system()
        if not vs_system.is_versioned(self):
            return True, ""
        return vs_system.can_publish(self)

    def on_before_publish(self):
        """
        callback which should be called before published, it can be used to store information
        or run sanity checks. If this callback raise an exception (except NotImplementedError),
        the publishing should not be run.

        NOTE: in practice, we use this callback before opening the publish dialog rather
        than just before publishing
        """
        raise NotImplementedError()

    def do_publish(self, publish_message, also_validate=False, trigger_on_validate=True):
        """
        Publish the work (make a public version)
        :return: an action result which define what to do after publishing
        :rtype: dict
        """
        from smks_studio.utils.file import file_modification_date
        self.last_modification.set(file_modification_date(self.path()))

        vs_system = self.root().project().versioning_system()

        if not vs_system.is_versioned(self):
            vs_system.add_to_versioning(self)
            if also_validate:
                revision_name = vs_system.get_head_revision(self)
                vs_system.validate_revision(self, revision_name)
        else:
            vs_system.publish(self, publish_message, also_validate)

        if also_validate and trigger_on_validate:
            return self.trigger_on_validate()
        return dict()

    def lock(self):
        from smks_studio.utils.file import file_modification_date
        self.last_modification.set(file_modification_date(self.path()))
        return self.root().project().versioning_system().lock(self)

    def do_validate_version(self, version):
        vs_system = self.root().project().versioning_system()

        revision_name = vs_system.get_version_revision(self, version)
        if revision_name is None:
            raise ValueError('Could not validate version %r (version not found).' % (version,))
        vs_system.validate_revision(revision_name)
        return self.trigger_on_validate()

    def do_validate_last_version(self):
        vs_system = self.root().project().versioning_system()
        revision_name = vs_system.get_head_revision(self)
        vs_system.validate_revision(self, revision_name)
        return self.trigger_on_validate()

    def do_add_version_to_version(self, new_version, target_version):
        vs_system = self.root().project().versioning_system()

        vs_system.add_version_to_version(self, new_version, target_version)
        if new_version == vs_system.get_valid_version():
            return self.trigger_on_validate()
        return None

    def do_validate(self, revision_name):
        self.root().project().versioning_system().validate_revision(self, revision_name)
        return self.trigger_on_validate()

    def trigger_on_validate(self):
        from smks_studio.utils.file import file_modification_date
        self.last_modification.set(file_modification_date(self.path()))

        refs = self._mng.refs()
        session = self.root().session()
        to_remove = []
        for oid in refs:
            try:
                parent_oid = oid.rsplit('/', 1)[0]
            except:
                to_remove.append(oid)
            else:
                try:
                    session.cmds.Flow.set_value(parent_oid + '/dirty', True)
                except (AttributeError, TypeError, flow.MissingRelationError, flow.MappedNameError) as e:
                    logging.getLogger("kabaret.smks_studio.file").debug(str(e))
        for oid in to_remove:
            class FakeObject:
                @staticmethod
                def oid():
                    return oid

            self._mng.remove_ref(FakeObject)
        try:
            self._mng.parent.on_validate
        except AttributeError:
            on_validate_func = find_attr_in_parents(self._mng.parent, "on_validate")
            if on_validate_func:
                return on_validate_func(self)
            else:
                return None
        else:
            return self._mng.parent.on_validate(self)

    def get_version_path(self, version=None, revision=None, in_repo=True):
        return self.versioning_system().get_path(self, version=version, revision=revision, in_repo=in_repo)

    def get_direct_write_path(self, revision_path=True, in_repo=False):
        if not os.path.exists(self.path()):
            self.add_to_versioning()
        return self.root().project().versioning_system().get_direct_write_path(self,
                                                                               revision_path=revision_path,
                                                                               in_repo=in_repo)

    def get_direct_read_path(self, revision_path=False, in_repo=False, ensure_version=False, version=""):
        vs_system = self.root().project().versioning_system()
        return vs_system.get_direct_read_path(self, revision_path, in_repo, ensure_version, version=version)

    def get_valid_versions(self):
        """
        :return: list of versions matching VALID flag
        """
        vs_system = self.root().project().versioning_system()
        valid_version = vs_system.get_valid_version()
        valid_revision = vs_system.get_version_revision(self, valid_version)

        if not valid_revision:
            return []
        
        return [ver for ver in vs_system.get_revision_versions(self, valid_revision) if ver != valid_version]

    def get_valid_version_entry(self):
        """
        return valid revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        vs_system = self.root().project().versioning_system()
        valid_version = vs_system.get_valid_version()
        valid_revision = vs_system.get_version_revision(self, valid_version)
        return vs_system.get_revision_entry(self, valid_revision)

    def get_version_entry(self, version):
        """
        return revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        vs_system = self.root().project().versioning_system()
        revision = vs_system.get_version_revision(self, version)
        return vs_system.get_revision_entry(self, revision)

    def get_lock_info(self):
        vs_system = self.root().project().versioning_system()
        return vs_system.get_locker(self)

    def is_initialized(self):
        """
        Returns true if the file exists and is initialized
        """
        return os.path.exists(self.path())

    def file_sum_up(self):
        """
        Return a html formatted text describing the file status
        """
        if not os.path.exists(self.path()):
            return "<font color='#C42'>File not initialized.</font>"

        text = ['Available']

        vs_system = self.root().project().versioning_system()
        image = ""

        if vs_system:
            exception = ""
            try:
                is_versioned = vs_system.is_versioned(self)
            except Exception as e:
                is_versioned = False
                exception = " : %s" % e

            if not is_versioned:
                image = resources.get('icons.flow', 'dead_file')
                text[0] = "<font color='#C42'> Not reversioned%s</font>" % exception
            else:
                locker, is_you = vs_system.get_locker(self)
                if locker:
                    if is_you:
                        owner = ("edit", "#9FB", "<b>You are working on</b>")
                    else:
                        owner = ("lock", "#F85", locker)
                    image = resources.get('icons.flow', owner[0])
                    text[0] = "<font color='%s'> %s</font>" % (owner[1], owner[2])
                else:
                    image = resources.get('icons.flow', 'unlock')
                    if self.can_publish()[0]:
                        text[0] = "<font color='#FE7'>Modified.</font>"
                    else:
                        text[0] = "<font color='#9BA'> Available</font>"
                        if not vs_system.is_validated(self):
                            text[0] += "<br/><font color='#F85'> Last version not validated.</font>"
                        else:
                            text[0] += "<br/><font color='#5F8'> Valid.</font>"
        sum_up = '<table><tr>'

        if image:
            sum_up += '<td valign=\"middle\"><img src="%s" height="20"/></td>' % image
        sum_up += "<td valign=\"middle\"> %s</font></td></tr>" % text[0]
        for t in text[1:]:
            sum_up += "<tr><td valign=\"middle\"> %s</font></td></tr>" % t

        sum_up += "</table>"
        return sum_up
