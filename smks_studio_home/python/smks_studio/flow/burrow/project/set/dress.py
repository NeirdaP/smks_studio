from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.work_files.maya import MayaWork

from smks_studio.flow.common.task.input import WithCastingInputs
from smks_studio.flow.common.task.product_task import ProductTask


class SetProductTask(ProductTask):
    inputs = copy_child(ProductTask.inputs, WithCastingInputs).ui(
        show_filter=True
    )  # type: WithCastingInputs


class SetDressTask(SetProductTask):
    TYPENAME = "SetDress"
    TASK_SHORT_TYPE = "SDR"
    ICON = "set"

    def available_work_types(self):
        return [MayaWork]

    @classmethod
    def enabled_casting_actor_types(cls):
        from smks_studio.flow.burrow.project.asset import MayaLayoutActor, MayaGPUActor
        from smks_studio.flow.burrow.project.asset.setup import MayaAnimActor
        from smks_studio.flow.burrow.project.asset.actors import MayaGeoActor

        return [MayaAnimActor, MayaGeoActor, MayaLayoutActor, MayaGPUActor]
