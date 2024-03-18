"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import os
import logging
import shutil
import subprocess
import tempfile

import kabaret.flow as flow
from kabaret.app.actors.flow import Flow
from kabaret.flow.object import _Relation

from smks_kabaret.flow import SmksObject, SmksAction, indexed_relation
from smks_kabaret.values import UserValue

from smks_studio.flow.supalib.browser import LibraryView, OpenLibraryBrowserAction
from smks_kabaret.flow.user import UserType
from smks_studio.utils import file
from smks_studio.utils.color import ERROR_COLOR

from ..monkey_patch import MonkeyPatch

from ..file.path import FolderMixin
from ..browsing.browser import Browser
from .environment_manager import EnvironmentManager
from smks_kabaret.flow.user import ReferencedUsers


_Relation.MAX_INDEX = 200


class Supalib(SmksObject):
    ICON = 'supalib'

    open_library = flow.Child(OpenLibraryBrowserAction)
    library = flow.Child(LibraryView).ui(hidden=True)

    def get_library(self):
        return self.library.get_library()


class SetPathAction(flow.Action):

    _parent = flow.Parent()
    path = flow.SessionParam('').ui(editor='path')

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def run(self, button):
        self._parent._path.set(self.path.get())
        self._parent.touch()


class CustomBrowser(Browser):

    _path = flow.Param('')
    set_path = flow.Child(SetPathAction)

    def get_root_path(self):
        return self._path.get()


class ChangeStoreAction(SmksAction):

    USER_RESTRICTION = UserType.PROD
    DEFAULT_MESSAGE = "Change store:"

    _project = flow.Parent()

    store_path = flow.SessionParam("")

    def get_buttons(self):
        self.store_path.set(self._project.store.get())
        return super(ChangeStoreAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._project.store.set(self.store_path.get())


class ProjectTeam(ReferencedUsers):

    _project = flow.Parent()

    def __init__(self, parent, name):
        super(ProjectTeam, self).__init__(parent, name)
        try:
            current_user = self.root().session().cmds.Flow.current_user()
            self.root().session().cmds.Flow.assign_user_project(
                current_user['name'], self._project.name()
            )
        except AttributeError:
            pass

    def add_user(self, user):
        user.working_projects.add_project(self._project)

    def mapped_items(self, page_num=0, page_size=None):
        """
        Override to make items loading faster (does not check each name availability)
        """
        names = self.mapped_names(page_num, page_size)
        ret = []
        for name in names:
            ret.append(self.references[name])
        return ret


class ActivatePushPullModeAction(SmksAction):

    USER_RESTRICTION = UserType.TECH
    DEFAULT_MESSAGE = "Change Push/Pull System:"

    _project = flow.Parent()

    activate = flow.SessionParam("").ui(editor="bool")

    def get_buttons(self):
        self.activate.set(self._project.push_pull_mode.get())
        return super(ActivatePushPullModeAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._project.push_pull_mode.set(self.activate.get())


class RemoveProject(SmksAction):
    _project = flow.Parent()

    DEFAULT_MESSAGE = "<font color=\"{}\">Are you sure to " \
                      "remove the {{}} project !? </font>".format(ERROR_COLOR)
    CANCEL, OK = "It's a mistake, CANCEL !", "Yes Definitively !"

    hard_delete = flow.BoolParam(False).ui(
        tooltip="Clear physical folders, NOT IMPLEMENTED !", editable=False
    )
    clean_db = flow.BoolParam(False).ui(
        tooltip="Clear Redis DB"
    )

    def get_buttons(self):
        self.DEFAULT_MESSAGE = RemoveProject.DEFAULT_MESSAGE.format(self._project.name())
        return super().get_buttons()

    def run(self, button):
        if button != self.OK:
            return
        if self.hard_delete.get():
            raise NotImplementedError("Hard Delete not implemented")
        flow_actor = self.root().session().get_actor(Flow.__name__)
        project = self.root().project()
        flow_actor.remove_project(project.name(), clean_db=self.clean_db.get())
        return self.get_result(goto=flow_actor.home_oid())


class InitializeProject(SmksAction):

    ICON = "build"

    _project = flow.Parent()  # type: SmksProject

    USER_RESTRICTION = UserType.SUP
    DEFAULT_MESSAGE = "You are about to initialize the project in the server. " \
                      "Are you sure to do that ?"
    OK = "Initialize !"

    def _fill_ui(self, ui):
        if ui.get("hidden", None) is None:
            ui["hidden"] = len(os.listdir(self._project.path())) > 1

    def run(self, button):
        import threading

        if button != self.OK:
            return

        # self.init_common_resources()
        threading.Thread(target=self.root().project().initialize_project).start()


class SmksProject(SmksObject, FolderMixin):
    """
    Base class of Supamonks project root
    """

    supalib = flow.Child(Supalib).ui(hidden=True)
    custom_browser = flow.Child(CustomBrowser).ui(hidden=True)

    with flow.group("Admin"):
        initialize_project_action = flow.Child(InitializeProject).ui(label="Initialize Project").ordered(99)
        environments = flow.Child(EnvironmentManager).ordered(99)

        change_store = flow.Child(ChangeStoreAction).ui(hidden=True).ordered(100)
        activate_push_pull_mode = flow.Child(ActivatePushPullModeAction)\
            .ui(label="Push Pull Mode...", hidden=True).ordered(100)
        store = flow.Param(r'M:\KABARET_PROJECTS').ui(editable=False, hidden=True).ordered(100)
        push_pull_mode = flow.BoolParam(False).ui(editable=False, hidden=True).ordered(100)
        local_store = flow.Param(None, UserValue).ui(hidden=True).ordered(100)

        # monkey_patch = flow.Child(MonkeyPatch)
        smks_repo_path = flow.Param("").ui(hidden=True).ordered(100)
        remove_project = flow.Child(RemoveProject).ordered(100).ui(hidden=True).ordered(150)

    with flow.group("Management"):
        team = flow.Child(ProjectTeam).ordered(120)

    def production_tracker_client(self, auto_connect=False):
        """
        :param auto_connect:
        :rtype: smks_studio.flow.common.prod_trackers.kitsu.KitsuClient
        """
        return None

    def dispatcher(self):
        return None

    def initialize_project(self):
        """
        All process which should be done before starting to work in the project
        """
        self.init_folders()

    def versioning_system(self):
        """
        :rtype: smks_studio.flow.common.file.versioning.VersioningSystem
        """
        raise NotImplementedError()

    def get_launcher_actions_oid(self):
        """
        Return a list of actions oid or only their parent oid. It is used
        by the app launcher to know which actions should be displayed

        :rtype: flow.Object|list[flow.Action]
        """
        raise NotImplementedError()

    def get_settings(self):
        raise NotImplementedError()

    def get_assets_path(self):
        raise NotImplementedError()

    def get_shots_path(self):
        raise NotImplementedError()

    def get_default_settings(self):
        raise NotImplementedError()

    def get_object_monkey_patch(self, object):
        override = self.monkey_patch.overrides.get_override(object.__class__)
        if override:
            return override.code.get()
        return ''

    def set_object_monkey_patch(self, object, code):
        override = self.monkey_patch.overrides.get_override(object.__class__)
        if not override:
            override = self.monkey_patch.overrides.add_override(object.__class__)
        override.code.set(code)

    def path_dirname(self):
        store_path = os.path.join(self.store.get(), self.name())
        if os.path.exists(store_path):
            return store_path
        try:
            os.makedirs(store_path)
        except:
            pass

        if os.path.exists(store_path):
            return store_path

        try:
            default_path = os.environ["USERPROFILE"]
        except KeyError:
            default_path = os.path.expanduser('~')
        logging.getLogger('kabaret.smks_studio') \
            .error("Cannot find %r ! %r will be used instead" % (store_path, default_path))

        return store_path

    def path(self):
        return self.get_work_path()

    def local_path(self):
        local_store = self.local_store.get()
        if local_store:
            return local_store
        try:
            user_path = os.environ["USERPROFILE"].replace('\\', '/').split('/', 1)[0] + os.path.sep
        except KeyError:
            user_path = os.path.expanduser('~').replace('\\', '/').split('/', 1)[0] + os.path.sep
        return os.path.join(user_path, "K", self.name() + "Work")

    def local_trash_path(self):
        trash_path = os.path.join(self.local_path(), '.trash')
        try:
            os.makedirs(trash_path)
        except OSError:
            pass
        return trash_path

    def get_library(self):
        return self.supalib.library.get_library()

    def get_environment(self, env_name):
        return self.environments.get_environment(env_name)

    def get_work_path(self):
        return os.path.join(self.path_dirname(), 'WORK')

    def get_away_path(self):
        return os.path.join(self.path_dirname(), 'AWAY')

    def get_system_path(self):
        return os.path.join(self.path_dirname(), 'SYSTEM')

    def get_refs_path(self):
        return os.path.join(self.path_dirname(), 'REFS')

    def get_prod_path(self):
        return os.path.join(self.path_dirname(), 'PROD')

    def get_tools_path(self):
        return os.path.join(self.path_dirname(), 'TOOLS')

    def get_team(self):
        return self.team

    def get_user(self, name):
        return self.team.get_mapped(name)

    def get_default_bank(self):
        return None

    def clone_smks_repo(self):
        """
        For some usage, especially Dispatcher automation, we add a shared smks_studio
        repo, this repo is specific to each project
        """
        import smks_studio

        logger = logging.getLogger("kabaret.smks_studio.project")
        subprocess.call(
            ["git", "--version"]
        )

        repo_path = os.path.dirname(smks_studio.__file__)
        repo_url = subprocess.check_output(
            ["git", "remote", "get-url", "origin"], cwd=repo_path, stderr=subprocess.STDOUT
        ).decode().strip(" \n")
        logger.info("Copy smks program for the project\nprogress:15")

        branch = subprocess.check_output(
            ["git", "rev-parse", "--symbolic-full-name", "@{upstream}"],
            cwd=repo_path, stderr=subprocess.STDOUT
        ).decode().strip(" \n")
        logger.info("Cleaning before init\nprogress:50")

        subprocess.check_call(
            [
                "git", "config", "--global", "--add", "safe.directory",
                repo_path.replace("\\", "/")
             ], cwd=repo_path
        )
        # clone repo
        # we do not copy the folder, because if a dev run the init_folders, it
        # will copy some shitty stuff and may be heavy for nothing
        if "supamonks" not in repo_url:
            repo_url = repo_url.strip().replace("gitlab", "supamonks:supamonk09,@gitlab")
            repo_url = repo_url.replace("supa-git", "supamonks:supamonk09,@supa-git")

        branch = branch.rsplit('/', 1)[-1]
        new_repo_path = os.path.join(self.get_system_path(), "smks_studio")

        attempt = 0
        while os.path.isdir(new_repo_path):
            if attempt >= 2:
                old_directory = os.path.join(os.path.dirname(new_repo_path), "OLD")
                shutil.rmtree(old_directory, onerror=file.handle_rmtree_error)
                os.makedirs(old_directory)
                try:
                    shutil.move(new_repo_path, old_directory)
                except OSError as e:
                    logger.debug("Error while resetting smks repo: {}".format(e))
                break
            try:
                shutil.rmtree(os.path.join(new_repo_path, ".git"))
            except OSError as e:
                logger.debug("Error while resetting smks repo: {}".format(e))
            try:
                shutil.rmtree(new_repo_path, ignore_errors=True)
            except OSError as e:
                logger.debug("Error while resetting smks repo: {}".format(e))
            attempt += 1

        logger.info("Download smks code\nprogress:60")
        os.makedirs(self.get_system_path(), exist_ok=True)
        subprocess.check_output(
            ["git", "clone", repo_url, "--branch", branch, new_repo_path],
            stderr=subprocess.STDOUT
        )
        subprocess.check_output(
            ["git", "submodule", "update", "--init"],
            stderr=subprocess.STDOUT, cwd=new_repo_path
        )

        logger.info("Update configuration\nprogress:75")
        self.smks_repo_path.set(new_repo_path)

    def init_folders(self, progress_visitor=None):
        """
        Use the template folder configured in cross-project settings to
        create and fill project folder

        Also clone the git repo in the SYSTEM folder to have a server version
        of smks_studio specific to the project (used by the render farm)

        :param progress_visitor: not used for now, need a refactor of
        copy_folder progression first
        """
        from smks_studio.utils.file import copy_folder, UPDATE_IF_EXISTS

        project_folder = self.path()
        settings = self.root().session().cmds.Flow.get_global_settings()
        template_path = settings["project_folder_template"]
        logger = logging.getLogger("kabaret.smks_studio.project")
        logger.info("Copying template folder\nprogress:0")
        try:
            copy_folder(
                template_path, project_folder, if_exists_behavior=UPDATE_IF_EXISTS,
                logger=logger.info, skip_pattern=".versa,VERSIONS",
                update_date=True
            )
        except Exception as e:
            logging.error("Error when initializing project folder:\n".format(str(e)))
        else:
            # Change folder rights
            rights_bat = os.path.join(
                os.environ["SMKS_STUDIO_ROOT"], "bin", "set_project_folder_rights.bat"
            )
            # do not execute this for now, wait for IT
            # subprocess.check_call(["cmd", "/C", rights_bat, project_folder])

        logger.info("Copy smks program for the project\nprogress:0")
        # Clone Smks Repo
        # detect branch version
        try:
            self.clone_smks_repo()
        except subprocess.CalledProcessError as e:
            import traceback
            traceback.print_exc()
            logger.warning("Cannot copy smks program: {}".format(
                e.stdout
            ), extra=dict(errors=[e]))

        logger.info("Copy smks program for the project\nprogress:100")
        logging.getLogger("kabaret.smks_studio.burrow").info("Project initialization completed")
