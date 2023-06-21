import os.path

from kabaret import flow
from smks_kabaret.flow import SmksConnection, indexed_relation, SmksAction, SmksMap
from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.products.images import SendAssetToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderFolder, RenderVideo
from smks_studio.flow.burrow.project.settings import MainDCCChoice
from smks_studio.flow.burrow.work_files.shading import MayaRenderSetChoice
from smks_studio.flow.common.file.nuke import NukeScript
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work, InitializeWorkAction


class WorkChoice(flow.values.ChoiceValue):
    _task = flow.Parent(4)

    def choices(self):
        from smks_studio.flow.common.task import Task
        task = find_closest_parent_of_type(self, Task)
        return task.works.mapped_names()

    def get_work(self):
        from smks_studio.flow.common.task import Task
        value = self.get()
        task = find_closest_parent_of_type(self, Task)
        if not value:
            return task.get_default_work()
        return task.works.get_mapped(value)


class InitializeAssetTurnAction(InitializeWorkAction):

    publish = flow.SessionParam(True).ui(hidden=True, editable=False)
    validate = flow.SessionParam(False).ui(hidden=True, editable=False)

    work_file = flow.Param("", WorkChoice)  # type: WorkChoice
    render_set = flow.Param(
        "", MayaRenderSetChoice
    ).ui(placeholder="Default Render Set if Empty", tooltip="Scene stuff which will be used to render the turn")

    def run(self, button):
        if button is self.CANCEL:
            return

        # Override the render set if set
        self._work.render_set.set(self.render_set.get_render_set())
        self._work.main_source.set(self.work_file.get_work())

        # Initialize the turn
        super(InitializeAssetTurnAction, self).run(button)


class SendTurnToProdTracker(SendAssetToProdTracker):

    _turn = flow.Parent()  # type: AssetTurn

    def get_render_folder(self):
        return self._turn.render_folder

    def get_render_movie(self):
        return self._turn.movie


class AssetTurn(Work):
    ICON = "turn"

    # Scenes
    render_set = indexed_relation(SmksConnection(), 1)
    initialize_action = flow.Child(InitializeAssetTurnAction).ui(label="Initialize...")
    render_folder = flow.Child(RenderFolder)
    movie = flow.Child(RenderVideo)
    nuke_scene = flow.Child(NukeScript)
    send_to_prod_tracker = flow.Child(SendTurnToProdTracker)

    # Submit related
    # dispatcher = flow.Child(DispatcherSubmitGroup).injectable()

    def __init__(self, parent, name):
        if not self.basename.get():
            self.basename.set(self.get_task().get_default_work_name() + "_TURN")
        super(AssetTurn, self).__init__(parent, name)

    def get_render_file_object(self):
        return self.file

    def path(self):
        return os.path.join(super(AssetTurn, self).path(), self.name())

    def pre_build_work(self):
        super(AssetTurn, self).pre_build_work()
        main_source = self.main_source.get()
        if main_source:
            source_path, ext = os.path.basename(main_source.file_path()).rsplit('.', 1)
            basename = source_path + "_TURN"
            self.basename.set(basename)
            self.file._basename.set(basename)

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        Needed for the submitter, returns the render folder
        """
        self.render_folder._basename.set(self.get_entity().name() + "_Rendered_TURN")
        return self.render_folder


class AddAssetTurnAction(SmksAction):
    """
    Create a new turn, allow to specify a work file and a different render set
    """

    _turns = flow.Parent()  # type: AssetTurns
    turn_name = flow.Param("new_turn")  # type: flow.values.Value
    work_file = flow.Param(None, WorkChoice)
    render_set = flow.Param(
        "", MayaRenderSetChoice
    ).ui(placeholder="Default Render Set if Empty", tooltip="Scene stuff which will be used to render the turn")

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
            turn.render_set.set(self.render_set.get_render_set())
            turn.main_source.set(self.work_file.get_work())

        # Initialize the turn
        turn.initialize(do_publish=True, do_validate=False)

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

    def get_mapped_type(self, mapped_name):
        from .maya import MayaTurn
        main_dcc = self.root().project().settings.global_settings.main_dcc.get()
        if main_dcc == MainDCCChoice.MAYA:
            return MayaTurn
        return AssetTurn

    def columns(self):
        return ["Name", "Initialized", "Render set", "Work file"]

    def path_basename(self):
        return "TURNS"

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Initialized"] = "Yes" if item.file.is_initialized() else "No"
        render_set = item.render_set.get()
        row["Render set"] = render_set.name() if render_set else "not set"
        main_source = item.main_source.get()
        row["Work file"] = main_source.name() if main_source else "not set"
