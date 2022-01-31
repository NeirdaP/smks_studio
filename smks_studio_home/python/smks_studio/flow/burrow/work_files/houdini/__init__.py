import os
import logging
from kabaret import flow
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.flow.common.file.houdini import HoudiniScene
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.utils.flow_utils import ActionMirror


class AbstractCopyFolderChoices(flow.values.MultiChoiceValue):

    folder = flow.Parent(2).ui(hidden=True)

    def source_folder_path(self):
        raise NotImplementedError()

    def choices(self):

        files = []

        if not os.path.exists(self.source_folder_path()):
            return []

        for file in os.listdir(self.source_folder_path()):
            files.append(file)

        return files

    def get(self):
        checked_list = super(AbstractCopyFolderChoices, self).get()
        get_list = []

        for checked in checked_list:
            if checked in self.choices():
                get_list.append(checked)

        return get_list


class AbstractCopyFolderAction(SmksAction):
    ICON = "copy"
    files = flow.Param([], AbstractCopyFolderChoices)

    def needs_dialog(self):
        return True

    def source_folder_path(self):
        raise NotImplementedError()

    def destination_folder_path(self):
        raise NotImplementedError()

    def run(self, button):
        import threading
        from smks_studio.utils.file import copy_folder, copy_file, UPDATE_IF_EXISTS

        logger = logging.getLogger("kabaret.smks_studio.file")

        if button == "Run":
            for file in self.files.get():
                source_file_path = os.path.join(self.source_folder_path(), file)
                destination_file_path = os.path.join(self.destination_folder_path(), file)
                if os.path.isfile(source_file_path):

                    threading.Thread(target=copy_file, args=[source_file_path, self.destination_folder_path()],
                                     kwargs={"logger": logger.info, "if_exists_behavior": UPDATE_IF_EXISTS}).start()
                else:
                    threading.Thread(target=copy_folder, args=[source_file_path, destination_file_path],
                                     kwargs={"logger": logger.info, "if_exists_behavior": UPDATE_IF_EXISTS}).start()


class PullCacheChoices(AbstractCopyFolderChoices):
    folder = flow.Parent(2).ui(hidden=True)

    def source_folder_path(self):
        return self.folder.get_server_path()


class PullCacheChoicesMirror(flow.values.MultiChoiceValue):
    _work = flow.Parent(2)

    def __init__(self, parent, name):
        super(PullCacheChoicesMirror, self).__init__(parent, name)
        self._mirrored = self._work.cache.pull_cache.files
        self.set(self._work.cache.pull_cache.files.get())

    def choices(self):
        return self._mirrored.choices()


class PushCacheChoices(AbstractCopyFolderChoices):
    folder = flow.Parent(2).ui(hidden=True)

    def source_folder_path(self):
        return self.folder.get_local_path()


class PushCacheChoicesMirror(flow.values.MultiChoiceValue):
    _work = flow.Parent(2)

    def __init__(self, parent, name):
        super(PushCacheChoicesMirror, self).__init__(parent, name)
        self._mirrored = self._work.cache.push_cache.files
        self.set(self._work.cache.push_cache.files.get())

    def choices(self):
        return self._mirrored.choices()


class PullCacheAction(AbstractCopyFolderAction):
    ICON = "pull"
    _folder = flow.Parent()
    files = flow.Param([], PullCacheChoices)

    def source_folder_path(self):
        return self._folder.get_server_path()

    def destination_folder_path(self):
        return self._folder.get_local_path()

    def get_buttons(self):
        if self.files.get():
            self.message.set("Choose files to pull from server to your local files")

            return ["Cancel", "Run"]
        else:
            self.message.set("There is nothing to pull")
            return ["Cancel"]

    def action_brief(self):
        return "Pulls the cache folder from the server to your local files"


class PushCacheAction(AbstractCopyFolderAction):
    ICON = "push"
    _folder = flow.Parent()
    files = flow.Param([], PushCacheChoices)

    def source_folder_path(self):
        return self._folder.get_local_path()

    def destination_folder_path(self):
        return self._folder.get_server_path()

    def get_buttons(self):
        if self.files.get():
            self.message.set("Choose files to push to server")

            return ["Cancel", "Run"]
        else:
            self.message.set("There is nothing to push")
            return ["Cancel"]

    def action_brief(self):
        return "Pushes the cache folder from your local files to the server"


class ExploreLocalFolderEditAction(ExploreEditAction):
    _folder = flow.Parent()

    def _get_edited_path(self, button):
        path = self._folder.local_path.get()
        if not os.path.exists(path):
            path = os.path.dirname(path)
        return path.replace('/', '\\')


class ExploreServerValidFolderAction(ExploreEditAction):
    _folder = flow.Parent()

    def _get_edited_path(self, button):
        path = self._folder.valid_path.get()
        if not os.path.exists(path):
            path = os.path.dirname(path)
        return path.replace('/', '\\')


class ExploreServerValidFolderActionMirror(ActionMirror):
    _work = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreServerValidFolderActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.explore_valid_cache)


class ExploreLocalFolderEditActionMirror(ActionMirror):
    _work = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreLocalFolderEditActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.explore_local_cache)


class ExploreServerFolderEditActionMirror(ActionMirror):

    _work = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreServerFolderEditActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.explore)


class PullCacheActionMirror(ActionMirror):
    _work = flow.Parent()
    files = flow.Param([], PullCacheChoicesMirror)

    def __init__(self, parent, name):
        super(PullCacheActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.pull_cache)


class PushCacheActionMirror(ActionMirror):
    _work = flow.Parent()
    files = flow.Param([], PushCacheChoicesMirror)

    def __init__(self, parent, name):
        super(PushCacheActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.push_cache)


class ValidateHoudiniCacheAction(AbstractCopyFolderAction):
    ICON = "validate"
    _folder = flow.Parent()
    files = flow.Param([], PullCacheChoices)

    def source_folder_path(self):
        return self._folder.get_server_path()

    def destination_folder_path(self):
        return self._folder.get_valid_write_path()

    def run(self, button):
        super(ValidateHoudiniCacheAction, self).run(button)


class ValidateHoudiniCacheActionMirror(ActionMirror):
    _work = flow.Parent()
    files = flow.Param([], PullCacheChoicesMirror)

    def __init__(self, parent, name):
        super(ValidateHoudiniCacheActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.cache.validate_cache)


class HoudiniFxCache(Folder):

    VALID_FOLDER_NAME = "VALID"
    _work = flow.Parent()
    local_path = flow.Computed()
    valid_path = flow.Computed()
    pull_cache = flow.Child(PullCacheAction)
    push_cache = flow.Child(PushCacheAction)
    validate_cache = flow.Child(ValidateHoudiniCacheAction)
    explore_local_cache = flow.Child(ExploreLocalFolderEditAction)
    explore = flow.Child(ExploreEditAction).ui(label="Explore Server Cache")
    explore_valid_cache = flow.Child(ExploreServerValidFolderAction)

    def compute_child_value(self, child_value):
        if child_value is self.local_path:
            self.local_path.set(self.get_local_path())
        elif child_value is self.valid_path:
            self.valid_path.set(self.get_valid_write_path())
        else:
            super(HoudiniFxCache, self).compute_child_value(child_value)

    def get_relative_path(self):
        return os.path.splitdrive(os.path.join(self._work.path(), self.path_basename()))[1][1:]

    def get_server_path(self):
        from smks_studio.utils.file import FX_WRITE_SERVER_PATH
        return os.path.join(FX_WRITE_SERVER_PATH, self.get_relative_path())

    def get_valid_write_path(self):
        from smks_studio.utils.file import FX_WRITE_SERVER_PATH
        return os.path.join(FX_WRITE_SERVER_PATH, self.VALID_FOLDER_NAME, self.get_relative_path())

    def get_valid_read_path(self):
        from smks_studio.utils.file import FX_READ_SERVER_PATH
        return os.path.join(FX_READ_SERVER_PATH, self.VALID_FOLDER_NAME, self.get_relative_path())

    def get_local_path(self):
        user_path = os.environ['USERPROFILE']
        return os.path.join(user_path, self.get_relative_path())

    def path(self):
        return self.get_server_path()

    def path_basename(self):
        return os.path.splitext(self._work.get_work_file().path_basename())[0]


class HoudiniWork(Work):
    cache = flow.Child(HoudiniFxCache)
    pull_cache = flow.Child(PullCacheActionMirror).ui(hidden=True)
    push_cache = flow.Child(PushCacheActionMirror).ui(hidden=True)
    validate_cache = flow.Child(ValidateHoudiniCacheActionMirror).ui(hidden=True)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror).ui(hidden=True)
    explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror).ui(hidden=True)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror).ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):

        return HoudiniScene


