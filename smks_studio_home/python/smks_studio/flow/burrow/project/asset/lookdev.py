# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.blender import BlenderProduct

from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription
from smks_studio.flow.burrow.products.asset_description.blender import BlenderAssetDescription
from smks_studio.flow.burrow.products.blender.surfacing import BlenderFBXforSubstance
from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
from smks_studio.flow.burrow.project.asset.setup import ForSetupInput

from smks_studio.flow.supa_nexus.dpa.file.product import Product

from .asset_task import AssetProductTask
from .setup import SetupTask


class BlenderLookdevProduct(BlenderProduct):
    FAMILY = 'LookdevProduct'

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


class LookdevTask(AssetProductTask):

    ICON = "lookdev"

    _asset = flow.Parent(2)
    _tasks = flow.Parent()
    source = flow.Connection(Product)

    LOOKDEV_INPUT = "LookdevSet"
    TYPENAME = "Lookdev"

    def __init__(self, parent, name):
        from . import SetTask
        super(LookdevTask, self).__init__(parent, name)

        if not len(self.works.mapped_names()):
            self.works.add('', BlenderLookdevWork)

        if isinstance(self._asset, SetTask):
            self.get_product_of_type(BlenderSceneDescription, create=True)
        else:
            try:
                lookdev_set = self.inputs.get_mapped(self.LOOKDEV_INPUT)
            except flow.MappedNameError:
                project = self.root().project()
                lookdev_set = self.inputs.add_input_from_file(project.common_resources.lookdev_render_set,
                                                              self.LOOKDEV_INPUT)
            lookdev_set.namespace.set("Lookdev Set")
            if len(self.outputs.mapped_names()) < 2:
                self.get_product_of_type(BlenderLookdevProduct, create=True)
                self.get_product_of_type(BlenderModellingFBX, create=True)

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
            BlenderActorRenderProxy, BlenderActorRenderUHI
        )
        return [
            BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
            BlenderActorRenderProxy, BlenderActorRenderUHI
        ]

    def available_work_types(self):
        return [BlenderLookdevWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLookdevWork

    def get_default_product_type(self):
        from . import SetTask
        if isinstance(self._asset, SetTask):
            return BlenderSceneDescription
        else:
            return BlenderLookdevProduct

    def available_product_types(self):
        return [BlenderFBXforSubstance, BlenderModellingFBX, RenderProduct, BlenderLookdevProduct, BlenderSceneDescription]

    def _create_lookdev_outputs(self, from_work):
        self.ensure_product_from_work(from_work, BlenderAssetDescription, wait=True)
        self.ensure_product_from_work(from_work, BlenderLookdevProduct, wait=True)
        self.ensure_product_from_work(from_work, BlenderModellingFBX, wait=True)

    def on_validate(self, validated):
        import threading
        from . import SetTask
        super(LookdevTask, self).on_validate(validated)
        from .actors import (
            ActorizationTask, MayaGPUCacheActor, MayaLayoutActor, MayaGPUActor,
            MayaAnimActor, BlenderActorRenderHI, BlenderActorRenderLO, SceneDescriptionActor
        )

        if isinstance(self._asset, SetTask):
            if isinstance(validated, BlenderLookdevWork):
                self.ensure_product_from_work(validated, BlenderSceneDescription, wait=False)
            if isinstance(validated, BlenderSceneDescription):
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.ensure_product_from_work(validated, SceneDescriptionActor, wait=False)
        else:
            if isinstance(validated, BlenderLookdevWork):
                thread = threading.Thread(target=self._create_lookdev_outputs, args=[validated])
                thread.start()
            elif isinstance(validated, BlenderModellingFBX):
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.add_actors([MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor, MayaGPUActor])

                setup_task = self._asset.get_task_of_type(SetupTask, create=True)
                fbx = self.get_product_of_type(BlenderModellingFBX)
                self.source.set(fbx)
                if "ForSetup" not in setup_task.inputs.mapped_names("ForSetup"):
                    input = setup_task.inputs.add("ForSetup", ForSetupInput)
                    input.source.set(self.source.get())
                else:
                    input = setup_task.inputs.get_mapped("ForSetup")
                input.initialize(do_publish=True, do_validate=True)

                setup_task.inputs.touch()
            elif isinstance(validated, BlenderLookdevProduct):
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.add_actors([BlenderActorRenderHI, BlenderActorRenderLO])

