from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorAnimBaked,
    MayaActorGPUBaked,
)
from smks_studio.flow.burrow.project.shared.data_export import ExportData, BakeGroup, ExportDataJobs
from smks_studio.flow.burrow.work_files.maya.set_dress import MayaSetDressWork
from smks_studio.flow.common.task.input import CastingInputs
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.burrow.project.asset.actors import MayaActor
from smks_kabaret.flow import SmksMap, indexed_relation
from smks_studio.flow.burrow.project.asset import MayaAnimActor, MayaGPUActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.task.status import TaskTracker

class SetRefActors(SmksMap):
    ICON = "actor"

    def columns(self):
        return ["Name", "Type"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.actor.get_actor().type_name()

    def add_actor_input_from_actor_input(self, actor_input):
        actor_ref_input = self.add(actor_input.name(), AssetActorInput)
        actor_ref_input.namespace.set(actor_input.namespace.get())
        actor_ref_input.cast_id.set(actor_input.cast_id.get())
        actor_ref_input.asset.set(actor_input.asset.get())
        actor_ref_input.actor.set(actor_input.actor.get())

    def _fill_row_style(self, style, item, row):
        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            style['Bank_foreground-color'] = (80, 80, 80)


class SetActorInput(AssetActorInput):
    actors = flow.Child(SetRefActors)

    @staticmethod
    def enabled_casting_actor_types():
        return [MayaAnimActor, MayaGPUActor]

    def update_actors_casting(self):
        set_actor = self.actor.get_actor()
        if not set_actor:
            return
        set_actors = [actor for actor in set_actor.actors.mapped_items()]
        for actor in set_actors:
            if not self.actors.has_mapped_name(actor.name()):
                self.actors.add_actor_input_from_actor_input(actor)

        set_actor_names = [actor.name() for actor in set_actors]
        for actor in self.actors.mapped_items():
            if actor.name() not in set_actor_names:
                self.actors.remove(actor.name())


class SetProductTask(ProductTask):
    inputs = copy_child(ProductTask.inputs, CastingInputs).ui(
        show_filter=True
    )  # type: CastingInputs

    def __init__(self, parent, name):
        super().__init__(parent, name)
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)


class MayaSetActor(MayaActor):
    TYPENAME = "ActorSet"
    actors = flow.Child(SetRefActors)

    def should_reap_references(self):
        return False

    @staticmethod
    def enabled_casting_actor_types():
        return [MayaAnimActor, MayaGPUActor]

    def pre_make_product(self):
        super().pre_make_product()
        self.actors.clear()
        for i in self.get_task().inputs.mapped_items():
            if not isinstance(i, AssetActorInput):
                continue
            ref_actor = self.actors.add(i.name(), AssetActorInput)
            ref_actor.namespace.set(i.namespace.get())
            ref_actor.cast_id.set(i.cast_id.get())
            ref_actor.asset.set(i.asset.get())
            ref_actor.actor.set(i.actor.get())

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import maya_functions
        from smks_studio.flow.burrow.work_files.maya.anim import AnimAssemblyController
        super().post_configure_scene(job, worker)

        # Here we switch all references to all available actors,
        # so the parenting is stored in ref edits for all actor types
        
        worker.message("Switching all actor types to ensure reference edits are stored")

        references = maya_functions.get_reference(selection=False)
        actors_manager = AnimAssemblyController(self.get_task(), self.get_task().get_default_work())
        for ref in references:

            namespace = maya_functions.cmds.referenceQuery(ref, namespace=True)
            available_actors = actors_manager.available_actors_types_for(namespace)
            ipt = actors_manager.get_input_from_namespace(namespace)
            original_actor_type = ipt.actor.get()
            for available_actor in available_actors:
                try:
                    actors_manager.switch_actor_type(ref, namespace, available_actor)
                except Exception as e:

                    worker.warning("Error when changing actor {}: {}".format(namespace, e))

            # Switch back to original actor type
            actors_manager.switch_actor_type(ref, namespace, original_actor_type)


class SetDressTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        set_dress = prod_tracker.set_dress_task_name.get()

        return [set_dress]


class SetDressTask(SetProductTask):
    TYPENAME = "SetDress"
    TASK_SHORT_TYPE = "SDR"
    ICON = "set"
    AVAILABLE_PRODUCT_TYPES = {
        MayaActorAnimBaked,
        MayaActorGPUBaked,
        MayaSetActor
    }

    asset = flow.Parent(2)
    task_tracker = indexed_relation(flow.Child(SetDressTaskTracker), 1)

    with flow.group("Export Stuff"):
        export_set_dress_data = flow.Child(ExportData)
        actors_to_bake = flow.Child(BakeGroup)
        export_set_dress_jobs = flow.Child(ExportDataJobs)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def get_default_work_type(self, for_basename=''):
        return MayaSetDressWork

    def available_work_types(self):
        return [MayaSetDressWork]

    def available_product_types(self):
        return self.AVAILABLE_PRODUCT_TYPES

    @classmethod
    def enabled_casting_actor_types(cls):
        from smks_studio.flow.burrow.project.asset import MayaGPUActor
        from smks_studio.flow.burrow.project.asset.rig import MayaAnimActor

        return [MayaAnimActor, MayaGPUActor]

    def get_shot(self):
        return self._group

    def on_validate(self, product):
        if isinstance(product, MayaSetDressWork):
            self.ensure_product_from_work(product, MayaSetActor)
            self.export_set_dress_data.generate_bakes()

