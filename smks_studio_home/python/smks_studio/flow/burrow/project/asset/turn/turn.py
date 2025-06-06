import os.path
import threading
import time

from kabaret import flow
from smks_kabaret.flow import SmksConnection, indexed_relation, SmksAction, SmksMap, SmksRelative
from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.products.images import SendAssetToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderFolder, RenderVideo
from smks_studio.flow.burrow.project.dispatcher import DispatcherTaskMixin
from smks_studio.flow.burrow.project.settings import MainDCCChoice
from smks_studio.flow.burrow.work_files.shading import MayaRenderSetChoice
from smks_studio.flow.common.file.nuke import NukeScript
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work, InitializeWorkAction
from smks_studio.utils.color import GREEN_BUTTON_COLOR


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


class TurnSourceChoice(flow.values.ChoiceValue):
    task = flow.Parent(3)

    def choices(self):
        return self.get_sources()

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.sources_dict = {}

    def get_sources(self):
        from smks_studio.flow.burrow.project.asset.mod import ModTask, MayaModAlembic
        from smks_studio.flow.burrow.project.asset.rig import RigTask, MayaAnimActor
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask, MayaRenderActor
        task = self.task
        sources = []
        product_source = None
        if isinstance(task, ModTask):
            product_source = task.get_product_of_type(MayaModAlembic)
        if isinstance(task, RigTask):
            product_source = task.get_product_of_type(MayaAnimActor)
        if isinstance(task, MayaShadingTask):
            product_source = task.get_product_of_type(MayaRenderActor)

        if product_source:
            sources.append(product_source.name())
            self.sources_dict[product_source.name()] = product_source
        sources.append(task.get_default_work().name())
        self.sources_dict[task.get_default_work().name] = task.get_default_work()

        return sources

    def get_source(self):
        value = self.get()
        return self.sources_dict.get(value)


class InitializeAssetTurnAction(InitializeWorkAction):

    turns = flow.Parent(2)  # type: AssetTurns
    publish = flow.SessionParam(True).ui(hidden=True, editable=False)
    make_prod_ready = flow.SessionParam(False).ui(hidden=True, editable=False)

    source = SmksRelative()  # type: TurnSourceChoice
    render_set = flow.Param(
        "", MayaRenderSetChoice
    ).ui(placeholder="Default Render Set if Empty", tooltip="Scene stuff which will be used to render the turn")

    def get_child_relative_oid(self, relation):
        if relation is InitializeAssetTurnAction.source:
            return self.turns.add_turn.source.oid()

    def run(self, button):
        if button is self.CANCEL:
            return
        # Override the render set if set
        self._work.render_set.set(self.render_set.get_render_set())
        self._work.main_source.set(self.source.get_source())

        # Initialize the turn
        super(InitializeAssetTurnAction, self).run(button)


class SendTurnToProdTracker(SendAssetToProdTracker):

    _turn = flow.Parent()  # type: AssetTurn

    def get_render_folder(self):
        return self._turn.render_folder

    def get_render_movie(self):
        return self._turn.movie


class AssetTurn(Work, DispatcherTaskMixin):
    ICON = "turn"
    TYPENAME = "Turn"

    # Scenes
    render_set = indexed_relation(SmksConnection(), 1).ui(editable=False)
    initialize_action = flow.Child(InitializeAssetTurnAction).ui(label="Initialize...", hidden=True)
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

    def get_environment_namespace(self):
        return self._task.get_environment_namespace() + ";Lighting"

    def get_prod_tracker_render_id(self):
        try:
            return self.get_task().get_prod_tracker_render_id()
        except AttributeError:
            task = self.get_task()
            render_task_name = task.task_tracker.tracked_task_names()[-1]
            task_status = task.task_tracker.get_tracked_task(render_task_name)
            task_status.connect_to_prod_tracker()

            return task_status.get_prod_tracker_id()

    def get_prod_tracker_id(self):
        return self.get_task().get_prod_tracker_id()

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
        self.render_folder._basename.set(self.get_entity().name() + "_Rendered_{}_TURN".format(self.name()))
        self.movie._basename.set(self.get_entity().name() + "_Rendered_{}_TURN".format(self.name()))
        return self.render_folder


class AddAssetTurnAction(SmksAction):
    """
    Create a new turn, allow to specify a work file and a different render set
    """

    _turns = flow.Parent()  # type: AssetTurns
    turn_name = flow.Param("new_turn")  # type: flow.values.Value
    source = flow.Param(None, TurnSourceChoice)  # type: TurnSourceChoice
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
        turn.main_source.set(self.source.get_source())

        if self.render_set.get():
            turn.render_set.set(self.render_set.get_render_set())

        # Initialize the turn
        turn.initialize(do_publish=True, make_prod_ready=False)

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

    def get_default_turn(self):
        return self.get_mapped("intern")

    def get_mapped_type(self, mapped_name):
        from .maya import MayaTurn
        main_dcc = self.root().project().settings.global_settings.main_dcc.get()
        if main_dcc == MainDCCChoice.MAYA:
            return MayaTurn
        return AssetTurn

    def columns(self):
        return ["Name", "Initialized", "Render set", "Source"]

    def path_basename(self):
        return "TURNS"

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Initialized"] = "Yes" if item.file.is_initialized() else "No"
        render_set = item.render_set.get()
        row["Render set"] = render_set.name() if render_set else "not set"
        main_source = item.main_source.get()
        row["Source"] = main_source.name() if main_source else "not set"


class CreateTurnAction(SmksAction):

    ICON = "turn"

    _mod = flow.Parent(2)
    _task = flow.Parent(4)  # type: ProductTask

    DEFAULT_MESSAGE = ("Create turn and send it to deadline<br>"
                       "<font color='orange'>If you choose a product as the source and you just generated it, "
                       "wait for it to finish generating before generating the turn</font>")
    CREATE_N_SUBMIT = "Create & Submit Rendering"
    CREATE_N_OPEN = "Create & Open Turn"

    source = SmksRelative()
    render_set = flow.Param("", MayaRenderSetChoice).ui(placeholder="If empty, the default set will be used")
    override_existing = flow.BoolParam(False).ui(
        tooltip="If checked, the turn scene will be reinitialized, otherwise it update the existing scene"
    )
    filling_score = flow.Param(85).ui(
        label="Filling Score (%)",
        tooltip="The amount of presence of the asset in the camera view (in %)"
    )

    submit_group = SmksRelative(default_type=flow.Object).ui(hidden=True)
    sequence_settings = SmksRelative(default_type=flow.Object).ui(label="Range")

    def __init__(self, parent, name):
        super(CreateTurnAction, self).__init__(parent, name)
        self._current_job = None
        self._current_thread = None

    def get_turn(self):
        return self._task.turns.get_mapped("intern")

    def get_task(self):
        return self._task

    def _save_before_turn(self):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        modifications = maya_utils.cmds.dgmodified() or []
        if modifications and len(modifications) > 1:
            maya_utils.save_scene()

    def get_buttons(self):
        super(CreateTurnAction, self).get_buttons()
        turn = self._task.turns.get_mapped("intern")
        turn.render_set.set(self.render_set.get_render_set())
        return [
            self.CANCEL,
            self.make_button(
                button_text=self.CREATE_N_OPEN, button_icon=turn.edit.get_ui_icon(),
                button_background=GREEN_BUTTON_COLOR, button_foreground="white"
            ),
            self.make_button(
                button_text=self.CREATE_N_SUBMIT, button_icon=self.submit_group.submit.get_ui_icon(),
                button_background=GREEN_BUTTON_COLOR, button_foreground="white"
            )
        ]

    def get_child_relative_oid(self, relation):
        if relation is CreateTurnAction.submit_group:
            return self.get_turn().submit_group.oid()
        if relation is CreateTurnAction.sequence_settings:
            return self.get_turn().submit_group.submit.sequence_settings.oid()
        if relation is CreateTurnAction.source:
            return self.get_task().turns.add_turn.source.oid()

    def init_n_submit(self, button=""):
        from smks_studio.flow.supa_nexus.dpa.file.product import Product
        time.sleep(2)

        turn = self._task.turns.get_mapped("intern")
        source = self.source.get_source()
        turn.main_source.set(source)
        # Wait source running job if any, to have the latest version of the source
        if isinstance(source, Product):
            source.make_product_jobs.wait_current_job()
        update = os.path.isfile(turn.file_path()) and not self.override_existing.get()
        self._current_job = turn.initialize(update=update, force=True)
        self._current_job.do_publish.set(True)
        self._current_job.wait(timeout=-1 if not os.path.isfile(turn.file_path()) else 12)

        if button == self.CREATE_N_OPEN:
            turn.file.maya_edit.run(turn.file.maya_edit.OK)
            self.logger.info(
                "Turn has been successfully created, opening Maya..."
            )
        if button == self.CREATE_N_SUBMIT:
            self._current_job.wait(timeout=10)
            self.submit_group.submit.run(self.submit_group.submit.OK)
            self.logger.info(
                "Turn has been successfully created, the submission is running, "
                "you can open the scene to check"
                "\naction_oid:{}".format(
                    turn.file.maya_edit.oid()
                )
            )

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        if button == self.CANCEL:
            return

        turn = self._task.turns.get_mapped("intern")
        turn.render_set.set(self.render_set.get_render_set())
        turn.main_source.set(self._mod)
        turn.filling_score.set(self.filling_score.get())

        self._current_thread = threading.Thread(target=self.init_n_submit, args=[button])
        self._save_before_turn()
        self._current_thread.start()
