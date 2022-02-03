import os
import logging
from kabaret import flow
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.flow.common.file.houdini import HoudiniScene
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.jobs.local_job import HoudiniLocalJob, RunJobAction, SingleRunningJobs


class InitializeHoudiniSceneJob(HoudiniLocalJob):
    """
    Initializes Houdini scene by importing all inputs of the task inside Houdini
    """
    _task = flow.Parent(4)
    _work = flow.Parent(2)
    publish = flow.Param()
    validate = flow.Param()

    def run_job(self, worker):
        self._work.build(self, worker)


class InitializeHoudiniSceneJobs(SingleRunningJobs):
    """
    Initialize Houdini Scene Jobs
    """
    @classmethod
    def mapped_type(cls):
        return InitializeHoudiniSceneJob


class InitializeHoudiniSceneAction(RunJobAction):
    """
    Initialize Houdini Scene Action, submits InitializeHoudiniSceneJob
    """
    ICON = "build"
    _work = flow.Parent()
    publish = flow.BoolParam(True)
    validate = flow.BoolParam(False)
    OK, FORCE = 'Initialize', 'Override'
    
    def _get_jobs(self, button):
        return self._work.init_jobs

    def get_buttons(self):
        path = self._work.file.path()
        if os.path.isfile(path):
            self.set_warning_message("The file {} already exists".format(path), "Override it ?")
            return [self.CANCEL, self.FORCE]
        self.message.set("Initialize {!r}".format(path))
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):
        job.publish.set(self.publish.get())
        job.validate.set(self.validate.get())
    
    def run(self, button):

        super(InitializeHoudiniSceneAction, self).run(button)
        if button is self.CANCEL:
            return


class CopyFolderChoices(flow.values.MultiChoiceValue):

    """
    Choices based on files inside a folder
    Implement source_folder_path method in the parent action
    by returning the path of the folder you want to be the source for the choices
    """
    _action = flow.Parent()

    def source_folder_path(self):
        return self._action.source_folder_path()

    def choices(self):

        files = []

        if not os.path.exists(self.source_folder_path()):
            return []

        for file in os.listdir(self.source_folder_path()):
            files.append(file)

        return files

    def get(self):
        checked_list = super(CopyFolderChoices, self).get()
        get_list = []

        for checked in checked_list:
            if checked in self.choices():
                get_list.append(checked)

        return get_list


class AbstractCopyFolderAction(SmksAction):
    """
    Copies files selected in CopyFolderChoices from the source folder to the destination folder
    Implement source_folder_path destination_folder_path methods
    """
    ICON = "copy"
    files = flow.Param([], CopyFolderChoices)

    def needs_dialog(self):
        return True

    def source_folder_path(self):
        """
        Implement this by returning the folder path to copy the files from
        """
        raise NotImplementedError()

    def destination_folder_path(self):
        """
        Implement this by returning the folder path to paste the files to
        """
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


class PullCacheChoicesMirror(flow.values.MultiChoiceValue):
    _work = flow.Parent(2)

    def __init__(self, parent, name):
        super(PullCacheChoicesMirror, self).__init__(parent, name)
        self._mirrored = self._work.cache.pull_cache.files
        self.set(self._work.cache.pull_cache.files.get())

    def choices(self):
        return self._mirrored.choices()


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

    def source_folder_path(self):
        return self._folder.get_server_path()

    def destination_folder_path(self):
        return self._folder.get_local_path()

    def get_buttons(self):

        # can't use self.files.get() in condition cause it's evaluated after get_buttons()
        if os.path.isdir(self.source_folder_path()) and \
                os.listdir(self.source_folder_path()):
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

    def source_folder_path(self):
        return self._folder.get_local_path()

    def destination_folder_path(self):
        return self._folder.get_server_path()

    def get_buttons(self):
        # can't use self.files.get() in condition cause it's evaluated after get_buttons()
        if os.path.isdir(self.source_folder_path()) and \
                os.listdir(self.source_folder_path()):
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

    def source_folder_path(self):
        return self._folder.get_server_path()

    def get_buttons(self):
        # can't use self.files.get() in condition cause it's evaluated after get_buttons()
        if os.path.isdir(self.source_folder_path()) and \
                os.listdir(self.source_folder_path()):
            self.message.set("Choose files to validate to server")
            return ["Cancel", "Run"]
        else:
            self.message.set("There is nothing to validate on server.\n"
                             "Push your files first if you want to validate them.")
            return ["Cancel"]

    def destination_folder_path(self):
        return self._folder.get_valid_write_path()

    def run(self, button):
        super(ValidateHoudiniCacheAction, self).run(button)

    def action_brief(self):
        return "Validate files from server"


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
        write_server_path = self.root().project().admin.server_settings.get_write_server_path()
        return os.path.join(write_server_path, self.get_relative_path())

    def get_valid_write_path(self):
        write_server_path = self.root().project().admin.server_settings.get_write_server_path()
        return os.path.join(write_server_path, self.VALID_FOLDER_NAME, self.get_relative_path())

    def get_valid_read_path(self):
        read_server_path = self.root().project().admin.server_settings.get_read_server_path()
        return os.path.join(read_server_path, self.VALID_FOLDER_NAME, self.get_relative_path())

    def get_local_path(self):
        user_path = os.environ['USERPROFILE']
        return os.path.join(user_path, self.get_relative_path())

    def path(self):
        return self.get_server_path()

    def path_basename(self):
        return os.path.splitext(self._work.get_work_file().path_basename())[0]


class HoudiniWork(Work):
    cache = flow.Child(HoudiniFxCache)
    init_jobs = flow.Child(InitializeHoudiniSceneJobs).ui(hidden=True)
    initialize_action = flow.Child(InitializeHoudiniSceneAction).ui(label="Initialize")
    pull_cache = flow.Child(PullCacheActionMirror).ui(hidden=True)
    push_cache = flow.Child(PushCacheActionMirror).ui(hidden=True)
    validate_cache = flow.Child(ValidateHoudiniCacheActionMirror).ui(hidden=True)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror).ui(hidden=True)
    explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror).ui(hidden=True)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror).ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):

        return HoudiniScene

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        file = self.get_work_file()
        file_path = file.path()

        worker.set_log_filename(job.get_log_filename())

        input_paths = [ipt.path() for ipt in self._task.inputs.mapped_items()]

        additional_steps = 1

        nodes = utils.import_files(input_paths, worker, additional_steps=additional_steps)

        steps = len(nodes)
        total_steps = steps + additional_steps

        utils.save_file(file_path)

        worker.set_progress(total_steps-1, total_steps, "Saving scene")

        if job.publish.get():
            file.do_publish("Initialized", job.validate.get())

        worker.set_progress(total_steps, total_steps, "")

