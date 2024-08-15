import logging
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.products.maya.baked import CameraBaked, MayaActorLayoutBaked
from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
from smks_studio.flow.burrow.products.scene_description.houdini import HoudiniSceneDescription
from smks_studio.flow.burrow.project.asset import MayaLayoutActor, MayaGPUActor
from smks_studio.flow.burrow.project.asset.rig import MayaGPUCacheActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.action.houdini_client_actions import HoudiniContext
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.file.houdini import HoudiniScene
from smks_studio.flow.common.jobs.local_job import HoudiniLocalJob
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.utils.flow_utils import ActionMirror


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

                    copy_file(source_file_path, os.path.join(self.destination_folder_path(), file),
                              logger=logger.info,
                              if_exists_behavior=UPDATE_IF_EXISTS, ensure_dir_exists=True)
                else:
                    threading.Thread(target=copy_folder, args=[source_file_path, destination_file_path],
                                     kwargs={"logger": logger.info, "if_exists_behavior": UPDATE_IF_EXISTS,
                                             }).start()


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
        return self._folder.get_valid_read_path()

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
        return self._folder.get_valid_write_path()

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
    """
    Houdini Fx Cache folder with push/pull/validate system
    The location of the server where caches are pushed and validated is taken from
    self.root().project().admin.server_settings
    """
    VALID_FOLDER_NAME = "VALID"
    _work = flow.Parent()
    local_path = flow.Computed()
    valid_path = flow.Computed()
    pull_cache = flow.Child(PullCacheAction)
    push_cache = flow.Child(PushCacheAction)
    # validate_cache = flow.Child(ValidateHoudiniCacheAction)
    explore_local_cache = flow.Child(ExploreLocalFolderEditAction)
    # explore = flow.Child(ExploreEditAction).ui(label="Explore Server Cache")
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

    def do_publish(self, publish_message, also_validate=False, trigger_on_validate=True):
        """
        Skipping this as supa save tries to publish this folder, but it is not versioned
        """
        return

class UpdateSceneAction(SmksAction):
    """
    Updates the scene with the inputs from the FXTask
    If the input is not found in the scene, it's imported in the Houdini Scene
    Otherwise it is not imported even if the input has a different version than the one in the scene
    We do this cause hard imports in houdini like fbxs should not be updated automatically
    to avoid the FX scene to break. Conversely, referenced alembics in the scene are already updated by houdini
    """
    _context = flow.Parent()
    ICON = "update"
    OK, CANCEL = "Update", "Cancel"

    def __init__(self, parent, name):
        super(UpdateSceneAction, self).__init__(parent, name)

    def get_buttons(self):
        self.message.set("This will import all the objects contained in the task's inputs "
                         "that are not currently in the scene.<font color = 'orange'> "
                         "<b> <br> <br> This may freeze the scene for some time if some heavy files "
                         "like FBXs are imported</b> <font/>")
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return True

    def run(self, button):
        import threading
        from smks_studio.flow.common.dcc_scripts.houdini import utils
        from smks_studio.gui.progress_bar import SmksProgressBar

        if button == self.CANCEL:
            return

        houdini_window = utils.get_main_window()

        progress_bar = SmksProgressBar(houdini_window)

        threading.Thread(target=self.update_scene, args=[progress_bar]).start()

    def update_scene(self, worker=None):
        """
        Main process of the UpdateSceneAction called by run method
        :param worker: Handles the progress bar
        """
        from smks_studio.flow.common.dcc_scripts.houdini import utils
        import hou
        work = self._context.get_work()
        inputs = sorted(work._work.inputs.mapped_items(), key=work.get_input_priority)
        steps = len(inputs)
        imported = False
        actor_layout_exists = False

        for i, ipt in enumerate(inputs):
            if worker:
                worker.set_progress(i + 1, steps)
            name = work.get_name_from_input(ipt)
            # get all nodes
            houdini_nodes = []
            root_nodes = hou.node("/obj").children()
            alembic_group = hou.node("/obj/{}".format(utils.ALEMBIC_GROUP_NAME))
            fbx_group = hou.node("/obj/{}".format(utils.FBX_GROUP_NAME))

            if root_nodes:
                houdini_nodes.extend(root_nodes)

            if alembic_group:
                houdini_nodes.extend(alembic_group.children())

            if fbx_group:
                houdini_nodes.extend(fbx_group.children())

            already_in_scene = False
            for node in houdini_nodes:
                if name == node.name():
                    already_in_scene = True
                    break

            if not already_in_scene:

                if isinstance(ipt, ProductRefInput):
                    # if actor layout baked was imported, apply scene description, else ignore
                    if isinstance(ipt.product.get(), SceneDescriptionJson) and not actor_layout_exists:
                        continue

                    if isinstance(ipt.product.get(), MayaActorLayoutBaked):
                        actor_layout_exists = True

                work.ingest_input(ipt)
                imported = True

        if imported:
            work.arrange_scene()


class HoudiniFxContext(HoudiniContext):
    """
    Houdini Tools for Fxs in houdini
    """
    _work = flow.Parent()
    update_scene = flow.Child(UpdateSceneAction)
    pull_cache = flow.Child(PullCacheActionMirror)
    push_cache = flow.Child(PushCacheActionMirror)
    # validate_cache = flow.Child(ValidateHoudiniCacheActionMirror)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror)
    # explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror)

    def get_work(self):
        return self._work


class HoudiniWork(Work):
    """
    Base Class for houdini works
    """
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
    """
    Contains a houdini cache system to pull/push/validate caches
    """
    _shot = flow.Parent(4)
    cache = flow.Child(HoudiniFxCache)
    tools = flow.Child(HoudiniFxContext).ui(hidden=True)
    pull_cache = flow.Child(PullCacheActionMirror).ui(hidden=True)
    push_cache = flow.Child(PushCacheActionMirror).ui(hidden=True)
    # validate_cache = flow.Child(ValidateHoudiniCacheActionMirror).ui(hidden=True)
    explore_local_cache = flow.Child(ExploreLocalFolderEditActionMirror).ui(hidden=True)
    # explore_server_cache = flow.Child(ExploreServerFolderEditActionMirror).ui(hidden=True)
    explore_valid_cache = flow.Child(ExploreServerValidFolderActionMirror).ui(hidden=True)

    def __init__(self, parent, name):
        super(HoudiniFXWork, self).__init__(parent, name)
        self.layout_archive = None

    def get_input_priority(self, ipt):
        """
        Function to change the ingest order of specific inputs for this task
        This is used to override the sort behavior of map.mapped_items()
        E.G:
        >>> sorted(self._work.inputs.mapped_items(), key=self.get_input_priority)
        :param ipt: mapped input
        :return: sort number
        :rtype: int
        """

        if isinstance(ipt, ProductRefInput):
            if isinstance(ipt.product.get(), MayaActorLayoutBaked):
                return 1
            elif isinstance(ipt.product.get(), SceneDescriptionJson):
                return 300

        return 10

    def build(self, job, worker):
        """
        Builds the houdini scene
        This is the function called by the initialize job
        It will do the following in this order:
            - Set the frame rate
            - Ingest inputs
            - Clean the scene and arrange nodes
            - Set the scene range
            - Add the project image and info
            - Save the scene

        :param job: job
        :param worker: worker
        """

        from smks_studio.flow.common.dcc_scripts.houdini import utils

        worker.set_log_filename(job.get_log_filename())

        # Set frame rate
        frame_rate = self._task.get_settings().image.frame_rate.get()
        utils.set_frame_rate(frame_rate)

        file = self.get_work_file()
        file_path = file.path()

        inputs = sorted(self._task.inputs.mapped_items(), key=self.get_input_priority)

        steps = len(inputs) + 1

        # Ingest inputs
        for i, ipt in enumerate(inputs):
            worker.set_progress(i, steps, "Ingesting {}".format(ipt.name()))
            self.ingest_input(ipt)

        # Arrange scene
        self.arrange_scene()

        # Set scene range
        # We set the range after all imports are done
        # as importing stuff in Houdini touches the frame range for some reason

        montage = self._task.get_shot().get_montage()
        start_frame, end_frame = montage.get_scene_range()

        utils.set_frame_range(start_frame, end_frame)

        #Add the project thumbnail as a background image
        #Add the tasks info as text (PROJECT>FILM>SEQ>SHOT)

        project_name = self.root().project().name()
        shot = self._task.get_shot()
        shot_info_text = ' > '.join((project_name, shot.get_film().name(), shot.get_sequence().name(), shot.name()))

        smks_flow = self.root().session().get_actor("SmksFlow")
        project_thumbnail_path = smks_flow.get_project_settings(project_name)['thumbnail']

        background_text = utils.add_background_text(shot_info_text)
        utils.add_background_image(project_thumbnail_path,parent_path=background_text.path())

        # Save and publish
        worker.set_progress(steps - 1, steps, "Saving scene")
        utils.save_file(file_path)

        if job.do_publish.get():
            file.do_publish("Initialized", job.do_validate.get())

        worker.set_progress(steps, steps, "Done !")

    def ingest_input(self, ipt):
        """
        Ingests given input in houdini
        :param ipt: input file
        """
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        name = self.get_name_from_input(ipt)
        scale = 0.1

        if isinstance(ipt, ProductRefInput):
            ipt = ipt.product.get()

        # Checking if it is a Gpu Cache
        if type(ipt) is AssetActorInput:
            actor = ipt.actor.get_actor()
            if isinstance(actor, MayaGPUCacheActor):
                ipt = actor
                # Set the scale to 0.1 for Gpu Caches

            elif isinstance(actor, MayaLayoutActor):
                # Here we get the Gpu Cache and connect it to the its related node imported from actor layout baked
                gpu = ipt.actor.get_actor(MayaGPUCacheActor.type_name())
                ipt = actor
                alembic_node = utils.import_alembic_archive(gpu.get_direct_read_path(), name=name,
                                                            obj_node=self.layout_archive)

                actor_layout_node = utils.get_node(name + "_locator")

                alembic_node.setInput(0, actor_layout_node)

        fp = ipt.get_direct_read_path()
        ext = os.path.splitext(fp)[-1]

        # Import Alembics and Alembic archives
        if ext == ".abc":
            alembic_group_node = utils.get_alembic_group()

            if isinstance(ipt, CameraBaked):
                utils.import_alembic_archive(fp, name)

            elif isinstance(ipt, MayaActorLayoutBaked):
                self.layout_archive = utils.import_alembic_archive(fp, name)

            else:
                utils.import_alembic(fp, name, alembic_group_node, scale)

        # Import FBXs
        elif ext == ".fbx":
            utils.import_fbx(fp, name)

        elif isinstance(ipt, SceneDescriptionJson):
            ipt.read_and_apply(HoudiniSceneDescription
                               )
        else:
            return

    def arrange_scene(self):
        """
        Arranges the scene with the Houdini Fx workflow
        Mainly used after ingesting inputs
        """
        from smks_studio.flow.common.dcc_scripts.houdini import utils
        import hou

        # Clean scene and arrange layout
        alembic_group_node = hou.node("/obj/{}".format(utils.ALEMBIC_GROUP_NAME))
        if alembic_group_node:
            merge_node = utils.get_alembic_merge_node()
            abc_transform_list = [node for node in alembic_group_node.children() if node.type().name() == "xform"
                                  and not node.name() == utils.ALEMBIC_MERGE_NAME]
            utils.merge_nodes(abc_transform_list, merge_node, "Alembics_Merge")
            utils.arrange_layout(alembic_group_node)

        fbx_list = [node for node in hou.node("/obj").children() if node.type().name() == "subnet"
                    and not node.name() == utils.FBX_GROUP_NAME]
        if fbx_list:
            # group imported FBXs in a single subnet
            fbx_group = utils.get_fbx_group()
            utils.parent(fbx_list, fbx_group)
            utils.arrange_layout(fbx_group)

        utils.arrange_layout()

    def get_name_from_input(self, ipt):
        """
        Gets the name that will be the node name for this input in houdini.
        :param ipt: input
        :return: name
        :rtype: str
        """
        name = ipt.name()
        if isinstance(ipt, ProductRefInput):
            namespace = ipt.namespace.get()

            if namespace and "," not in namespace:
                name = namespace

        return name

    def pre_build_work(self):
        """
        Function called before the build method
        Here we take the inputs of animation task and add all GPU Actors found in the FXTask inputs
        """
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked, MayaActorAnimBaked
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.shot.anim.camera import CameraTask
        from smks_studio.flow.burrow.products.maya.baked import CameraBaked

        # Get GPU cache and layout actors
        anim_task = self._task.get_shot().get_task_of_type(AnimTask)

        # We need an animation task to continue
        if anim_task:
            anim_inputs = anim_task.inputs
            for ipt in anim_inputs.mapped_items():

                if type(ipt) is AssetActorInput:
                    if ipt.actor.get() == MayaGPUActor.type_name() or ipt.actor.get() == MayaLayoutActor.type_name():
                        imported = self._task.inputs.add_input_from_asset(ipt.asset.get(), ipt.cast_id.get())
                        imported.actor.set(ipt.actor.get())

            # Get scene description, actor layout baked and actor anim baked
            anim_outputs = anim_task.outputs
            for opt in anim_outputs.mapped_items():
                if isinstance(opt, SceneDescriptionJson) or \
                        isinstance(opt, MayaActorLayoutBaked) or \
                        isinstance(opt, MayaActorAnimBaked):
                    self._task.inputs.add_input_from_product(opt)

        # Get camera
        camera_task = self._task.get_shot().get_task_of_type(CameraTask)

        if camera_task:
            cam_outputs = camera_task.outputs
            for opt in cam_outputs.mapped_items():
                if isinstance(opt, CameraBaked):
                    self._task.inputs.add_input_from_product(opt)

    def get_montage(self):
        return self._shot.montage







