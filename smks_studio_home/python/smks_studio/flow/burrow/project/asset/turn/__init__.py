import tempfile

from kabaret import flow

from smks_kabaret.flow import (
    SmksObject,
    SmksMap,
    SmksAction,
    GenericRemoveFromMapAction,
    SmksRelative,
)
from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.products.images import SendAssetToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.products.maya.render import RibProduct
from smks_studio.flow.burrow.project.asset.turn.render import (
    BlenderTurnSubmitGroup,
    MayaTurnSubmitGroup,
)
from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.burrow.work_files.shading import RenderSetChoicesMeta
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.work_files.nuke import NukeWork
from smks_studio.flow.common.dispatcher.submit import DispatcherSubmitGroup
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class TurnScene(Work):
    _turn = flow.Parent()
    _task = flow.Parent(3)
    _asset = flow.Parent(5)

    render_set = flow.StringParam()
    work_file = flow.StringParam()

    submit = SmksRelative(default_type=flow.Action).ui(hidden=True)

    def get_child_relative_oid(self, relation):
        """Used for SmksRelative to forward the submit action"""
        if relation is self.__class__.submit and hasattr(
            self._turn.dispatcher, "submit"
        ):
            return self._turn.dispatcher.submit.oid()
        return None

    def load(self):
        pass


class RibTurnProduct(RibProduct):
    _parent = flow.Parent()

    def pre_make_product(self):
        self.main_source.set(self._parent.file)


class MayaTurnScene(TurnScene, MayaWork):
    ICON = "maya"

    rib_product = flow.Child(RibTurnProduct)

    def get_environment_namespace(self):
        return "Lighting"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()

        # Get the render set
        if self.render_set.get():
            default_render_set = self.render_set.get()
        else:
            default_render_set = (
                self.root()
                .project()
                .settings.shading.get_render_set_for(self.name(), "maya")
            )
        render_set = self.get_global_resources().maya_render_sets.get_mapped(
            default_render_set
        )

        # Get work scene
        work_scene = self._task.works.get_mapped(self.work_file.get())
        maya_utils.open_scene(work_scene.get_direct_read_path())
        bksn_name = self._asset.get_bksn_set_name()

        if len(maya_utils.cmds.ls(bksn_name)) == 0:
            raise Exception("No {} group in the scene, can't export".format(bksn_name))

        with tempfile.TemporaryFile() as temp:
            # Export work BKSN
            temp_ma = "{}.mb".format(temp.name)

            maya_utils.export_scene(temp_ma, objects=[bksn_name])

            # Open render set and import work
            maya_utils.open_scene(render_set.path())
            maya_utils.import_file(temp_ma)

        # Save the scene
        work_path = self.file.working_path()
        maya_utils.save_scene(scene_filename=work_path)

        # Publish if needed
        if job.do_publish.get():
            self.file.do_publish(
                job.publish_message.get() or "Build Work", job.do_validate.get()
            )

        # Validate
        self.file.do_validate_last_version()


class BlenderTurnScene(TurnScene, BlenderWork):
    ICON = "blender"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.burrow.project.asset.shading import ShadingBlenderProduct

        import bpy

        # Ensure it's versioned
        self.file.add_to_versioning()

        # Open the render set
        if self.render_set.get():
            default_render_set = self.render_set.get()
        else:
            default_render_set = (
                self.root()
                .project()
                .settings.shading.get_render_set_for(self.name(), "blender")
            )

        render_set = self.get_global_resources().blender_render_sets.get_mapped(
            default_render_set
        )
        bpy.ops.wm.open_mainfile(filepath=render_set.path())

        # Create host collection
        default_collection = blender_utils.create_collection(
            self.default_collection_name()
        )
        blender_utils.set_active_collection(default_collection.name)

        # Reference last published shading blender product
        shading_product = None
        for output_name in self._task.outputs.mapped_names():
            output = self._task.outputs.get_mapped(output_name)
            if isinstance(output, ShadingBlenderProduct):
                shading_product = output.get_direct_read_path()

        blender_utils.reference_external_scene(shading_product, messager=worker.message)

        # Save file
        work_path = self.file.working_path()
        blender_utils.save_scene(work_path, messager=worker.message)

        # Publish if needed
        if job.do_publish.get():
            self.file.do_publish(
                job.publish_message.get() or "Build Work", job.do_validate.get()
            )

        # Validate
        self.file.do_validate_last_version()


class WorkChoice(flow.values.ChoiceValue):
    _task = flow.Parent(4)

    def choices(self):
        from smks_studio.flow.common.task import Task
        task = find_closest_parent_of_type(self, Task)
        return task.works.mapped_names()


class InitializeAssetTurnAction(SmksAction):
    _turn = flow.Parent()  # type: AssetTurn
    _task = flow.Parent(3)

    work_file = flow.Param(None, WorkChoice)
    render_set = flow.Param(
        "", RenderSetChoicesMeta("", use_project_main_dcc_type=True, use_default_value=True)
    )

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            "Initialize the turn scene.\nYou can specify a different render set."
        )
        return super(InitializeAssetTurnAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        # Override the render set if set
        if self.render_set.get():
            self._turn.turn_scene.render_set.set(self.render_set.get())
            self._turn.turn_scene.work_file.set(self.work_file.get())

        # Initialize the turn
        self._turn.turn_scene.initialize_action.run("")

        self._turn.touch()


class SendTurnToProdTracker(SendAssetToProdTracker):
    _product = flow.Parent()
    _task = flow.Parent(4)
    _tasks = flow.Parent(5)
    _asset = flow.Parent(6)
    _project = flow.Parent(8)

    # Since a turn can be rendered with frame step, we don't want to fill with missing frames
    FILL_MISSING_FRAMES = False


class TurnRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendTurnToProdTracker)


class AssetTurn(SmksObject, FolderMixin):
    ICON = "turn"

    # Scenes
    turn_scene = flow.Child(Work).injectable()
    nuke_scene = flow.Child(NukeWork)
    render_folder = flow.Child(TurnRenderProduct)

    # Actions
    initialize = flow.Child(InitializeAssetTurnAction)
    remove = flow.Child(GenericRemoveFromMapAction)

    # Submit related
    dispatcher = flow.Child(DispatcherSubmitGroup).injectable()

    def __init__(self, parent, name):
        super(AssetTurn, self).__init__(parent, name)

    def on_validate(self, file):
        """Hack, used when validating"""
        pass

    def get_folder_from_scene_name_and_render_name(
        self, scene_basename, render_name, create=False
    ):
        """
        Needed for the submitter, returns the render folder
        """
        return self.render_folder.folder

    def _injection_provider(self, _slot_name, default_type):
        main_dcc = self.root().project().settings.global_settings.main_dcc.get()

        if default_type is Work:
            # Return the scene type
            return globals()["{}TurnScene".format(main_dcc.capitalize())]
        elif default_type is DispatcherSubmitGroup:
            # Return the submit group type
            return globals()["{}TurnSubmitGroup".format(main_dcc.capitalize())]


class AddAssetTurnAction(SmksAction):
    """
    Create a new turn, allow to specify a work file and a different render set
    """

    _turns = flow.Parent()
    turn_name = flow.Param("new_turn")
    work_file = flow.Param(None, WorkChoice)
    render_set = flow.Param(
        "", RenderSetChoicesMeta("", use_project_main_dcc_type=True, use_default_value=False)
    )

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new turn.\nYou can specify a different render set.")
        return super(AddAssetTurnAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        # Create the turn and set its type
        turn = self._turns.add(self.turn_name.get())

        # Override the render set if needed
        if self.render_set.get():
            turn.turn_scene.render_set.set(self.render_set.get())
            turn.turn_scene.work_file.set(self.work_file.get())

        # Initialize the turn
        turn.turn_scene.initialize_action.run("")

        self._turns.touch()


class AssetTurns(SmksMap, FolderMixin):
    """
    Map of turns
    """

    ICON = "turn"
    DEFAULT_TURNS = ["intern", "client"]
    add_turn = flow.Child(AddAssetTurnAction)

    def __init__(self, parent, name):
        super(AssetTurns, self).__init__(parent, name)
        self.ensure_default_turns()

    def ensure_default_turns(self):
        """
        Ensure that some default turns are created at construction time
        """
        current_turns = self.mapped_names()

        for default_turn in self.DEFAULT_TURNS:
            if default_turn not in current_turns:
                self.add(default_turn)

    @classmethod
    def mapped_type(cls):
        return AssetTurn

    def columns(self):
        return ["Name", "Initialized", "Render set", "Work file"]

    def path_basename(self):
        return "TURNS"

    def _fill_row_cells(self, row, item):
        if not isinstance(item, self.mapped_type()):
            return
        row["Name"] = item.name()
        row["Initialized"] = "Yes" if item.turn_scene.file.is_initialized() else "No"
        row["Render set"] = item.turn_scene.render_set.get() or "not set"
        row["Work file"] = item.turn_scene.work_file.get() or "not set"
