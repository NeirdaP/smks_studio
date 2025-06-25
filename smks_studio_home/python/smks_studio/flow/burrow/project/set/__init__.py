import getpass
import logging
from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.flow.user import UserType
from smks_studio.flow.burrow.project.admin import ConnectToProdTrackerAction
from smks_studio.flow.burrow.project.casting import Casting
from smks_studio.flow.burrow.project.asset import PackValue
from smks_studio.flow.burrow.project.set.set_dress import SetDressTask, SetProductTask
from smks_studio.flow.burrow.project.set.lighting import MayaConfoRenderSetTask
from smks_studio.flow.burrow.project.shot import MayaConfoRenderTask, MayaLightingTask
from smks_studio.flow.burrow.project.shot.lighting import MayaSetLightingTask
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.common.task.tasks import Tasks
from smks_studio.flow.common.entity import Entity, EntityWithCastingAndMontage
from smks_studio.flow.common.task.tasks import AddTask
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.burrow.project.casting import CastInShots, CastInSequences
from smks_kabaret.flow import indexed_relation


class SetTasks(Tasks):
    TASK_COLORS = {
        SetDressTask.TYPENAME: (142, 155, 69, 255),
        MayaConfoRenderTask.TYPENAME: (91, 69, 155, 255),
        MayaSetLightingTask.TYPENAME: (155, 69, 154, 255),
    }

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(Title=task.name()))


class SetCasting(Casting):
    pass


class ChangePack(SmksAction):
    from smks_kabaret.flow import SmksRelative
    _set = flow.Parent()
    _sets = flow.Parent(2)
    pack = SmksRelative()

    ICON = "package"

    def get_child_relative_oid(self, relation):
        if relation is ChangePack.pack:
            # be sure to use correctly class attributes cause it refer to the Relation
            return self._sets.add_task.pack.oid()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return
        else:
            self._set.change_pack(self.pack.get())
            self._set.root().project().sets.touch()


class SetSourcesFolder(Browser):
    set = flow.Parent()

    def get_root_path(self):
        return self.set.path() + '/' + self.name()


class Set(EntityWithCastingAndMontage):
    ICON = "set"
    TYPENAME = "Set"
    ASSET_SHORT_TYPE = "SETS"

    AVAILABLE_TASK_TYPES = {
            SetDressTask.TYPENAME: SetDressTask,
            MayaConfoRenderSetTask.TYPENAME: MayaConfoRenderSetTask,
            MayaSetLightingTask.TYPENAME: MayaSetLightingTask,
        }

    TASKS_ORDER = {
        SetDressTask: 50,
        MayaConfoRenderSetTask: 55,
        MayaSetLightingTask: 60,
    }

    sources = indexed_relation(flow.Child(SetSourcesFolder), 1)
    casting = flow.Child(SetCasting).ui(show_filter=True)
    pack = flow.Param("").ui(hidden=True)
    tasks = flow.Child(SetTasks).ui(inline_view=True, expanded=True, default_height=100)
    _film = flow.Parent(2)
    change_pack_action = flow.Child(ChangePack).ui(
        label="Change Pack",
        hidden=True
    )
    connect_to_prod_tracker_action = flow.Child(ConnectToProdTrackerAction).ui(hidden=True)

    with flow.group("Related Shots and Sequences"):
        cast_in_shots = flow.Child(CastInShots)
        cast_in_sequences = flow.Child(CastInSequences)

    def __init__(self, parent, name):
        super(Set, self).__init__(parent, name)

        # Create SetDress task by default
        if not self.tasks.has_mapped_name(SetDressTask.TYPENAME):
            self.get_task_of_type(SetDressTask, create=True)

    def get_casting(self):
        return self.casting
    
    def get_film(self):
        return self._film

    def get_task_order(self, task):
        return self.TASKS_ORDER.get(task.__class__, 50) + (
            1 if "confo" in task.name().lower() else 0
        )

    def is_sequence(self):
        return False

    def files_prefix(self):
        return "{}_ST_{}".format(self.root().project().name(), self.name())

    def available_task_types(self):
        return self.AVAILABLE_TASK_TYPES

    def get_bake_output_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        return MayaAlembicBaked.SET_NAME

    def get_gpu_controller_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor
        return MayaGPUActor.CONTROLLER_SET_NAME

    def get_bksn_set_name(self):
        return "BKSN"

    def reset_tasks_types(self):
        for name in self.tasks.mapped_names():
            type_ = self.AVAILABLE_TASK_TYPES.get(name, SetProductTask)
            self.tasks.change_type(name, type_)

    def clean_tasks(self):
        self.reset_tasks_types()
        self.tasks.reset_task_order()
        for name in self.tasks.mapped_names():
            if name == "Actorize":
                continue

            type_ = self.tasks.get_mapped_type(name)
            if type_ is SetProductTask or not issubclass(type_, SetProductTask):
                self.tasks.remove(name)

    def change_pack(self, pack_name):
        project = self.root().project()
        self.pack.set(pack_name)
        if self.is_connected():
            prod_tracker = project.production_tracker_client()
            if pack_name == project.name():
                pack_name = ""
            prod_tracker.change_pack(self.name(), pack_name)

    def connect_to_prod_tracker(self):
        project = self.root().project()
        prod_tracker = self.root().project().production_tracker_client()

        prod_tracker_set_type_name = project.admin.asset_types.set.get()
        prod_tracker_set = prod_tracker.ensure_asset_exists(self.name(), prod_tracker_set_type_name,
                                               episode_name=self.pack.get() or None)
        self.set_prod_tracker_id(prod_tracker_set["id"])
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug(f"Successfully connected asset '{self.name()}' to prod tracker")
        # Also connect all tasks of asset
        for task in self.tasks.mapped_items():
            try:
                task.connect_to_prod_tracker()
            except Exception as e:
                self.logger.debug(f"Cannot connect {task.name()} to prod tracker: {str(e)}")

        casting_dict = {}  # group id with number of occurrences"
        for item in self.casting.mapped_items():
            item_id = item.casted.get().get_prod_tracker_id()
            if item_id:
                if item_id in casting_dict:
                    casting_dict[item_id] = casting_dict[item_id] + 1
                else:
                    casting_dict[item_id] = 1

        casting_kitsu = []  # format information for kitsu
        for key in casting_dict.keys():
            casting_kitsu.append({"asset_id": key, "nb_occurences": casting_dict[key]})

        try:
            prod_tracker.set_casting(prod_tracker_set, casting_kitsu)
        except Exception as e:
            self.logger.debug(e)

        self.touch()


class AddSet(AddTask):
    ICON = "add"
    CANCEL, OK, OK_N_KEEP_GOING = "Cancel", "Add set", "Add set and keep going"
    CHARACTER_LIMIT = 16
    DEFAULT_MESSAGE = f"Create Set\nCharacter limit: {CHARACTER_LIMIT}"
    _sets = flow.Parent()
    task_type = flow.Param("").ui(hidden=True)
    task_name = flow.Param("beach").ui(label="Set Name")
    pack = flow.Param("", PackValue).ui(tooltip="Define specific pack for this asset, \n"
                                                "for now, existing packs corresponds to films,\n"
                                                "set it to the name of the project if you don't want "
                                                "to assign it to a specific pack")

    def get_label(self):
        return "set"

    def run(self, button):
        if button is self.CANCEL:
            return
        if len(self.task_name.get()) > self.CHARACTER_LIMIT:
            self.set_error_message(f"Set name can't have more than {self.CHARACTER_LIMIT} characters")
            return self.get_result(close=False)

        added_set = self._sets.add(self.task_name.get())  # type: Set
        added_set.montage.set_montage_range(1, 1)
        added_set.montage.simulation_preroll.set(0)
        added_set.ensure_path_exists()
        self._sets.touch()

        if button is self.OK_N_KEEP_GOING:
            return self.get_result(close=False)


class SyncFromProdTracker(ProdTrackerAction):
    """
    Synchronize all the set from the production tracker
    """
    _sets = flow.Parent()  # type: Sets
    _running = flow.Param()
    only_missing = flow.BoolParam(True)

    USER_RESTRICTION = UserType.SUP
    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"
    FORCE = "Force Synchro"

    PROD_TRACKER_SET_TYPES = {
        "Set": Set
    }

    def __init__(self, parent, name):
        super(SyncFromProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self._running.get():
            self.set_warning_message(
                "Synchronizing is currently running by %s" % self._running.get())
            return [self.CANCEL, self.FORCE]
        return super(SyncFromProdTracker, self).get_buttons()

    def synchronize_from_prod_tracker(self):
        import time

        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.prod_tracker')
        self._running.set(self.root().session().cmds.Flow.current_user()["account_name"])

        prod_tracker_sets = prod_tracker.get_sets()

        max = float(len(prod_tracker_sets))
        for i, set in enumerate(prod_tracker_sets):
            if i % 20 == 0:
                self._sets.touch()
                time.sleep(1)

            name = set['name']
            logger.info(
                "Synchronizing from prod tracker %r \nprogress:%s" % (name, 100 * (i + 1) / max))
            try:
                if not self._sets.has_mapped_name(name):
                    continue

                set_object = self._sets.get_mapped(name)
                set_object._prod_tracker_id.set(set['id'])

                set_object.update_from_prod_tracker()
                set_object.assigned.update_from_prod_tracker()
            except Exception as e:
                logger.warning(f"Cannot update info from production tracker to Kabaret for set {name}: {e}")

        for set in self._sets.mapped_items():
            set.clean_tasks()

        logger.info("Update from production tracker ended !")

        self._running.set("")
        self._sets.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        self._sync_process = threading.Thread(
            target=self.synchronize_from_prod_tracker,
        )
        self._sync_process.start()

    def _fill_ui(self, ui):
        super(SyncFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


class Sets(Tasks):
    ICON = "set"
    FOLDER = "SHOTS"

    add_task = flow.Child(AddSet).ui(label="Add Set")

    @classmethod
    def mapped_type(cls):
        return Set

    def available_task_types(self):
        """
        Available set type (not task) when calling add_task
        """
        return {
            Set.TYPENAME: Set,
        }

    def columns(self):
        columns = super(Sets, self).columns()
        columns.extend(["Pack", "Connected"])
        return columns

    def _fill_row_cells(self, row, task):
        from smks_studio.utils import color
        super(Sets, self)._fill_row_cells(row, task)
        if task.is_connected():
            message = "<font color={}>Yes<font/>".format(color.VALID_COLOR)
        else:
            message = "<font color={}>No<font/>".format(color.SECONDARY_COLOR)

        row["Pack"] = task.pack.get()
        row["Connected"] = message

    def _fill_row_style(self, style, task, row):
        style["Title_icon"] = ("icons.flow", task.ICON)
