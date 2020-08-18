# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

# lib imports

import os
import time
import getpass
import logging

from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

import reversion3.client
from smks_kabaret.flow import SmksAction

# smks_studio.flow.organ imports
from smks_studio.utils.flow_utils import OnValidateOptions

from smks_studio.flow.organ.organ_procs import utils as reversion_utils
from ..action.edit_action import ExtensionBasedEditAction, TextEditorsAction
from ..browsing.browser import Browser

from .file import File, Folder, PushJobs, PushJob, PushAction
from .versioning import VersioningSystem


class ReversionSystem(VersioningSystem):

    def __init__(self, parent, name):
        super(ReversionSystem, self).__init__(parent, name)
        self._rvs_client = reversion3.client.Client(user=getpass.getuser())
        self.file = ''

    @classmethod
    def is_revision_public(cls, revision_name):
        return reversion3.client.Client.is_revision_public(revision_name)

    def get_client(self, file):
        if isinstance(file, reversion3.client.Client):
            return file

        if file is not self.file:
            self.file = file
            self._rvs_client.set_path(file.path())
        return self._rvs_client

    def is_versioned(self, file):
        rvs = self.get_client(file)
        return rvs.is_reversioned

    def add_to_versioning(self, file):
        import time

        rvs = self.get_client(file)
        if rvs.is_reversioned:
            return
        rvs.add_to_reversion()
        time.sleep(1)  # server acknowledgement

    def get_locker(self, file):
        rvs = self.get_client(file)
        return rvs.get_locker(), rvs.has_lock()

    def can_edit(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the file can be edited.
        If it's not possible, the second value tell why.
        :param file: smks_studio.flow.common.file.file.File object
        """
        rvs = self.get_client(file)
        if not rvs.is_reversioned:
            return True, ''
        locker = rvs.get_locker()
        if not locker:
            return True, ''
        if rvs.has_lock():
            return True, ''
        return False, '%s has the lock' % locker

    def on_edit(self, file):
        """
        callback called when the file is opened, the system can lock the file and/or run a watcher
        """
        pass

    def can_trash_work(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be stolen.
        If it's not possible, the second value tell why.
        :param file: smks_studio.flow.common.file.file.File object
        """
        rvs = self.get_client(file)
        if not rvs.get_locker():
            return False, "No Work to trash"
        if not rvs.has_lock():
            return False, "You do not have the lock"
        return True, ""

    def can_steal(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be stolen.
        If it's not possible, the second value tell why.
        :param file: smks_studio.flow.common.file.file.File object
        """
        rvs = self.get_client(file)
        if not rvs.get_locker():
            return False, "No Work to steal"
        if rvs.has_lock():
            return False, "You already have the lock"
        return True, ""

    def steal(self, file):
        """
        unlock the file and give the lock to the current user
        :param file: smks_studio.flow.common.file.file.File object
        """
        rvs = self.get_client(file)
        return rvs.steal()

    def can_publish(self, file):
        rvs = self.get_client(file)
        if not rvs.get_locker():
            return False, "No Work is publishable"
        if not rvs.has_lock():
            return False, "You don't have the lock"
        return True, ""

    def publish(self, file, message, also_validate):
        import time
        rvs = self.get_client(file)

        if not rvs.is_reversioned:
            rvs.add_to_reversion()
        else:
            msg, ok = rvs.publish(message)
            if not ok:
                raise Exception(msg)

        time.sleep(1.5)  # server acknowledgement
        if also_validate:
            return rvs.validate_version('HEAD')
        return None

    def revision_is_valid(self, file, rev_id):
        rvs = self.get_client(file)
        return rvs.get_version_revision("VALID") == rev_id

    def get_version_revision(self, file, version_id):
        rvs = self.get_client(file)
        return rvs.get_version_revision(version_id)

    def add_version_to_revision(self, file, new_version, revision_name):
        rvs = self.get_client(file)
        msg, ok = rvs.set_version(new_version, revision_name)

        if not ok:
            raise Exception(msg)
        return None

    def trash_work(self, file):
        return self.get_client(file).trash(False)

    def get_versions(self, file):
        '''
        Returns a sorted list of the versions with one letter and trailing number(s).
        '''
        rvs = self.get_client(file)

        try:
            entries = rvs.get_entries(public_only=True, progress=None)
        except reversion3.client.UnreversionedError:
            return []

        versions = []

        def static_versions(_versions):
            return [v for v in _versions if not rvs.is_dynamic_versions(v)]

        for e in entries:
            versions.extend(static_versions(e.vers))

        def v_to_int(_v):
            try:
                return int(_v[1:])
            except:
                return 0

        sortable = [(v_to_int(v), v) for v in versions]
        sortable.sort(reverse=True)
        return [v for i, v in sortable if i is not None]

    def get_history(self, file, **kwargs):
        """
        Return the revisions list
        :return: list of tuple (id: variant, timestamp: int, author: str, message: str, versions: list)
        """
        rvs = self.get_client(file)

        try:
            entries = rvs.get_entries(public_only=True, progress=None)
        except reversion3.client.UnreversionedError:
            return []

        return reversed([
            (entry.name, entry.timestamp, entry.owner, entry.msg, entry.versions)
            for entry in entries
        ])

    @classmethod
    def get_next_version(cls, incremetal_versions, default_prefix='V', forced_prefix=None):
        '''
        Returns the next version following the given ones.
        (incremetal_versions must be ordered like the return value of get_versions())
        '''
        if not incremetal_versions:
            return default_prefix + '1'
        prefix = forced_prefix or incremetal_versions[0][0]
        last = 0
        for v in incremetal_versions:
            try:
                last = int(v[1:])
            except (ValueError, TypeError):
                pass
            else:
                break
        return '%s%s' % (prefix, last + 1)

    def get_path(self, file, version=None, revision=None, in_repo=False):
        path = file.path()
        dir, name = os.path.split(path)

        if version is not None:
            path = os.path.join(dir, '%s=%s' % (version, name))
        elif revision is not None:
            path = os.path.join(dir, '.rvs', name, 'revisions', revision, name)

        if in_repo:
            repo_root, repo_path = self.root().project().get_repo_path(path)
            return os.path.join(repo_root, repo_path)
        return path


class AddVersionAction(SmksAction):
    ICON = 'add'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    new_versions = flow.Param('')

    _USE_FIELD_BUTTON = 'Use "New Versions" field'
    _NOTHING_BUTTON = 'Ok :/'

    def _get_addable_user_versions(self):
        versions = self._entry.versions.get()
        return [v for v in self._history._file.get_user_version_names() if v not in versions]

    def get_buttons(self):
        if not self._history._file.is_revision_public(self._entry._revision.get()):
            self.message.set('You can\'t add a version to a private revision.')
            return [self._NOTHING_BUTTON]
        else:
            self.message.set(
                'Enter the names of the versions to add here (separated with space) or click a version name to add it.')
            return [self._USE_FIELD_BUTTON] + self._get_addable_user_versions()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._NOTHING_BUTTON:
            return

        if button == self._USE_FIELD_BUTTON:
            versions = [v.strip() for v in self.new_versions.get().split()]
        else:
            versions = [button]

        self.message.set('Adding %i version(s).' % (len(versions),))
        revision_name = self._entry._revision.get()
        rvs = self._history._file.get_client()
        errors = []
        for v in versions:
            msg, ok = rvs.set_version(v, revision_name)
            if not ok:
                errors.append(msg)
                self.message.set('ERROR: ' + '\n'.join(errors))
        if not errors:
            self.message.set('Versions %r added.' % (versions,))

        self._history._file.history.touch()


class RemoveVersionAction(SmksAction):
    ICON = 'delete'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    _NOTHING_BUTTON = 'Ok :/'

    def get_buttons(self):
        versions = self._history._file.filter_user_version_names(self._entry.versions.get())
        if versions:
            self.message.set('Click the Version to remove')
            return versions
        else:
            self.message.set('No version to remove here.')
            return [self._NOTHING_BUTTON]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._NOTHING_BUTTON:
            return

        version = button
        rvs = self._history._file.get_client()
        msg, ok = rvs.remove_version(version)
        if not ok:
            self.message.set('Error: ' + msg)
        else:
            self.message.set('Version %r removed.' % (version,))

        self._history._file.history.touch()


class ReversionFile(File):
    _parent = flow.Parent()

    local_mode = flow.Param(File.local_mode.get_default_value(), File.local_mode.related_type) \
        .ui(editable=False, editor="bool", hidden=True)

    # with flow.group("Local Mode"):
    #     push_jobs = flow.Child(PushAndPublishJobs).ui(hidden=True)

    with flow.group('utils'):
        dependencies = flow.Child(File.dependencies.related_type)

    # _push_and_publish = flow.Child(PushAndPublishAction)

    def object_from_path(self, path):
        basename = os.path.basename(path)
        basename = basename.split('=')[-1]
        if basename == self.path_basename():
            return self
        return None
        
    def summary(self):
        sum_up = super(ReversionFile, self).summary()
        jobs_summary = self.pull_jobs.summary()
        if jobs_summary:
            sum_up += "<br/>\n\t" + jobs_summary
        jobs_summary = self.push_jobs.summary()
        if jobs_summary:
            sum_up += "<br/>\n\t" + jobs_summary
        return sum_up


class ReversionFolder(Folder):
    ICON = 'folder'

    _parent = flow.Parent()

    def get_version_folder(self, version, revision=None, in_repo=False):
        '''
        Overridden to use same path as get_version_path()
        '''
        return self.versioning_system().get_path(self, version=version, revision=revision, in_repo=in_repo)

    def get_valid_dirname(self):
        return self.get_valid_filename()

    def get_valid_filename(self):
        d, b = os.path.split(self.dirname.get())
        return os.path.join(d, 'VALID=' + b)

    def object_from_path(self, path):
        path = path.split('=')[-1]
        if self.path_basename() in path:
            return self
        return None
