# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_kabaret.utils import copy_child

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.maya import MayaProduct

from .asset_task import AssetProductTask


class BlenderActor(BlenderProduct):

    def pre_make_product(self):
        if not self._task.inputs.mapped_names():
            product = self._asset.get_task("Lookdev").default_product()
            if product:
                self._task.inputs.add_input_from_product(product)

    def make_product(self, job, worker):
        import bpy

        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).make_product(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        if main_source:
            utils.append_blender_objects(main_source.get_direct_read_path(), collection_pattern="*%s*:MODEL*" % self._asset.name())
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path())

        job.set_progress(80, 100, "Publishing Product")
        self.file.do_publish("Initialize BAB", True)


class BlenderActorRenderUHI(BlenderActor):
    FAMILY = 'ActorRenderUHI'

    @classmethod
    def type_name(cls):
        return "Actor Render UHI"


class BlenderActorRenderHI(BlenderActor):
    FAMILY = 'ActorRenderHI'

    @classmethod
    def type_name(cls):
        return "Actor Render HI"


class BlenderActorRenderMD(BlenderActor):
    FAMILY = 'ActorRenderMD'

    @classmethod
    def type_name(cls):
        return "Actor Render MD"


class BlenderActorRenderLO(BlenderActor):
    FAMILY = 'ActorRenderLO'

    @classmethod
    def type_name(cls):
        return "Actor Render LO"


class BlenderActorRenderProxy(BlenderActor):
    FAMILY = 'ActorRenderProxy'

    @classmethod
    def type_name(cls):
        return "Actor Render Proxy"


class MayaAnimActor(MayaProduct):
    pass


class ActorizationTask(AssetProductTask):
    TYPE = 'Actorize'

    inputs = copy_child(AssetProductTask.inputs).ui(expanded=True)
    works = copy_child(AssetProductTask.works).ui(expanded=False)
    outputs = copy_child(AssetProductTask.outputs).ui(expanded=True)

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return [BlenderActorRenderUHI, BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
                BlenderActorRenderProxy, MayaAnimActor]
