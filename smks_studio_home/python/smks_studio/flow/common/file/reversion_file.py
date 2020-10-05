# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

# lib imports

import os
import time
import getpass

import kabaret.flow as flow

import reversion3.client
from smks_kabaret.flow import SmksAction

# smks_studio.flow.organ imports
from .versioning import VersioningSystem


LINUX_PATH_MAP = {
    "X:": '/data/SMKS_DEV',
    "P:": '/data/SMKS_SITE/WORKING'
}


class CreateMountScriptAction(flow.Action):
    _rvs_admin = flow.Parent()

    CANCEL, OK = 'Cancel', 'Ok'

    def get_buttons(self):
        sp = self.script_path()
        if os.path.exists(sp):
            self.message.set('This will overwrite the existing script !')
        else:
            self.message.set('This will create the mount script.')
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return True

    def script_path(self):
        rvs = self._rvs_admin
        return os.path.join(os.path.dirname(rvs.get_repo_path(False)), 'rvs_mount.sh')

    def create_linux_script(self):
        import io

        rvs = self._rvs_admin
        script_content = rvs.get_mount_command()
        script_path = self.script_path()
        try:
            os.makedirs(os.path.dirname(script_path))
        except OSError:
            pass
        with io.open(script_path, 'w', newline='\n') as fh:
            fh.write(script_content)

    def run(self, button):
        if button is self.CANCEL:
            return
        self.create_linux_script()


class ReversionSystem(VersioningSystem):

    create_mount_script = flow.Child(CreateMountScriptAction)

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

    def is_up(self):
        work_path = self.get_work_path(linux=False)
        return os.path.exists(os.path.join(work_path, '[REVERSION_ROOT]'))

    def get_smks_studio_path(self, linux):
        import smks_studio
        path = os.path.abspath(os.path.dirname(os.path.dirname(smks_studio.__file__)))
        network_path = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
        if os.path.exists(network_path):
            path = network_path
        if linux:
            path = path.replace('\\', '/')
            if path.startswith('X:'):
                path = path.replace('X:', '/data/SMKS_DEV')
            else:
                path = path.replace('P:', '/data/SMKS_SITE/WORKING')
        return path

    def get_mount_command(self):
        # commands for reversion3 are different:
        commands = [
            'if [ $(id -un) != "rvs_user" ]',
            '  then',
            '  (',
            '     echo "You must su -l rvs_user to mount a reversion filesystem !"',
            '  )',
            '  else',
            '  (',
            '    export SMKS_STUDIO_HOME="%s"' % self.get_smks_studio_path(True),
            '    export PYTHONPATH=$SMKS_STUDIO_HOME',
            '    python -m reversion3.rvsfs "%s" "%s"' % (self.get_repo_path(True), self.get_work_path(True)),
            '  )',
            'fi',
            ''
        ]

        return '\n'.join(commands)

    def get_repo_path(self, linux=False):
        path = os.path.join(self.root().project().get_system_path(), 'RVS', 'REPO')
        path = os.path.abspath(path)
        if linux:
            path = path.replace('\\', '/')
            for windows_path, linux_path in LINUX_PATH_MAP:
                path = path.replace(windows_path, linux_path)
        return path

    def get_work_path(self, linux=False):
        path = os.path.join(self.root().project().get_work_path())
        path = os.path.abspath(path)
        if linux:
            path = path.replace('\\', '/')
            for windows_path, linux_path in LINUX_PATH_MAP:
                path = path.replace(windows_path, linux_path)
        return path

    def is_versioned(self, file):
        rvs = self.get_client(file)
        return rvs.is_reversioned

    def add_to_versioning(self, file):
        rvs = self.get_client(file)
        if rvs.is_reversioned:
            return
        rvs.add_to_reversion()
        time.sleep(1)  # server acknowledgement

    def get_locker(self, file):
        rvs = self.get_client(file)
        locker = rvs.get_locker()
        return locker, locker == getpass.getuser()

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

    def on_edit(self, file, process):
        pass

    def lock(self, file):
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
        if not rvs.has_lock() and not os.path.isdir(file.path()):
            return False, "You don't have the lock"
        return True, ""

    def publish(self, file, message, also_validate):
        rvs = self.get_client(file)

        if not rvs.is_reversioned:
            rvs.add_to_reversion()
        else:
            if os.path.isdir(file.path()):
                err_msg, ok = rvs.grab_empty()
                if not ok:
                    raise Exception('Error while Grabbing empty:\n%s' % err_msg)
                time.sleep(1.0)
            msg, ok = rvs.publish(message)
            if not ok:
                raise Exception(msg)

        time.sleep(1.5)  # server acknowledgement
        if also_validate:
            return rvs.validate_version('HEAD')
        time.sleep(1)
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
        time.sleep(1)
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

    def get_history(self, file, with_revisions=False, **kwargs):
        """
        Return the revisions list
        :return: list of tuple (id: variant, timestamp: int, author: str, message: str, versions: list)
        """
        rvs = self.get_client(file)

        try:
            entries = rvs.get_entries(public_only=not with_revisions, progress=None)
        except reversion3.client.UnreversionedError:
            return []

        return reversed([
            (entry.name, entry.timestamp, entry.owner, entry.msg, entry.versions)
            for entry in entries
        ])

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

