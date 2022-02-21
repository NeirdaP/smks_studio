import os
import logging

from kabaret import flow
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.flow.common.file.houdini import HoudiniScene
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.jobs.local_job import HoudiniLocalJob
from smks_studio.flow.common.action.houdini_client_actions import HoudiniContext
from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
from smks_studio.flow.burrow.products.scene_description.houdini import HoudiniSceneDescription
from smks_studio.flow.burrow.products.maya.baked import CameraBaked, MayaActorLayoutBaked
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.project.asset.actors import MayaGPUCacheActor, MayaLayoutActor

class BuildHoudiniSceneJob(HoudiniLocalJob):
    """
    Builds Houdini scene by importing all inputs of the task inside Houdini
    """
    _task = flow.Parent(4)
    _work = flow.Parent(2)
    do_publish = flow.Param()
    do_validate = flow.Param()

    def run_job(self, worker):
        self._work.get_work_file().add_to_versioning()
        self._work.build(self, worker)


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

                    threading.Thread(target=copy_file, args=[source_file_path,
                                                             os.path.join(self.destination_folder_path(), file)],
                                     kwargs={"logger": logger.info, "if_exists_behavior": UPDATE_IF_EXISTS,
                                             "ensure_dir_exists": True}).start()
                else:
                    threading.Thread(target=copy_folder, args=[source_file_path, destination_file_path],
                                     kwargs={"logger": logger.info, "if_exists_behavior": UPDATE_IF_EXISTS,
                                             "ensure_dir_exists": True}).start()


class PullCacheChoicesMirror(flow.values.MultiChoiceValue):
    _action_parent = flow.Parent(2)

    def __init__(self, parent, name):
        super(PullCacheChoicesMirror, self).__init__(parent, name)
        try:
            work = self._action_parent.get_work()
        except AttributeError:
            work = self._action_parent

        self._mirrored = work.cache.pull_cache.files
        self.set(work.cache.pull_cache.files.get())

    def choices(self):
        return self._mirrored.choices()


class PushCacheChoicesMirror(flow.values.MultiChoiceValue):
    _action_parent = flow.Parent(2)

    def __init__(self, parent, name):
        super(PushCacheChoicesMirror, self).__init__(parent, name)
        try:
            work = self._action_parent.get_work()
        except AttributeError:
            work = self._action_parent

        self._mirrored = work.cache.push_cache.files
        self.set(work.cache.push_cache.files.get())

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
        source_folder_path = self.source_folder_path()
        if os.path.isdir(source_folder_path) and \
                os.listdir(source_folder_path):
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
        # can't use self.files.get() in condition cause it's evaluated after get_buttons
        source_folder_path = self.source_folder_path()
        if os.path.isdir(source_folder_path) and \
                os.listdir(source_folder_path):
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
    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreServerValidFolderActionMirror, self).__init__(parent, name)
        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.explore_valid_cache)


class ExploreLocalFolderEditActionMirror(ActionMirror):
    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreLocalFolderEditActionMirror, self).__init__(parent, name)
        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.explore_local_cache)


class ExploreServerFolderEditActionMirror(ActionMirror):

    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(ExploreServerFolderEditActionMirror, self).__init__(parent, name)
        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.explore)


class PullCacheActionMirror(ActionMirror):
    _parent = flow.Parent()
    files = flow.Param([], PullCacheChoicesMirror)

    def __init__(self, parent, name):
        super(PullCacheActionMirror, self).__init__(parent, name)

        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.pull_cache)


class PushCacheActionMirror(ActionMirror):
    _parent = flow.Parent()
    files = flow.Param([], PushCacheChoicesMirror)

    def __init__(self, parent, name):
        super(PushCacheActionMirror, self).__init__(parent, name)
        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.push_cache)


class ValidateHoudiniCacheAction(AbstractCopyFolderAction):
    ICON = "validate"
    _folder = flow.Parent()

    def source_folder_path(self):
        return self._folder.get_server_path()

    def get_buttons(self):
        # can't use self.files.get() in condition cause it's evaluated after get_buttons()
        source_folder_path = self.source_folder_path()
        if os.path.isdir(source_folder_path) and \
                os.listdir(source_folder_path):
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
    _parent = flow.Parent()
    files = flow.Param([], PullCacheChoicesMirror)

    def __init__(self, parent, name):
        super(ValidateHoudiniCacheActionMirror, self).__init__(parent, name)
        try:
            work = self._parent.get_work()
        except AttributeError:
            work = self._parent
        self.set_mirrored_action(work.cache.validate_cache)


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


class HoudiniFxContext(HoudiniContext):
    _work = flow.Parent()
    pull_cache = flow.Child(PullCacheActionMirror)
    push_cache = flow.Child(PushCacheActionMirror)
    validate_cache = flow.Child(ValidateHoudiniCacheActionMirror)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror)
    explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror)

    def get_work(self):
        return self._work


class HoudiniWork(Work):
    tools = flow.Child(HoudiniContext).ui(hidden=True)

    def get_context_node(self):
        return self.tools

    def get_build_work_job_type(self):
        return BuildHoudiniSceneJob

    def _injection_provider(self, slot_name, default_type):

        return HoudiniScene

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        file = self.get_work_file()
        file_path = file.path()
        utils.save_file(file_path)
        if job.do_publish.get():
            file.do_publish("Initialized", job.do_validate.get())


class HoudiniFXWork(HoudiniWork):

    _shot = flow.Parent(2)
    cache = flow.Child(HoudiniFxCache)
    tools = flow.Child(HoudiniFxContext).ui(hidden=True)
    pull_cache = flow.Child(PullCacheActionMirror).ui(hidden=True)
    push_cache = flow.Child(PushCacheActionMirror).ui(hidden=True)
    validate_cache = flow.Child(ValidateHoudiniCacheActionMirror).ui(hidden=True)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror).ui(hidden=True)
    explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror).ui(hidden=True)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror).ui(hidden=True)

    def get_input_priority(self, ipt):
        if isinstance(ipt, ProductRefInput):
            if isinstance(ipt.product.get(), MayaActorLayoutBaked):
                return 1
            elif isinstance(ipt.product.get(), SceneDescriptionJson):
                return 300

        return 10

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        worker.set_log_filename(job.get_log_filename())

        # Set frame rate
        frame_rate = self._task.get_settings().image.frame_rate.get()
        utils.set_frame_rate(frame_rate)

        # Ingest inputs
        file = self.get_work_file()
        file_path = file.path()

        inputs = sorted(self._task.inputs.mapped_items(), key=self.get_input_priority)

        steps = len(inputs) + 1
        fbx_list = []
        abc_list = []
        abc_obj_node = None
        layout_archive = None

        for i, ipt in enumerate(inputs):

            name = ipt.name()
            scale = 1
            if isinstance(ipt, ProductRefInput):

                name = ipt.namespace.get()
                if not name or "," in name:
                    name = ipt.name()
                ipt = ipt.product.get()

            # Checking if it is a Gpu Cache
            if type(ipt) is AssetActorInput:
                actor = ipt.actor.get_actor()
                if isinstance(actor, MayaGPUCacheActor):
                    ipt = actor
                    # Set the scale to 0.1 for Gpu Caches
                    scale = 0.1

                elif isinstance(actor, MayaLayoutActor):
                    # Here we get the Gpu Cache and connect it to the its related node imported from actor layout baked
                    gpu = ipt.actor.get_actor(MayaGPUCacheActor.type_name())
                    ipt = actor
                    alembic_node = utils.import_alembic_archive(gpu.get_direct_read_path(), name=name, obj_node=layout_archive)

                    actor_layout_node = utils.get_node(name + "_locator")

                    alembic_node.setInput(0, actor_layout_node)

            fp = ipt.get_direct_read_path()
            ext = os.path.splitext(fp)[-1]

            # Import Alembics and Alembic archives
            if ext == ".abc":
                if not abc_obj_node:
                    # create main group that will contain all imported alembics
                    abc_obj_node = utils.create_obj_node("Alembics")

                if isinstance(ipt, CameraBaked):
                    worker.set_progress(i, steps, "Importing Camera")
                    utils.import_alembic_archive(fp, name)

                elif isinstance(ipt, MayaActorLayoutBaked):
                    worker.set_progress(i, steps, "Importing Actor Layout Baked")
                    layout_archive = utils.import_alembic_archive(fp, name)

                else:
                    worker.set_progress(i, steps, "Importing Alembic {}".format(os.path.basename(fp)))
                    abc = utils.import_alembic(fp, name, abc_obj_node, scale)
                    abc_list.append(abc)

            # Import FBXs
            elif ext == ".fbx":

                worker.set_progress(i, steps, "Importing Fbx {}".format(os.path.basename(fp)))
                fbx = utils.import_fbx(fp, name)
                if fbx:
                    fbx_list.append(fbx)

            elif isinstance(ipt, SceneDescriptionJson):
                ipt.read_and_apply(HoudiniSceneDescription
                                   )
            else:
                worker.set_progress(i, steps, "Format not supported in Houdini for "
                                              "{}, skipping import".format(os.path.basename(fp)))

        # Clean scene and arrange layout
        if abc_obj_node:
            utils.merge_nodes(abc_list, "Alembics_Merge")
            utils.arrange_layout(abc_obj_node)

        if fbx_list:
            # group imported FBXs in a single subnet
            fbx_subnet = utils.create_subnet_node("FBXs")
            utils.parent(fbx_list, fbx_subnet)
            utils.arrange_layout(fbx_subnet)

        utils.arrange_layout()

        # Set scene range
        # We set the range after all imports are done
        # as importing stuff in Houdini touches the frame range for some reason

        montage = self._task.get_shot().montage
        start_frame, end_frame = montage.get_scene_range()

        utils.set_frame_range(start_frame, end_frame)

        # Save and publish
        worker.set_progress(steps - 1, steps, "Saving scene")
        utils.save_file(file_path)

        if job.do_publish.get():
            file.do_publish("Initialized", job.do_validate.get())

        worker.set_progress(steps, steps, "Done !")

    def pre_build_work(self):
        """
        Here we take the inputs of animation task and add all GPU Actors found in the FXTask inputs
        """
        from smks_studio.flow.burrow.project.asset.actors import MayaGPUActor, MayaLayoutActor
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked, MayaActorAnimBaked
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.shot.anim.camera import CameraTask
        from smks_studio.flow.burrow.products.maya.baked import CameraBaked

        # Get GPU cache and layout actors
        anim_inputs = self._task.get_shot().get_task_of_type(AnimTask).inputs
        for ipt in anim_inputs.mapped_items():

            if type(ipt) is AssetActorInput:
                if ipt.actor.get() == MayaGPUActor.type_name() or ipt.actor.get() == MayaLayoutActor.type_name():

                    imported = self._task.inputs.add_input_from_asset(ipt.asset.get(), ipt.cast_id.get())
                    imported.actor.set(ipt.actor.get())

        # Get scene description, actor layout baked and actor anim baked
        anim_outputs = anim_inputs = self._task.get_shot().get_task_of_type(AnimTask).outputs
        for opt in anim_outputs.mapped_items():
            if isinstance(opt, SceneDescriptionJson) or \
                    isinstance(opt, MayaActorLayoutBaked) or \
                    isinstance(opt, MayaActorAnimBaked):

                self._task.inputs.add_input_from_product(opt)

        # Get camera
        camera_task = self._task.get_shot().get_task_of_type(CameraTask)
        cam_outputs = camera_task.outputs
        for opt in cam_outputs.mapped_items():
            if isinstance(opt, CameraBaked):
                self._task.inputs.add_input_from_product(opt)









