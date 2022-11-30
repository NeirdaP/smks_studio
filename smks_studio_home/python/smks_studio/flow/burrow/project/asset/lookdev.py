# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
from kabaret import flow

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.project.asset.actors import MayaActor

from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
from smks_studio.flow.burrow.products.images.render import BlenderLookdevRenderProduct
from smks_studio.flow.burrow.products.blender.attributes_json import BlenderAttributesJsonProduct
from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription
from smks_studio.flow.burrow.products.asset_description.blender import BlenderAssetDescription
from smks_studio.flow.burrow.products.blender.surfacing import BlenderFBXforSubstance
from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
from smks_studio.flow.burrow.project.asset.asset_task import AssetDispatcherTask
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.burrow.work_files.maya.lookdev import MayaLookdevWork


class LookdevBlenderProduct(BlenderProduct):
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
            imported = utils.append_blender_objects(
                main_source.get_direct_read_path(),
                collection_pattern="*%s*:MODEL*" % self._asset.name(),
                messager=worker.message
            )

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        default_namespace = self.default_namespace()

        for object in bpy.data.objects:
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object["Lookdev_Version"] = version
                utils.set_maya_name_attribute([object])
            if ":" not in object.name:
                object.name = default_namespace + object.name
            if '.' not in object.name:
                object.name = object.name + '.001'

        for collection in bpy.data.collections:
            for object in collection.objects:
                if not object.parent:
                    continue
                if collection not in object.parent.users_collection:
                    print("Clean dirty parent {} -> {}".format(object.name, object.parent))
                    object.parent = None

        utils.save_scene(filepath=self.file.working_path(), messager=worker.message)
        job.set_progress(80, 100, "Publishing Product")
        try:
            message = job.publish_message.get()
        except AttributeError:
            message = ""
        if not message:
            message = "Initialize Product"

        if job.do_publish.get():
            self.file.do_publish(message, job.do_validate.get())


class LookdevTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        lookdev = prod_tracker.lookdev_task_name.get()

        return [lookdev]


class MayaLookdevTask(AssetDispatcherTask):
    ICON = "lookdev"
    TYPENAME = "Lookdev"

    _asset = flow.Parent(2)
    task_tracker = indexed_relation(flow.Child(LookdevTaskTracker), 1)

    def available_work_types(self):
        return [MayaLookdevWork]

    def get_default_work_type(self, for_basename=''):
        return MayaLookdevWork

    def available_product_types(self):
        return [MayaRenderActor]

    def on_validate(self, validated):
        super(MayaLookdevTask, self).on_validate(validated)
        if isinstance(validated, MayaLookdevWork):
            self.ensure_product_from_work(validated, MayaRenderActor)


class BlenderLookdevTask(AssetDispatcherTask):
    ICON = "lookdev"

    _asset = flow.Parent(2)
    task_tracker = indexed_relation(flow.Child(LookdevTaskTracker), 1)

    LOOKDEV_INPUT = "LookdevSet"
    TYPENAME = "Lookdev"

    def __init__(self, parent, name):
        from . import SetTask
        from smks_studio.flow.burrow.project.asset import CharTask

        super(BlenderLookdevTask, self).__init__(parent, name)

        if not len(self.works.mapped_names()):
            self.works.add('', BlenderLookdevWork)

        if isinstance(self._asset, SetTask):
            self.get_product_of_type(BlenderSceneDescription, create=True)
        else:
            try:
                lookdev_set = self.inputs.get_mapped(self.LOOKDEV_INPUT)
            except flow.MappedNameError:
                project = self.root().project()
                if isinstance(self._asset, CharTask):
                    render_settings = project.common_resources.lookdev_render_set_character
                else:
                    render_settings = project.common_resources.lookdev_render_set
                lookdev_set = self.inputs.add_input_from_file(render_settings,
                                                              self.LOOKDEV_INPUT)
            lookdev_set.namespace.set("Lookdev Set")
            if len(self.outputs.mapped_names()) < 2:
                self.get_product_of_type(LookdevBlenderProduct, create=True)
                # Didn't create the FBX Modelling automatically, it will be reimplement with templates
                # self.get_product_of_type(BlenderModellingFBX, create=True)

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
            return LookdevBlenderProduct

    def available_product_types(self):
        return [BlenderFBXforSubstance, BlenderModellingFBX, BlenderLookdevRenderProduct,
                LookdevBlenderProduct, BlenderSceneDescription, BlenderAttributesJsonProduct]

    def _create_lookdev_outputs(self, from_work):
        self.ensure_product_from_work(from_work, LookdevBlenderProduct, wait_timeout=7)
        self.ensure_product_from_work(from_work, BlenderModellingFBX, wait_timeout=8)

    def on_validate(self, validated):
        import threading
        from . import SetTask
        from .actors import (
            ActorizationTask, BlenderActorRenderHI, BlenderActorRenderMD,
            BlenderActorRenderLO, BlenderActorRenderMDLO, BlenderActorRenderMDHI,
            SceneDescriptionActor
        )

        super(BlenderLookdevTask, self).on_validate(validated)
        if isinstance(self._asset, SetTask):
            if isinstance(validated, BlenderLookdevWork):
                self.ensure_product_from_work(validated, BlenderSceneDescription, wait_timeout=2)
            if isinstance(validated, BlenderSceneDescription):
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.ensure_product_from_work(validated, SceneDescriptionActor, wait_timeout=2)
        else:
            if isinstance(validated, BlenderLookdevWork):
                thread = threading.Thread(target=self._create_lookdev_outputs, args=[validated])
                thread.start()
            elif isinstance(validated, LookdevBlenderProduct):
                self.ensure_product_from_work(validated, BlenderAssetDescription)
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.add_actors([BlenderActorRenderHI,
                                       BlenderActorRenderLO,
                                       BlenderActorRenderMDLO,
                                       BlenderActorRenderMDHI,
                                       BlenderActorRenderMD])
            """ # We don't use the modeling of Blender anymore but maybe it will be used with futur template
            elif isinstance(validated, BlenderModellingFBX):
                actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
                actor_task.add_actors([MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor, MayaGPUActor])
            """
        self.works.touch()

    def get_output_basename(self, job):

        output_file = job.attributeGetString("BLENDEROUTPUTFILE")
        basename = os.path.splitext(output_file)[0]
        return basename


class LookdevTask(BlenderLookdevTask):
    pass


class MayaRenderActor(MayaActor):
    FAMILY = "ActorRender"

    def get_environment_namespace(self):
        return "Lighting"