# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

import json
import logging
import os
import shutil
import socket
import time
from threading import Thread
import stat

import select
from six import string_types as basestring

from smks_kabaret.values.user_value import CustomizableParam
from smks_studio.utils import file, color
from smks_studio.utils.file import file_modification_date
from .versioning import VersioningSystem

VERSA_BCK_DIR = "_VERSA_BCK"
DATA_BITS_CHUNK = 2048
# If VersaError happens because the retrieved data is too big,
# raising the RETRIEVE_DATA_COUNT_LIMIT value will fix the problem
RETRIEVE_DATA_COUNT_LIMIT = 150


READ_ONLY_RIGHTS = stat.S_IRUSR | stat.S_IRGRP
DEFAULT_RIGHTS = READ_ONLY_RIGHTS | stat.S_IWUSR | stat.S_IWGRP
ALL_RIGHTS = DEFAULT_RIGHTS | stat.S_IROTH | stat.S_IWOTH


READ_ONLY_RIGHTS_DIR = READ_ONLY_RIGHTS | stat.S_IXUSR | stat.S_IXGRP
RESTRICTED_USER_DIR_RIGHTS = READ_ONLY_RIGHTS_DIR | stat.S_IWUSR
DEFAULT_RIGHTS_DIR = READ_ONLY_RIGHTS_DIR | stat.S_IWUSR | stat.S_IWGRP
ALL_RIGHTS_DIR = DEFAULT_RIGHTS_DIR | stat.S_IROTH | stat.S_IWOTH | stat.S_IXOTH


class VersaFileWatcher(Thread):

    def __init__(self, vs_system, file, process):
        super(VersaFileWatcher, self).__init__()
        self.file = file
        self.process = process
        self.vs_system = vs_system
        self._continue = True

    def run(self):
        try:
            file_path = self.file.working_path()
        except AttributeError:
            file_path = self.file.path()
        time.sleep(10)

        logger = logging.getLogger("kabaret.smks_studio.file")
        logger.debug("Start watching %r" % file_path)

        last_modification = file_modification_date(file_path)
        last_backup = last_modification

        while self._continue and self.process.poll() is None:
            time.sleep(3)
            file_date = file_modification_date(file_path)
            if (file_date - last_modification) > 15:
                if self.file.can_publish()[0] and self.file.is_versioned():
                    logger.debug("LOCK %r" % file_path)
                    logger.debug(self.vs_system.lock(self.file))
                    last_modification = file_date
                else:
                    time.sleep(10)
            if (file_date - last_backup) > 360:
                logger.debug("BACKUP %r" % file_path)
                self.vs_system.backup(self.file)
                last_backup = file_date

        logger.debug("Stop watching %r" % file_path)


class VersaSystem(VersioningSystem):
    address = CustomizableParam("").watched()
    port = CustomizableParam(10042).watched()

    def __init__(self, parent, name):
        from smks_kabaret.flow.user import UserType

        super(VersaSystem, self).__init__(parent, name)
        self.file = ''
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP):
                self.initialize()

        self.server_address = (self.address.get(), self.port.get())
        self.files_id = dict()
        self.threads = dict()
        self.connection_attempts = 0

    def __del__(self):
        for thread in self.threads.values():
            thread._continue = False
        for thread in self.threads.values():
            thread.join()

    def _get_backup_dir(self, user=False):
        import tempfile
        path = os.path.join(tempfile.gettempdir(), VERSA_BCK_DIR)
        if user:
            return os.path.join(path, self.root().session().cmds.Flow.current_user()["account_name"])
        else:
            return path

    def clean_backup_dir(self):
        """
        remove oldest backup (after 14 days)
        """

        timestamp = int(time.time())
        tmp_dir = self._get_backup_dir()

        for root, folder, files in os.walk(tmp_dir):
            for file in files:
                file = os.path.join(root, file)
                if (timestamp - file_modification_date(file)) > 1209600:
                    os.remove(file)

    def initialize(self):
        project = self.root().project()
        path_drive = os.path.splitdrive(project.path())[0]
        server = file.DRIVE_TO_SERVER[path_drive]
        self.address.set(server)
        self.set_server_address(self.address.get(), self.port.get())

    def child_value_changed(self, child_value):
        if child_value is self.address or child_value is self.port.get():
            self.set_server_address(self.address.get(), self.port.get())

    def set_server_address(self, address, port=10042):
        self.server_address = (address, port)
        self.connection_attempts = 0

    def backup(self, file):
        """
        copy the given file to make a backup in system temporary dir
        use hash to make an unique name according to oid
        :param smks_studio.flow.common.file.versioning.Versionable file:
        """
        try:
            file_path = file.working_path()  # to handle local file
        except AttributeError:
            file_path = file.path()

        tmp_dir = self._get_backup_dir(user=True)
        timestamp = int(time.time())
        try:
            os.makedirs(tmp_dir)
        except OSError:
            pass

        hash = file.hex_hash()
        basename, ext = os.path.splitext(os.path.basename(file_path))

        bck_file = os.path.join(tmp_dir, "{}_{}_{}{}".format(
            hash, basename, timestamp, ext
        ))
        shutil.copyfile(file_path, bck_file)
        self.clean_backup_dir()

    def send_command(self, message, timeout=60):
        logger = logging.getLogger("kabaret.smks_studio.versa")
        logger.debug(f"Sending command '{message}' to versa")

        if self.connection_attempts > 2:
            return None

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)

        try:
            sock.connect(self.server_address)
        except (socket.timeout, OSError):
            logger.debug("Versioning server is not available")
            self.connection_attempts += 1
            return None

        sock.sendall(message.encode())

        ready = select.select([sock], [], [], timeout)
        data = []
        count = 0

        while ready[0]:
            count += 1
            data.append(sock.recv(DATA_BITS_CHUNK))
            ready = select.select([sock], [], [], 0.005)
            if count >= RETRIEVE_DATA_COUNT_LIMIT:
                break

        sock.close()
        if data:
            data = (b''.join(data)).decode('utf-8')
            if "error:" in data.lower():
                raise RuntimeError("Versa {}".format(data.replace('\\\\', '\\')))
            try:
                return json.loads(data)
            except ValueError:
                logger.error(
                    "<font color={}>Versa data retrieved is probably bigger than {} bits, "
                    "ask the devs about it.</font>\n"
                    "VersaError: Cannot interpret Versa result: {}, ".format(
                        color.ERROR_COLOR, DATA_BITS_CHUNK * RETRIEVE_DATA_COUNT_LIMIT, data
                    )
                )
                return
        else:
            logger.warning(f"The command {message} receive no response from Versa")
            return None

    def is_versioned(self, file):
        file = file.path()
        if not os.path.isdir(os.path.join(os.path.dirname(file), '.versa')):
            return False
        try:
            return self.files_id[file] > 0
        except KeyError:
            result = self.send_command(f'file_id "{file}"')
            return result and result > 0

    def add_to_versioning(self, file):
        """
        Adds given file to versioning, also ensures file exists in file system
        Args:
            file (smks_studio.flow.common.file.versioning.Versionable): versionable file
        """
        from subprocess import list2cmdline

        file_path = file.path()
        try:
            os.makedirs(os.path.dirname(file_path))
        except OSError:
            pass

        self.ensure_file_exists(file)

        if self.is_versioned(file):
            return

        if file.is_folder():
            self.send_command(f"add_folder '{file.path()}'")
        else:
            self.send_command(f"add_file '{file.path()}'")
        data = json.dumps(
            {
                "author": self.root().session().cmds.Flow.current_user()["account_name"],
                "message": "First Version",
                "versions": [],
                "from_last_version": not file.is_folder(),
                "last_version_name": self.get_hero_version()
            }
        )
        self.send_command(list2cmdline(["publish", file.path().replace("\\", "/"), data]))

    def get_locker(self, file):
        file = file.path()
        locker = self.send_command(f"locker '{file}'")
        return locker, locker == self.root().session().cmds.Flow.current_user()["account_name"]

    def lock(self, file):
        result = self.send_command(
            f"lock '{file.path()}' {self.root().session().cmds.Flow.current_user()['account_name']}"
        )
        file.touch()
        file._mng.parent.touch()
        return result

    def can_edit(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the file can be edited.
        If it's not possible, the second value tell why.
        :param file: smks_studio.flow.common.file.file.File object
        """
        if not self.is_versioned(file):
            return True, 'File not versioned'
        locker = self.send_command('locker "%s"' % file.path())
        if not locker:
            return True, ''
        if locker == self.root().session().cmds.Flow.current_user()["account_name"]:
            return True, ''
        return False, '%s has the lock' % locker

    def on_edit(self, file, process):
        if file.oid() not in self.threads or not self.threads[file.oid()].is_alive():
            self.threads[file.oid()] = VersaFileWatcher(self, file, process)
            self.threads[file.oid()].start()

    def can_trash_work(self, file):
        file = file.path()
        locker = self.send_command('locker "%s"' % file)
        if not locker:
            return True, ""
        if locker != self.root().session().cmds.Flow.current_user()["account_name"]:
            return False, "The file is locked"
        return True, ""

    def can_steal(self, file):
        """
        Return a tuple (enable: bool, why: str) which tell if the current work can be stolen.
        If it's not possible, the second value tell why.
        :param file: smks_studio.flow.common.file.file.File object
        """
        file = file.path()
        locker = self.send_command('locker "%s"' % file)
        if not locker:
            return False, "No lock to steal"
        if locker == self.root().session().cmds.Flow.current_user()["account_name"]:
            return False, "You already have the lock"
        return True, ""

    def steal(self, file):
        """
        unlock the file and give the lock to the current user
        :param file: smks_studio.flow.common.file.file.File object
        """
        file = file.path()
        return self.send_command(
            'steal "%s" %s' % (file, self.root().session().cmds.Flow.current_user()["account_name"])
        )

    def can_publish(self, file):
        file = file.path()
        return self.send_command(f"can_publish '{file}' {self.get_hero_version()}")

    def publish(self, file, message, make_prod_ready, version_name=""):
        from subprocess import list2cmdline

        versions = []
        if version_name:
            versions.append(version_name)
        if make_prod_ready:
            versions.append(self.get_prod_ready_version())
        data = json.dumps(
            {
                "author": self.root().session().cmds.Flow.current_user()["account_name"],
                "message": message.replace("\\", "/").replace("\"", "'"),
                "versions": versions,
                "from_last_version": not file.is_folder(),
                "last_version_name": self.get_hero_version()
            }
        )
        self.send_command(list2cmdline(["publish", file.path().replace('\\', '/'), data]))

    def revision_is_prod_ready(self, file, rev_id):
        versions = dict(self.send_command(f"revision_versions {rev_id}"))
        return self.get_prod_ready_version() in versions

    def get_version_from_path(self, path):
        if os.path.isdir(path):
            return path.rsplit('.', 1)[-1]
        return path.rsplit('.', 2)[-2]

    def get_version_revision(self, file, version_id):
        file = file.path()
        return self.send_command(f"version_revision \"{file}\" \"{version_id}\"")

    def get_revision_versions(self, file, revision_id):
        revision_versions = self.send_command(f"revision_versions {revision_id}")
        versions = dict(revision_versions)
        return versions

    def add_version_to_revision(self, file, new_version, revision_name):
        return self.send_command(f"add_version \"{revision_name}\" \"{new_version}\"")

    def trash_work(self, file):
        return self.send_command(f"trash_work '{file.path()}' {self.get_hero_version()}")

    def get_versions(self, file):
        """
        Returns a sorted list of the versions with one letter and trailing number(s).
        """
        file = file.path()
        return list(reversed([
            entry[0] for entry in self.send_command(f"versions \"{file}\"")
            if entry[0] not in (
                self.get_work_version()
            )
        ]))

    def is_unnamed_version(self, revision_id):
        """
        Return True if the revision is not an official version (generally a basic save)
        The history return a path rather than an id for basic save
        """
        return isinstance(revision_id, basestring) and os.path.split(revision_id)[0]

    def get_history(self, file, **kwargs):
        """
        Return the revisions list
        :return: list of tuple (id: variant, timestamp: int, author: str, message: str, versions: list)
        """
        entries = self.send_command("file_history \"%s\"" % file.path())
        results = [(entry[0], entry[4], entry[2], entry[3], entry[5]) for entry in entries]
        bck_path = self._get_backup_dir()
        if kwargs.get('with_revisions'):  # list basic saves within backup directory
            file_hash = file.hex_hash()
            for root, folders, files in os.walk(bck_path):
                for bck_file in files:
                    if bck_file.startswith(file_hash):
                        bck_file = os.path.join(root, bck_file)
                        results.append([
                            bck_file, file_modification_date(bck_file),
                            os.path.split(root)[-1], "SAVE", []
                        ])
            results = sorted(results, key=lambda x: x[1], reverse=True)
        return results

    def get_revision_entry(self, file, revision):
        """
        Return the revisions list
        :return: list of tuple (id: variant, timestamp: int, author: str, message: str, versions: list)
        """
        entry = self.send_command("revision_info \"%s\"" % revision)
        if not entry:
            raise RuntimeError("VERSA: Cannot find revision %s" % revision)
        return (entry[0], entry[4], entry[2], entry[3], entry[5])

    def get_path(self, file, version=None, revision=None, in_repo=False):
        file = file.path()
        if version:
            return self.send_command("version_path \"%s\" \"%s\"" % (file, version))
        else:
            return self.send_command("revision_path %s" % revision)

    def ensure_file_exists(self, file):
        """
        Ensures given file exists in file system
        Args:
            file (File):
        """
        file_path = file.path()
        if not os.path.exists(file_path):
            if file.is_folder():
                try:
                    os.makedirs(os.path.dirname(file_path), exist_ok=True, mode=ALL_RIGHTS_DIR)
                except OSError:
                    pass

            else:
                os.makedirs(os.path.dirname(file_path), exist_ok=True, mode=ALL_RIGHTS_DIR)
                os.close(os.open(file_path, os.O_CREAT | os.O_WRONLY, ALL_RIGHTS))
