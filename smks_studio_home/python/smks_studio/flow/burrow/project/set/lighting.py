from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.project.set import SetDressTask
from smks_studio.flow.burrow.project.shot import MayaConfoRenderTask, ShotProductTask
from smks_studio.flow.common.task.input import CastingInputs


class AddSetDressInputs(SmksAction):
    _set = flow.Parent(4)
    _task = flow.Parent(2)

    def add_anim_inputs(self):
        set_dress_task = self._set.get_task_of_type(SetDressTask)

        if set_dress_task:
            for product in set_dress_task.products.mapped_items():
                self._task.send_product_to_task(product, task_types=[type(self._task)])

        self._task.inputs.touch()

    def run(self, button):
        self.add_anim_inputs()


class BaseCastingLightingInputs(CastingInputs):
    add_set_dress_inputs = flow.Child(AddSetDressInputs)


class MayaConfoRenderSetTask(MayaConfoRenderTask):
    inputs = copy_child(ShotProductTask.inputs, BaseCastingLightingInputs).ui(
        show_filter=True
    )
