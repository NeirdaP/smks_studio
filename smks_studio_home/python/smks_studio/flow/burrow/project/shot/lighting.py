# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """


# Work file
from smks_studio.flow.burrow.work_files.blender.lighting import BlenderLightingWork, BlenderConfoAnimWork

# Product
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.project.asset.actors import (
    SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI, BlenderActorRenderLO, BlenderActorRenderMD
)


class BaseLightingTask(ShotProductTask):

    @classmethod
    def enabled_casting_actor_types(cls):
        return [SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI,
                BlenderActorRenderLO, BlenderActorRenderMD]

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderConfoAnimWork

    def available_product_types(self):
        return [BlenderConfoAnimWork, RenderProduct]

    def get_default_product_type(self):
        return RenderProduct

    def allow_bab(self):
        return False


class LightingTask(BaseLightingTask):
    TYPENAME = 'Lighting'
    ICON = 'lighting'

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork
