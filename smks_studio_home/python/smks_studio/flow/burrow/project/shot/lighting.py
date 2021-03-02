# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """


# Work file
from smks_studio.flow.burrow.work_files.blender.lighting import BlenderLightingWork, BlenderConfoAnimWork

# Product
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.project.asset.actors import (
    SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI, BlenderActorRenderLO, BlenderActorRenderMD
)

"""
class BlenderLightingProduct(BlenderProduct):
    FAMILY = 'LightingProduct'

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).build(job, worker)
        self.file.pull_empty()
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        if main_source:
            utils.append_blender_objects(main_source.get_direct_read_path(),
                                         collection_pattern="*%s*:MODEL*" % self._asset.name(),
                                         messager=worker.message)
        utils.save_scene(filepath=self.file.working_path(), messager=worker.message)

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        for object in bpy.data.objects:
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object["Lookdev_Version"] = version
                utils.set_maya_name_attribute([object])

        job.set_progress(80, 100, "Publishing Product")
        try:
            message = job.publish_message.get()
        except AttributeError:
            message = ""
        if not message:
            message = "Initialize Product"

        if job.do_publish.get():
            self.file.do_publish(message, job.do_validate.get())
"""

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

    def on_validate(self, product):
        super(BaseLightingTask, self).on_validate(product)


class LightingTask(BaseLightingTask):
    TYPENAME = 'Lighting'
    ICON = 'lighting'

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork

    def available_product_types(self):
        return [BlenderLightingWork, RenderProduct]
