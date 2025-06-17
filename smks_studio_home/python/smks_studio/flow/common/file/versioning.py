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

from kabaret import flow, flow as flow
from kabaret.app import resources
from six import string_types as basestring

from smks_kabaret import flow as smks_flow
from smks_kabaret.flow.user import UserType
from smks_kabaret.utils import find_attr_in_parents

from smks_studio.utils.file import file_modification_date
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.task.status import PublishTrackedTask
from ..action.edit_action import ExploreEditAction, ExtensionBasedEditAction
_TestFile = None
PROD_READY = "PROD_READY"
PROD_READY_SHORT_NAME = "PREADY"
HERO = "HERO"
WORK = "WORK"
VERSION_PREFIX = "V"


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
            result.append("publish: %s" % str(vs_system.get_version_revision(file, vs_system.get_prod_ready_version())))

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

    def publish(self, file, message, make_prod_ready, version_name=""):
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

    def make_revision_prod_ready(self, file, rev_id):
        """
        flag the given revision as prod ready version
        :type file: smks_studio.flow.common.file.versioning.Versionable
        :return: Action.get_result() to indicate the next action if there's one
        """
        self.add_version_to_revision(file, self.get_prod_ready_version(), rev_id)

    def get_hero_version(self):
        """
        return the hero version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return HERO

    def get_work_version(self):
        """
        returns the work version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return WORK

    def get_prod_ready_version(self):
        """
        returns the prod ready version id
        :param file: smks_studio.flow.common.file.file.File object
        """
        return PROD_READY_SHORT_NAME

    def revision_is_prod_ready(self, file, rev_id):
        """
        return True if the revision is prod ready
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

    def get_next_version(self, file, default_prefix=VERSION_PREFIX):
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
        :param ensure_version: In current supa systems, read version is named {versioning.PROD_READY}, if ensure_version
        is True, ensure to get {versioning.PROD_READY} version and if not exists it raise an error, otherwise it
        returns the last available version
        :param str version: get the path for the specified version, if empty or None,
        will get the prod ready version by default
        """
        version = version or self.get_prod_ready_version()
        if revision_path:
            path = self.get_path(file, revision=self.get_version_revision(file, version), in_repo=in_repo)
        else:
            path = self.get_path(file, version=version, in_repo=in_repo)
        if not path or not os.path.exists(path):
            if ensure_version:
                raise RuntimeError("Cannot find any \"{}\" version of {}".format(version, file))
            path = self.get_path(file, version=self.get_hero_version(), in_repo=in_repo)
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

    def get_prod_ready_path(self, file, in_repo=False):
        return self.get_path(file, version=self.get_prod_ready_version(), in_repo=in_repo)

    def is_prod_ready(self, file):
        hero_revision = self.get_version_revision(file, self.get_hero_version())
        return self.revision_is_prod_ready(file, hero_revision)

    def make_version_prod_ready(self, file, version):
        revision_name = self.get_version_revision(file, version)
        if revision_name is None:
            raise ValueError(f"Could not make version {version} prod ready (version not found).")
        return self.make_revision_prod_ready(file, revision_name)

    def get_hero_revision(self, file):
        '''
        Returns last revision
        '''
        return self.get_version_revision(file, self.get_hero_version())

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
                    text[0] = "<font color='#5F8'> Published</font>"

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


class MakeVersionProdReadyAction(smks_flow.SmksAction):
    ICON = 'validate'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    REMAKE, OK = "Remake prod ready", "Make prod ready"
    DEFAULT_MESSAGE = 'This will make this revision used by all dependencies.'

    def get_buttons(self):
        vs_system = self.root().project().versioning_system()

        if vs_system.get_prod_ready_version() in self._entry.versions.get():
            self.message.set('This revision is already prod ready.')
            return [self.CANCEL, self.REMAKE]

        return super(MakeVersionProdReadyAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        vs_system = self.root().project().versioning_system()

        vs_system.make_revision_prod_ready(self._history.get_file(), self._entry._id)

        self._history.get_file().touch()  # update parent summary
        self._history.touch()
        return self.get_result(refresh=True)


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
        return self.get_result(goto=file.oid(), refresh=True)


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

    make_version_prod_ready_action = flow.Child(MakeVersionProdReadyAction).ui(label="Make version prod ready")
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
        return vs_system.get_path(self._history.get_file(), revision=self._id)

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

    def get_prod_ready_version_history_entry(self):
        """
        Gets the prod_ready VersionHistoryEntry
        If no prod_ready version, returns None
        :return: prod_ready version history entry or None
        :rtype: VersionHistoryEntry or None
        """
        for i in self.mapped_items():
            versions = i.versions.get()
            if PROD_READY_SHORT_NAME in versions:
                return i

    def refresh_cache(self):
        if not self._vs_system.is_versioned(self._file):
            return

        rows = self._vs_system.get_history(self._file, with_revisions=self._show_revisions)
        self._entries = dict()

        for index, row in enumerate(rows):
            entry_name = 'H_%04d' % index
            self._entries[entry_name] = row

        for child in self._mng.children.values():
            if isinstance(child, self.mapped_type()):
                self._configure_child(child)

    def ensure_cache_is_updated(self):
        # worked with caches, but we do not need anymore since Versa give History faster
        if not self._entries:
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entries

    def mapped_names(self, page_num=0, page_size=None):
        self.refresh_cache()
        return self._entries.keys()

    def _configure_child(self, child):
        entry = self._entries[child.name()]
        child.set_id(entry[0])
        child.timestamp.set(entry[1])
        child.owner.set(entry[2])
        child.message.set(entry[3])
        child.versions.set(entry[4])

    def get_mapped(self, name):
        self.ensure_cache_is_updated()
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
        if PROD_READY in vers:
            style['icon'] = 'rvs_valid'
        elif WORK in vers:
            style['icon'] = 'rvs_work'
        elif self._vs_system.is_unnamed_version(item._id):
            style['icon'] = 'rvs_unnamed_ver'
        else:
            style['icon'] = 'rvs_ver'

    def rows(self):
        self.refresh_cache()
        return super().rows()

    def get_file(self):
        return self._file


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
    _file = flow.Parent()  # type: Versionable

    DEFAULT_MESSAGE = 'This file is not under versioning\nAdd it ?'
    CANCEL, OK = 'Cancel', 'Add to versioning'

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType

        if self._file.is_versioned(ask_versioning=False):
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

    _file = flow.Parent()  # type: Versionable

    OK = "Let it be mine !!"

    def allow_context(self, context):
        if not super(StealWorkAction, self).allow_context(context):
            return False

        if not self._file.is_versioned(ask_versioning=False):
            return False

        locker, is_you = self._file.get_locker(ask_versioning=False)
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

        self._file.locked_by.set(self.root().session().cmds.Flow.current_user()["account_name"])
        self._file.touch()
        self._file._mng.parent.touch()
        return self.get_result(refresh=True)


class TrashWorkAction(VersioningAction):
    """
    Trash the work done since the last published version
    """
    ICON = ('icons.gui', 'opened_garbage')

    SHOW_IN_PARENT_INLINE = False

    _file = flow.Parent()  # type: Versionable

    DEFAULT_MESSAGE = "You're going to trash your current work. \nAre you sure to this ?"
    CANCEL, OK = 'Cancel', 'Yes, I am!'

    def allow_context(self, context):
        if not super(TrashWorkAction, self).allow_context(context):
            return False

        if not self._file.is_versioned(ask_versioning=False):
            return False

        return self._file.can_trash_work(ask_versioning=False)[0]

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
        self._file.last_modification.set(file_modification_date(self._file.path()))
        self._file.locked_by.set("")
        self._file.touch()
        self._file._mng.parent.touch()
        return self.get_result(refresh=True)


class OpenHistoryAction(VersioningAction):
    ICON = "time"

    _file = flow.Parent()  # type: Versionable
    history = flow.Child(FileHistory).ui(expanded=True)

    OK = "Close"

    def allow_context(self, context):
        if not super(OpenHistoryAction, self).allow_context(context):
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def run(self, button):
        return self.get_result()


class MakeProdReadyValue(flow.values.BoolValue):
    _publish_action = flow.Parent()  # type: PublishWorkAction

    def _fill_ui(self, ui):
        try:
            can_make_prod_ready, why = self._publish_action.can_make_prod_ready_and_why()
        except (NotImplementedError, AttributeError):
            can_make_prod_ready, why = True, ""
        ui["editable"] = ui.get("editable", True) and can_make_prod_ready
        if not can_make_prod_ready:
            ui["tooltip"] = "{}<br/>" \
                            "<font color=\"red\">{}</font>".format(ui.get("tooltip", ""), why)

    def get(self):
        try:
            can_make_prod_ready, why = self._publish_action.can_make_prod_ready_and_why()
        except (NotImplementedError, AttributeError):
            can_make_prod_ready, why = True, ""
        if not can_make_prod_ready:
            return False
        return super(MakeProdReadyValue, self).get()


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


class MakeLastVersionProdReadyAction(VersioningAction):
    """
    Flag the current version for using it for the next steps
    """
    _file = flow.Parent()  # type: Versionable

    ICON = 'validate'

    OK = 'Make Prod Ready'
    PUBLISH = "Publish and make Prod Ready"
    DEFAULT_MESSAGE = 'Make the last available version Prod Ready?'

    def allow_context(self, context):
        if not super(MakeLastVersionProdReadyAction, self).allow_context(context):
            return False

        return self._file.is_versioned(ask_versioning=False) and not self._file.is_versioned(ask_versioning=False)

    def get_buttons(self):
        buttons = super(MakeLastVersionProdReadyAction, self).get_buttons()
        if self._file.can_publish()[0]:
            self.message.set(self.DEFAULT_MESSAGE + "\nSome works can be published, Do you want to publish it ?")
            return [self.CANCEL, self.OK, self.PUBLISH]
        return buttons

    def run(self, button):
        if button == self.CANCEL:
            return

        if button == self.PUBLISH:
            return self._file.do_publish("Publish and make Prod Ready", True)
        else:
            try:
                result = self._file.make_last_version_prod_ready()
            except Exception as err:
                self.set_error_message('ERROR: ' + str(err))
                return self.get_result(close=False)
            else:
                self._file.touch()
                self._file._mng.parent.touch()
                return result


class MakeLastVersionProdReadyNoDialogAction(MakeLastVersionProdReadyAction):
    """
    Override of the ValidateLastVersionAction to permit to select multiple products and validate them in one action
    """

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if self._parent.can_publish()[0]:
            self._parent.do_publish("Publish from prod ready", True)
        else:
            self._parent.make_last_version_prod_ready()
        self._parent.touch()


class PublishFilesAction(flow.Action):
    publish_message = flow.Param('__ Publish All __')
    on_prod_ready_options = smks_flow.SmksRelative(cached=True).ui(hidden=True)

    CANCEL, OK = "Cancel", "Publish"

    ICON = "rvs_publish"

    def allow_context(self, context):
        return True

    def get_child_relative_oid(self, relation):
        # find on_prod_ready_options from parents
        if relation is PublishFilesAction.on_prod_ready_options:
            relative = None
            try:
                relative = self._mng.parent.on_prod_ready_options
            except AttributeError:
                options_getter = find_attr_in_parents(self, "get_on_prod_ready_options", 2)
                if options_getter:
                    relative = options_getter()
            return relative.oid() if relative else None
        return None

    def needs_dialog(self):
        return True

    def files(self):
        raise NotImplementedError()

    def scenes_to_make_prod_ready(self):
        scenes = self.files()
        return [
            scene
            for scene in scenes
            if os.path.exists(scene.path()) and (not scene.is_versioned() or scene.can_publish()[0])
        ]

    def get_buttons(self):
        self.message.set("Publish:" + '\n- '.join([''] + [
            "%s: %s" % (scene._mng.parent.name(), scene.name())
            for scene in self.scenes_to_make_prod_ready()
        ]))
        return [self.CANCEL, self.OK]

    def run(self, button):
        error = False
        message = ''

        logger = logging.getLogger('kabaret.smks_studio.reversion')
        vs_system = self.root().project().versioning_system()

        for scene in self.scenes_to_make_prod_ready():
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


class PublishFileAction(smks_flow.SmksAction):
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
    make_prod_ready = flow.BoolParam(False).ui(icon="validate")

    on_prod_ready_options = smks_flow.SmksRelative("")

    thumbnail = flow.SessionParam("").ui(hidden=True)
    """can be filled programmatically to update pipe and prod tracker thumbnail"""
    additional_message = flow.SessionParam("").ui(hidden=True)
    """can be filled programmatically to add some additional message in versioning
     and prod tracker"""

    _PUBLISH_BUTTON = "Publish"
    _CANCEL_BUTTON = "Cancel"

    CANCEL, OK = _CANCEL_BUTTON, _PUBLISH_BUTTON

    def __init__(self, parent, name):
        super(PublishFileAction, self).__init__(parent, name)

    def get_child_relative_oid(self, relation):
        # find on_prod_ready_options from parents
        if relation is PublishFileAction.on_prod_ready_options:
            relative = None
            try:
                relative = self.get_file_object().on_prod_ready_options
            except AttributeError:
                options_getter = find_attr_in_parents(self, "get_on_prod_ready_options", 2)
                if options_getter:
                    relative = options_getter()
            return relative.oid() if relative else None
        return None

    def action_brief(self):
        return f"Publish {os.path.basename(self.get_file_object().path())} and make it/them available"

    def get_additional_publish_message(self):
        """
        some info which can add in a publishing message given the state of the work.
        Can especially be used to give the last sanity check result.
        """
        try:
            message = self.get_file_object().get_additional_publish_message()
        except (NotImplementedError, AttributeError):
            message = ""
        return message

    def can_make_prod_ready_and_why(self):
        """
        :return: a tuple (bool, str) which tell if we can make the work prod ready. First value
        is True if it is possible otherwise False. The second one tell why.
        For example if a sanity check returns some errors, it can return (False, "The sanity check
        failed !")
        """
        try:
            can_make_prod_ready_and_why = self.get_file_object().can_make_prod_ready_and_why()
        except (NotImplementedError, AttributeError) as e:
            can_make_prod_ready_and_why = False, str(e)

        return can_make_prod_ready_and_why

    def allow_context(self, context):
        self.thumbnail.set("")
        self.additional_message.set("")

        if not super(PublishFileAction, self).allow_context(context):
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        vs_system = self.root().project().versioning_system()
        messages = []
        can_publish = False
        file = self.get_file_object()
        if not vs_system.is_versioned(file):
            can_publish = True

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
        return self.get_file_object().get_task()

    def run(self, button):
        if button == self.CANCEL:
            return

        result = self.get_result(refresh=True)

        message = self.publish_message.get()
        additional_message = self.additional_message.get()
        if additional_message:
            message = "{}\n\n{}".format(message, additional_message)
        file = self.get_file_object()
        try:
            task_info = file.get_additional_publish_message()
        except AttributeError as e:
            print(e)
        else:
            if task_info:
                message = "{}\n\n---\n\n{}".format(message, task_info.replace("\n", "\n> "))

        if file.can_publish()[0]:

            try:
                sub_result = file.do_publish(
                    publish_message=message,
                    make_prod_ready=self.make_prod_ready.get(),
                    trigger_on_prod_ready=False,
                    allow_hooks=True)
            except TypeError as e:
                # handle case where allow_hooks is not a valid arguments
                if "argument" not in str(e):
                    raise
                sub_result = file.do_publish(
                    publish_message=message,
                    make_prod_ready=self.make_prod_ready.get(),
                    trigger_on_prod_ready=False
                )
            if sub_result:
                for key, value in sub_result.items():
                    if value is not None:
                        result[key] = value
        file.touch()

        return result

    def get_file_object(self):
        return self._parent


class PublishWorkAction(PublishFileAction):
    _work = flow.Parent()
    make_prod_ready = flow.BoolParam(False, MakeProdReadyValue).ui(hidden=True)
    generate_products = flow.BoolParam(False).ui(icon="gears").watched()
    make_products_prod_ready = flow.BoolParam(False).ui(
        editor='bool', icon="validate",
        tooltip="Makes generated products prod ready automatically (generate products needs to be checked)"
    )
    status = flow.Param("", PublishTrackedTask)

    def apply_status(self, comment="", attachments=None):
        task = self._parent.get_task()
        task_status = task.task_tracker.get_tracked_tasks()[0]
        task_status.publish_status(self.status.get(), comment=comment, attachments=None)

    def run(self, button):
        if button == self.CANCEL:
            return

        generate_products = self.generate_products.get()

        result = self.get_result(refresh=True)

        message = self.publish_message.get()
        additional_message = self.additional_message.get()
        make_products_prod_ready = self.make_products_prod_ready.get()

        if additional_message:
            message = "{}\n\n{}".format(message, additional_message)

        file = self.get_file_object()
        try:
            task_info = file.get_additional_publish_message()
        except AttributeError as e:
            print(e)
        else:
            if task_info:
                message = "{}\n\n---\n\n{}".format(message, task_info.replace("\n", "\n> "))

        if file.can_publish()[0]:

            try:
                sub_result = file.do_publish(
                    publish_message=message,
                    make_prod_ready=False,
                    trigger_on_prod_ready=generate_products,
                    trigger_makes_prod_ready=make_products_prod_ready,
                    allow_hooks=True)
            except TypeError as e:
                # handle case where allow_hooks is not a valid arguments
                if "argument" not in str(e):
                    raise
                sub_result = file.do_publish(
                    publish_message=message,
                    make_prod_ready=False,
                    trigger_on_prod_ready=generate_products,
                    trigger_makes_prod_ready=make_products_prod_ready
                )

            if sub_result:
                for key, value in sub_result.items():
                    if value is not None:
                        result[key] = value
            if generate_products:
                last_version = self._work.file.get_versions()[-1]
                self._work.products_generated_from.set(last_version)
        file.touch()

        attachments = [self.thumbnail.get()]
        self.apply_status(
            message, attachments if attachments[0] and os.path.isfile(attachments[0]) else []
        )
        return result

    def get_file_object(self):
        return self._parent.file


class VersionChoice(flow.values.ChoiceValue):
    """
    ChoiceValue which list named versions of a `Versionable`
    override get_versionable to define the file from which we get the versions
    """

    STRICT_CHOICES = False
    ALLOW_NEW_VERSION = True
    _DEFAULT_VALUE = PROD_READY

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
        if cls._DEFAULT_VALUE == PROD_READY:
            return "<Prod Ready Version>"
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
                if self._DEFAULT_VALUE == PROD_READY:
                    versions = self.get_versionable().get_prod_ready_versions()
                    try:
                        value = versions[-1]
                    except IndexError:
                        raise RuntimeError(f"There is no {PROD_READY} version")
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
    _task = flow.Parent(3)
    sum_up = flow.Computed(cached=False).ui(editor="label", label="")

    with flow.group('versioning'):
        add_to_versioning_action = flow.Child(AddToVersioningAction).ui(label="Add to Versioning", hidden=True)
        steal_work = flow.Child(StealWorkAction).ui(hidden=True)
        trash_work = flow.Child(TrashWorkAction).ui(hidden=True)
        open_history = flow.Child(OpenHistoryAction).ui(hidden=True)
        publish = flow.Child(PublishFileAction).ui(hidden=True)
        make_last_version_prod_ready_action = flow.Child(MakeLastVersionProdReadyNoDialogAction).ui(hidden=True)

    with flow.group('Meta-Data'):
        last_modification = flow.Param(0).ui(editable=False)
        last_publish = flow.Param(0).ui(editable=False)
        last_version = flow.Param("").ui(editable=False)
        prod_ready_version = flow.Param("").ui(editable=False)
        locked_by = flow.Param("").ui(editable=False)
        last_version_message = flow.Param("").ui(editable=False)
        prod_ready_message = flow.Param("").ui(editable=False)
        versions = flow.Param([]).ui(editable=False)

    def __init__(self, parent, name):
        super(Versionable, self).__init__(parent, name)
        if not self.versions.get():
            self.versions.set(self.get_versions())

    def __repr__(self):
        return f"{self.__class__.__name__}:{self.path()}"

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
            if not os.path.exists(self.path()):
                sum_up = "<font color='#C42'>File not initialized.</font>"
            if not self.is_versioned(ask_versioning=False):
                sum_up = "<font color='#C42'>File not versioned.</font>"
            else:
                locker, is_you = self.get_locker(ask_versioning=False)
                if locker:
                    if is_you:
                        owner = ("#9CA", "You")
                    else:
                        owner = ("#F85", locker)
                    sum_up = f"<font color='{owner[0]}'>{owner[1]} lock this file.</font>"
                else:
                    if self.can_publish(ask_versioning=False)[0]:
                        sum_up = "<font color='#FD9'>Modified.</font>"
                    else:
                        sum_up = "<font color='#9CA'>Published.</font>"

            self.sum_up.set(f"<h4>{sum_up}</h4>")
        else:
            super(Versionable, self).compute_child_value(child_value)

    def can_edit(self):
        return self.root().project().versioning_system().can_edit(self)

    def is_locked(self, ask_versioning=True):
        """
        Checks if file is locked by a user different than current user
        Args:
            ask_versioning:
                If True, sends a request to the versioning system,
                else, will check the locked_by param
                (setting to False is quicker but less robust, usefull for ui display for example)

        Returns:
            (bool): True if the file is locked, else False
        """
        if ask_versioning:
            return self.get_locker(ask_versioning)[0]
        else:
            return bool(self.locked_by.get())

    def get_locker(self, ask_versioning=True):
        """
        Return a tuple (locker login: str, can edit: bool) telling who is the current locker and if the current user
        can edit
        Args:
            ask_versioning (bool):
                If True, sends a request to the versioning system,
                else, will check the locked_by param
                (setting to False is quicker but less robust, usefull for ui display for example)

        Returns:
            (str, bool): username locking the file, is the current user the one locking
        """
        if ask_versioning:
            return self.versioning_system().get_locker(self)
        else:
            return (self.locked_by.get(),
                    self.locked_by.get() == self.root().session().cmds.Flow.current_user()["account_name"])

    def is_versioned(self, ask_versioning=True):
        """
        Checks if the current file is versioned
        Args:
            ask_versioning:
                If True, sends a request to the versioning system,
                else, will check the last_publish param
                (setting to False is quicker but less robust, usefull for ui display for example)

        Returns:
            (bool): is the file versioned
        """
        if ask_versioning:
            try:
                return self.root().project().versioning_system().is_versioned(self)
            except AttributeError:
                return False
        else:
            return bool(self.last_publish.get())

    def can_trash_work(self, ask_versioning=True):
        if ask_versioning:
            vs_system = self.versioning_system()
            return vs_system.can_trash_work(self)
        else:
            if self.locked_by.get() != self.root().session().cmds.Flow.current_user()["account_name"]:
                return False, "The file is locked"
            else:
                return True, ""

    def get_prod_ready_file_name(self):
        return self.root().project().versioning_system().get_prod_ready_path(self)

    def add_to_versioning(self):
        self.root().project().versioning_system().add_to_versioning(self)

    def get_versions(self, ask_versioning=True):
        if ask_versioning:
            vs_system = self.root().project().versioning_system()
            if not vs_system.is_versioned(self):
                return []
            return vs_system.get_versions(self)
        else:
            return self.versions.get()

    def compute_new_version(self, default_prefix=VERSION_PREFIX):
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

    def can_publish(self, ask_versioning=True):
        """
        Args:
            ask_versioning:
                If True, sends a request to the versioning system,
                else, will compare last version and last modification date
                (setting to False is quicker but less robust, usefull for ui display for example)

        Returns:
             (bool, str): a boolean telling whether the versionable can be published or not, and a message telling why
        """
        if ask_versioning:
            vs_system = self.root().project().versioning_system()
            if not vs_system.is_versioned(self):
                return True, ""
            return vs_system.can_publish(self)
        else:
            if self.last_modification.get() - self.last_publish.get() > 0:
                return True, ""
            else:
                return False, "No Work Available"

    def on_before_publish(self):
        """
        callback which should be called before published, it can be used to store information
        or run sanity checks. If this callback raise an exception (except NotImplementedError),
        the publishing should not be run.

        NOTE: in practice, we use this callback before opening the publish dialog rather
        than just before publishing
        """
        raise NotImplementedError()

    def do_publish(
            self,
            publish_message,
            make_prod_ready=False,
            trigger_on_prod_ready=True,
            trigger_makes_prod_ready=False
    ):
        """
        Publish the work (make a public version)
        :return: an action result which define what to do after publishing
        :rtype: dict
        """
        from smks_studio.utils.file import file_modification_date
        last_modification = file_modification_date(self.path())
        self.last_modification.set(last_modification)
        self.last_publish.set(last_modification)

        vs_system = self.root().project().versioning_system()

        if not vs_system.is_versioned(self):
            vs_system.add_to_versioning(self)
            if make_prod_ready:
                revision_name = vs_system.get_hero_revision(self)
                vs_system.make_revision_prod_ready(self, revision_name)

        else:
            vs_system.publish(self, publish_message, make_prod_ready)

        versions = self.get_versions()
        last_version = versions[0]
        self.last_version.set(last_version)
        self.last_version_message.set(publish_message)
        self.versions.set(versions)
        self.locked_by.set("")
        if make_prod_ready:
            self.prod_ready_version.set(last_version)
            self.prod_ready_message.set(publish_message)

        if trigger_on_prod_ready:
            return self.trigger_on_prod_ready(
                make_prod_ready=trigger_makes_prod_ready
            )

        return dict()

    def lock(self):
        from smks_studio.utils.file import file_modification_date
        self.last_modification.set(file_modification_date(self.path()))
        self.locked_by.set(self.root().session().cmds.Flow.current_user()["account_name"])
        return self.root().project().versioning_system().lock(self)

    def make_version_prod_ready(self, version):
        vs_system = self.root().project().versioning_system()

        revision_name = vs_system.get_version_revision(self, version)
        if revision_name is None:
            raise ValueError(f"Could not make version {version} prod ready (version not found).")
        vs_system.make_revision_prod_ready(revision_name)
        version_entry = self.get_version_entry(version)
        message = version_entry[3]
        self.prod_ready_message.set(message)
        return self.trigger_on_prod_ready()

    def make_last_version_prod_ready(self):
        vs_system = self.root().project().versioning_system()
        revision_name = vs_system.get_hero_revision(self)
        self.make_version_prod_ready(revision_name)
        return self.trigger_on_prod_ready()

    def trigger_on_prod_ready(self, make_prod_ready=False):
        from smks_studio.utils.file import file_modification_date
        self.last_modification.set(file_modification_date(self.path()))
        on_prod_ready_params = {"make_prod_ready": make_prod_ready}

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
            self._mng.parent.on_prod_ready
        except AttributeError:
            on_prod_ready_func = find_attr_in_parents(self._mng.parent, "on_prod_ready")
            if on_prod_ready_func:
                return on_prod_ready_func(self, on_prod_ready_params)
            else:
                return None
        else:
            return self._mng.parent.on_prod_ready(self, on_prod_ready_params)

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

    def get_prod_ready_versions(self):
        """
        :return: list of versions matching PROD_READY flag
        """
        vs_system = self.root().project().versioning_system()
        prod_ready_version = vs_system.get_prod_ready_version()
        prod_ready_revision = vs_system.get_version_revision(self, prod_ready_version)

        if not prod_ready_revision:
            return []
        
        return [ver for ver in vs_system.get_revision_versions(self, prod_ready_revision) if ver != prod_ready_version]

    def get_prod_ready_version_entry(self):
        """
        return prod ready revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        vs_system = self.root().project().versioning_system()
        prod_ready_version = vs_system.get_prod_ready_version()
        prod_ready_revision = vs_system.get_version_revision(self, prod_ready_version)
        return vs_system.get_revision_entry(self, prod_ready_revision)

    def get_version_entry(self, version):
        """
        Gets revision info
        Args:
            version (str): version name

        Returns:
            (int, int, str, str, list[str]): id, timestamp, author, message, versions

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

        text = ["Available"]

        locked_by = self.locked_by.get()
        if locked_by:
            if locked_by == self.root().session().cmds.Flow.current_user()["account_name"]:
                owner = ("edit", "#9FB", "<b>You are working on</b>")
            else:
                owner = ("lock", "#F85", locked_by)
            image = resources.get("icons.flow", owner[0])
            text[0] = f"<font color='{owner[1]}'> {owner[2]}</font>"
        else:
            image = resources.get("icons.flow", "unlock")
            if self.can_publish(ask_versioning=False)[0]:
                text[0] = "<font color='#FE7'>Modified.</font>"
            else:
                text[0] = "<font color='#5F8'> Published</font>"

        sum_up = "<table><tr>"

        if image:
            sum_up += f"<td valign=\'middle\'><img src='{image}' height='20'/></td>"
        sum_up += f"<td valign=\"middle\"> {text[0]}</font></td></tr>"
        for t in text[1:]:
            sum_up += f"<tr><td valign=\"middle\"> {t}</font></td></tr>"

        sum_up += "</table>"
        return sum_up

    def get_task(self):
        return self._task



