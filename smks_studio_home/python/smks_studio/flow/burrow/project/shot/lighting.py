# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """

import os

from kabaret import flow
from smks_kabaret.flow import SmksAction

# Work file
from smks_studio.flow.burrow.work_files.blender.lighting import BlenderLightingWork, BlenderConfoAnimWork

# Product
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.images.render import RenderProduct, BlenderRenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderUHI,\
    BlenderActorRenderLO, BlenderActorRenderMD, SceneDescriptionActor


class GetKeyLights(SmksAction):
    ICON = 'lighting'
    _task = flow.Parent()

    def run(self, button):
        key_shot_product = self._task.get_master_key_shots()
        if key_shot_product:
            self._task.inputs.add_input_from_product(key_shot_product)


class BaseLightingTask(ShotProductTask):

    @classmethod
    def enabled_casting_actor_types(cls):
        return [BlenderActorRenderHI, BlenderActorRenderUHI,
                BlenderActorRenderLO, BlenderActorRenderMD,
                SceneDescriptionActor]

    def available_work_types(self):
        return [BlenderLightingWork, BlenderConfoAnimWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderConfoAnimWork

    def available_product_types(self):
        return [BlenderProduct, BlenderRenderProduct]

    def get_default_product_type(self):
        return BlenderProduct

    def allow_bab(self):
        return False

    def on_validate(self, product):
        super(BaseLightingTask, self).on_validate(product)

        if isinstance(product, BlenderLightingWork):
            self.get_product_of_type(BlenderRenderProduct, create=True)

            new_product = self.get_product_of_type(BlenderProduct, create=True)
            new_product.main_source.set(product)
            new_product.generate(force=True, do_publish=True, do_validate=True)

    def get_master_key_shots(self):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()

        data = prod_tracker.get_entity_from_id(self._prod_tracker_id.get(), "task")

        key_shot = None
        if "zzz-keyshot-parent" in data["data"].keys():
            key_shot = data["data"].get("zzz-keyshot-parent")

        if key_shot:
            return project.shots.get_mapped(key_shot).get_task("Lighting").default_product()


class ConfoAnimTask(BaseLightingTask):

    def available_work_types(self):
        return [BlenderLightingWork, BlenderConfoAnimWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderConfoAnimWork

    def on_validate(self, product):
        from smks_studio.flow.burrow.project.shot.fx import FXTask
        super(ConfoAnimTask, self).on_validate(product)

        if isinstance(product, BlenderProduct):
            # GENERATE LIGHTING
            for task_type in (LightingTask, FXTask):
                next_task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                next_task.inputs.update_from_casting()

                if task_type is LightingTask:
                    key_shot_product = self.get_master_key_shots()
                    if key_shot_product:
                        next_task.inputs.add_input_from_product(key_shot_product)

                work = next_task.get_default_work(create=True)
                work.main_source.set(product)
                if not os.path.isfile(work.file_path())  or next_task.status.get() in ("TODO", "WTS"):
                    work.initialize(force=True, do_publish=True, do_validate=False)


class LightingTask(BaseLightingTask):
    TYPENAME = 'Lighting'
    ICON = 'lighting'

    with flow.group("Pipe Stuff"):
        get_keylight = flow.Child(GetKeyLights)

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork

    def on_validate(self, product):
        super(LightingTask, self).on_validate(product)

        from smks_studio.flow.burrow.project.shot.comp import CompTask

        if isinstance(product, BlenderProduct) or isinstance(product, RenderProduct):
            # when validate blender product send render product to comp
            comp_task = self.get_shot().get_task_of_type(CompTask, create=True)
            render = self.get_product_of_type(RenderProduct)
            comp_task.inputs.add_input_from_product(render)
