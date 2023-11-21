from kabaret import flow

from smks_studio.flow.burrow.project.casting import Casting
from smks_studio.flow.burrow.project.asset import ActorizationTask
from smks_studio.flow.burrow.project.set.set_dress import SetDressTask
from smks_studio.flow.burrow.project.set.lighting import MayaPreLightingSetTask
from smks_studio.flow.burrow.project.shot import MayaPreLightingTask, MayaLightingTask
from smks_studio.flow.burrow.project.shot.lighting import MayaSetLightingTask
from smks_studio.flow.common.task.tasks import Tasks
from smks_studio.flow.common.entity import Entity, EntityWithMontage
from smks_studio.flow.common.task.tasks import AddTask


class SetTasks(Tasks):

    TASK_COLORS = {
        SetDressTask.TYPENAME: (142, 155, 69, 255),
        MayaPreLightingTask.TYPENAME: (91, 69, 155, 255),
        MayaSetLightingTask.TYPENAME: (155, 69, 154, 255),
        ActorizationTask.TYPENAME: (78, 78, 78, 255)
    }

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(Title=task.name()))


class SetCasting(Casting):
    pass


class Set(EntityWithMontage):
    ICON = "set"
    TYPENAME = "Set"
    ASSET_SHORT_TYPE = "SETS"

    TASKS_ORDER = {
        SetDressTask: 50,
        MayaPreLightingSetTask: 55,
        MayaSetLightingTask: 60,
        ActorizationTask: 70
    }

    casting = flow.Child(SetCasting).ui(show_filter=True)
    tasks = flow.Child(SetTasks).ui(inline_view=True, expanded=True, default_height=100)
    _film = flow.Parent(2)

    def __init__(self, parent, name):
        super(Set, self).__init__(parent, name)

        # Must define task_types as an attribute
        self.task_types = {
            "SetDress": SetDressTask,
            "PreLighting": MayaPreLightingSetTask,
            "Lighting": MayaSetLightingTask,
        }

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
        return self.task_types

    def get_bake_output_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        return "{}{}".format(self.name(), MayaAlembicBaked.SET_SUFFIX)

    def get_gpu_controller_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor
        return "{}{}".format(self.name(), MayaGPUActor.CONTROLLER_SET_SUFFIX)

    def get_bksn_set_name(self):
        return "{}_BKSN".format(self.name())


class AddSet(AddTask):
    ICON = "add"
    CANCEL, OK, OK_N_KEEP_GOING = "Cancel", "Add set", "Add set and keep going"

    _sets = flow.Parent()
    task_type = flow.Param("").ui(hidden=True)
    task_name = flow.Param("beach").ui(label="Set Name")

    def get_buttons(self):
        self.message.set("Create a new set")
        return [self.CANCEL, self.OK, self.OK_N_KEEP_GOING]

    def run(self, button):
        if button is self.CANCEL:
            return
        added_set = self._sets.add(self.task_name.get())
        added_set.montage.set_montage_range(1, 1)
        added_set.montage.simulation_preroll.set(0)

        self._sets.touch()

        if button is self.OK_N_KEEP_GOING:
            return self.get_result(close=False)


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

    def _fill_row_style(self, style, task, row):
        style["Title_icon"] = ("icons.flow", task.ICON)
