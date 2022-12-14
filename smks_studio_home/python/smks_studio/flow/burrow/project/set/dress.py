from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorAnimBaked,
    MayaActorGPUBaked,
)
from smks_studio.flow.burrow.project.shot.anim import (
    ExportAnimData,
    BakeGroup,
    ExportAnimDataJobs,
)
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

    with flow.group("Export Anim Data"):
        export_anim_data = flow.Child(ExportAnimData)
        actors_to_bake = flow.Child(BakeGroup)
        export_anim_data_jobs = flow.Child(ExportAnimDataJobs)

    def available_work_types(self):
        return [MayaWork]

    def available_product_types(self):
        return [
            MayaActorAnimBaked,
            MayaActorGPUBaked,
        ]

    @classmethod
    def enabled_casting_actor_types(cls):
        from smks_studio.flow.burrow.project.asset import MayaLayoutActor, MayaGPUActor
        from smks_studio.flow.burrow.project.asset.setup import MayaAnimActor
        from smks_studio.flow.burrow.project.asset.actors import MayaGeoActor

        return [MayaAnimActor, MayaGeoActor, MayaLayoutActor, MayaGPUActor]
