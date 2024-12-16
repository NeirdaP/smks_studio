# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import shutil
import tempfile

from kabaret import flow
from smks_kabaret.values.choices import SmksChoiceValue
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.products.asset_description.blender import BlenderAssetDescription
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.blender.attributes_json import BlenderAttributesJsonProduct
from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
from smks_studio.flow.burrow.products.blender.texturing import BlenderFBXforSubstance
from smks_studio.flow.burrow.products.images import SendShotToProdTracker, SendAssetToProdTracker
from smks_studio.flow.burrow.products.images.render import BlenderShadingRenderProduct, RenderProduct
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.scene_description.blender import (
    BlenderSceneDescription,
)
from smks_studio.flow.burrow.project.asset.actors import MayaActor
from smks_studio.flow.burrow.project.asset.asset_task import AssetDispatcherTask
from smks_studio.flow.burrow.work_files.blender.shading import BlenderShadingWork
from smks_studio.flow.burrow.work_files.maya.shading import MayaShadingWork
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.common.file.maya import AssFile
from smks_studio.flow.supa_nexus.dpa.file.product import Product


class ShadingBlenderProduct(BlenderProduct):
    TYPENAME = 'ShadingProduct'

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
                object["Shading_Version"] = version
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


class ShadingTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        shading = prod_tracker.shading_task_name.get()
        return [shading]


class SendShadingToProdTracker(SendAssetToProdTracker):
    pass


class MayaShadingRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendShadingToProdTracker)


class MayaShadingTask(AssetDispatcherTask):
    ICON = "shading"
    TYPENAME = "Shading"
    DEFAULT_ENV = "Lighting"
    TASK_SHORT_TYPE = "SHD"

    _asset = flow.Parent(2)
    task_tracker = indexed_relation(flow.Child(ShadingTaskTracker), 1)

    maya_camera_names = flow.Param([]).ui(editable=False).ui(hidden=True)
    maya_render_layers = flow.Param(dict()).ui(editable=False).ui(hidden=True)

    def available_work_types(self):
        return [MayaShadingWork]

    def get_default_work_type(self, for_basename=''):
        return MayaShadingWork

    def default_images_product(self):
        return self.get_product_of_type(MayaShadingRenderProduct, create=True)

    def get_shot(self):
        """
        Compatibility for dispatcher submit
        TODO: make get_entity()
        """
        return self._asset

    def available_product_types(self):
        return [
            MayaRenderActor,
            MayaAssActor,
            MayaProxyActor,
            MayaBifrostActor,
            MayaShadingRenderProduct,
            MayaDisplayShader,
            MayaRenderShader
        ]

    def on_validate(self, validated):
        super(MayaShadingTask, self).on_validate(validated)
        if isinstance(validated, MayaShadingWork):
            self.ensure_product_from_work(validated, MayaRenderActor)
            self.ensure_product_from_work(validated, MayaAssActor)
            self.ensure_product_from_work(validated, MayaBifrostActor)
            self.ensure_product_from_work(validated, MayaDisplayShader)
            self.ensure_product_from_work(validated, MayaRenderShader)

        if isinstance(validated, MayaAssActor):
            self.ensure_product_from_work(validated, MayaProxyActor)


class BlenderShadingTask(AssetDispatcherTask):
    ICON = "shading"

    _asset = flow.Parent(2)
    task_tracker = indexed_relation(flow.Child(ShadingTaskTracker), 1)

    SHADING_INPUT = "ShadingSet"
    TYPENAME = "Shading"
    TASK_SHORT_TYPE = "SHD"

    def __init__(self, parent, name):
        super(BlenderShadingTask, self).__init__(parent, name)

        if not len(self.works.mapped_names()):
            self.works.add('', BlenderShadingWork)

        if len(self.outputs.mapped_names()) < 2:
            self.get_product_of_type(self.get_default_product_type(), create=True)

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            BlenderActorRenderHI,
            BlenderActorRenderLO,
            BlenderActorRenderMD,
            BlenderActorRenderProxy,
            BlenderActorRenderUHI,
        )
        return [
            BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
            BlenderActorRenderProxy, BlenderActorRenderUHI
        ]

    def available_work_types(self):
        return [BlenderShadingWork]

    def get_default_work_type(self, for_basename=''):
        main_dcc = self.root().project().settings.global_settings.main_dcc.get()
        return globals()["{}ShadingWork".format(main_dcc.capitalize())]

    def get_default_product_type(self):
        return ShadingBlenderProduct

    def available_product_types(self):
        return [BlenderFBXforSubstance, BlenderModellingFBX, BlenderShadingRenderProduct,
                ShadingBlenderProduct, BlenderSceneDescription, BlenderAttributesJsonProduct]

    def _create_shading_outputs(self, from_work):
        self.ensure_product_from_work(from_work, ShadingBlenderProduct, wait_timeout=7)
        self.ensure_product_from_work(from_work, BlenderModellingFBX, wait_timeout=8)

    def on_validate(self, validated):
        import threading

        super(BlenderShadingTask, self).on_validate(validated)
        if isinstance(validated, BlenderShadingWork):
            thread = threading.Thread(target=self._create_shading_outputs, args=[validated])
            thread.start()
        elif isinstance(validated, ShadingBlenderProduct):
            self.ensure_product_from_work(validated, BlenderAssetDescription)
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


class SubdivTypeChoices(SmksChoiceValue):
    CHOICES = ["none", "catclark", "linear"]
    DEFAULT = CHOICES[1]


class MayaAssActor(MayaActor):
    TYPENAME = "Maya Ass Actor"
    subdiv_type = flow.Param(SubdivTypeChoices.DEFAULT, SubdivTypeChoices)
    subdiv_iterations = flow.Param(1)

    @classmethod
    def type_name(cls):
        return "Maya Ass Actor"

    def get_environment_namespace(self):
        return "Lighting"

    def _injection_provider(self, slot_name, default_type):
        return AssFile

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils, arnold
        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        self.file.pull_empty()

        worker.set_progress(0.5, 2, "Opening Scene")
        utils.open_scene('', self.get_maya_settings(), worker.message)
        utils.import_file(source.get_direct_read_path())

        arnold.load_mtoa()

        self.pre_configure_scene(job, worker)
        self.post_configure_scene(job, worker)
        worker.set_progress(1, 2, "Exporting Ass")

        objects = utils.filter_set_content(self._asset.get_render_actor_set_name())
        objects = utils.ls(objects, visible=True)

        utils.delete_others(objects)

        arnold.export_ass_file(
            self.file.local_path(),
            objects=utils.ls("|::*", transforms=True)
        )
        self.file.push_to_remote(True)

        worker.set_progress(2, 2, "Publishing Ass")
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (source, source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.action.maya_client_actions import AddToRenderActorAction
        from smks_studio.flow.common.dcc_scripts.maya import utils

        # Retrieve subdiv type and subdiv iteration values
        selection_set = self.get_asset().get_render_actor_set_name()
        try:
            subdiv_iterations_value = utils.cmds.getAttr(
                f"{selection_set}.{AddToRenderActorAction.SUBDIV_ITERATIONS_ATTRIBUTE}"
            )
            self.subdiv_iterations.set(subdiv_iterations_value)
        except ValueError:
            self.logger.warning(
                f"Missing attribute '{AddToRenderActorAction.SUBDIV_ITERATIONS_ATTRIBUTE}' on render actor set"
                f"\nWill take default value {self.subdiv_iterations.get()}"
            )
        try:
            subdiv_type_value = utils.cmds.getAttr(
                f"{selection_set}.{AddToRenderActorAction.SUBDIV_TYPE_ATTRIBUTE}", asString=True
            )
            self.subdiv_type.set(subdiv_type_value)
        except ValueError:
            self.logger.warning(
                f"Missing attribute '{AddToRenderActorAction.SUBDIV_ITERATIONS_ATTRIBUTE}' on render actor set"
                f"\nWill take default value {self.subdiv_type.get()}"
            )

class MayaProxyActor(MayaActor):
    """
    Maya Actor which contains aiStandin node with an ass file loaded
    """
    TYPENAME = "ActorProxy"
    products = flow.Parent()
    asset = flow.Parent(4)

    @classmethod
    def type_name(cls):
        return "Maya Proxy Actor"

    def get_environment_namespace(self):
        return "Lighting"

    def pre_make_product(self):
        ass_actor = self.products.get_product_of_type(MayaAssActor)
        if ass_actor:
            self.main_source.set(ass_actor)
            return

    def build(self, job, worker):
        from smks_studio.flow.common.action.maya_client_actions import AddToRenderActorAction
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import arnold

        super(MayaProduct, self).build(job, worker)

        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        self.file.trash_local()
        export_path = self.file.path()

        if not isinstance(main_source, Product):
            raise RuntimeError("Expected a ass product as main source")

        worker.set_progress(1, 5, "Init scene")

        utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)
        utils.import_file(main_source.get_direct_read_path())
        arnold.load_mtoa()
        self.pre_configure_scene(job, worker)
        worker.set_progress(2, 5, "Import Cache {}".format(main_source))
        transform = arnold.import_ass_file(source_path, node_name=f"{self.asset.name()}_proxy")

        worker.set_progress(3, 5, "Make Hierarchy")
        utils.cmds.group(n="shad_root_grp", em=True, w=True)
        utils.cmds.parent(transform)

        worker.set_progress(4, 5, "Cleanup")

        self.post_configure_scene(job, worker)

        worker.set_progress(5, 5, "Saving")
        self.save_and_publish(worker, job)

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        super().post_configure_scene(job, worker)
        ass_actor = self.get_task().get_product_of_type(MayaAssActor, create=True)
        subdiv_type_value = ass_actor.subdiv_type.get()
        subdiv_iterations_value = ass_actor.subdiv_iterations.get()
        node = utils.cmds.createNode("aiSetParameter", name=f"{self.get_asset().name()}_aiSetParameter")
        utils.cmds.setAttr(f"{node}.selection", "*", type="string")
        utils.cmds.setAttr(f"{node}.assignment[0]", f"subdiv_type='{subdiv_type_value}'", type="string")
        utils.cmds.setAttr(f"{node}.assignment[1]", f"subdiv_iterations={subdiv_iterations_value}", type="string")
        proxy_node = f"{self.asset.name()}_proxyShape"
        utils.cmds.connectAttr(f"{node}.out", f"{proxy_node}.operators[0]", force=True)


class MayaRenderActor(MayaActor):
    SET_NAME = "render_actor"
    TYPENAME = "ActorRender"

    def pre_configure_scene(self, job, worker):
        super().pre_configure_scene(job, worker)

        self.freeze_bake_output_content()

    def get_environment_namespace(self):
        return "Lighting"

    def export_set_name(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        return utils.find_backward_compatible_set(self.get_asset().get_render_actor_set_name())

    def change_textures_to_tx(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        # Replace all texture files by tx
        files = utils.cmds.ls(type="file")
        for texture_file in files:
            file_path_plug = "{}.fileTextureName".format(texture_file)
            path = utils.cmds.getAttr(file_path_plug)
            file_name, extension = os.path.splitext(path)
            if extension != ".tx":
                new_path = "{}.tx".format(file_name)
                utils.cmds.setAttr(file_path_plug, new_path, type="string")

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        super().build(job, worker)

        bifrost_actor_set_name = utils.find_backward_compatible_set(self.get_asset().get_bifrost_actor_set_name())
        bifrost_export_content = utils.list_set_content(bifrost_actor_set_name)
        if not bifrost_export_content:
            return
        maya_bifrost_actor = self.get_task().get_product_of_type(MayaBifrostActor)
        if not maya_bifrost_actor:
            maya_bifrost_actor = self.get_task().outputs.add_product(MayaBifrostActor)

        utils.export_scene(
            maya_bifrost_actor.file.path(),
            bifrost_export_content
        )
        maya_bifrost_actor.do_publish("", True)


class MayaShader(MayaProduct):
    TYPENAME = "Shader"
    IGNORE_CASTING = True
    SHADER_ATTRIBUTE = "shader_assignation"
    """
    Base class for MayaShaders
    Retrieves shader assignation based on the content of the render actor set
    Creates an extra attribute on shaders with meshes they are assigned on
    If IGNORE_CASTING is True, will ignore shaders assignation on meshes that have a namespace contained in the casting.
    """
    def get_environment_namespace(self):
        return "Lighting"

    def get_shading_engines_assignations(self):
        """
        Retrieve assigned shaders and shader engines (excluding casting if IGNORE_CASTING is True)
        and return the result in a list
        """
        from third_party.smks_core.api.smks_studio import get_shading_engines_assignations
        from smks_studio.flow.common.dcc_scripts.maya import utils
        output_set = utils.find_backward_compatible_set(self.get_asset().get_render_actor_set_name())
        maya_objects = utils.filter_set_content(output_set)
        casting = self._asset.casting.mapped_items()
        casting_namespaces = [casted.namespace.get() for casted in casting]
        shading_engines_assignation = {}
        for shading_engine, shape_list in get_shading_engines_assignations(maya_objects).items():
            if self.IGNORE_CASTING:
                # Ignore if starts with a namespace coming from the casting
                if any([shading_engine.startswith(namespace + ":") for namespace in casting_namespaces]):
                    continue
            shading_engines_assignation[shading_engine] = shape_list

        return shading_engines_assignation

    def set_shader_assignation_attributes(self):
        """
        Saves in an Extra Attribute on each shader the objects for which the material
        is assigned.
        """

        import maya.cmds as cmds

        # dict() with shader_engine as key, and list of shapes that the shader_engine is assigned to
        shading_engines_assignations = self.get_shading_engines_assignations()
        for shading_engine, shape_list in shading_engines_assignations.items():

            # extra attribute to save objects with the currently assigned shader
            cmds.addAttr(shading_engine, ln=self.SHADER_ATTRIBUTE, dt="string")

            cmds.setAttr(f"{shading_engine}.{self.SHADER_ATTRIBUTE}", ";".join(shape_list), type="string")

    @staticmethod
    def _filter_to_keep_only_shader_from_uncasted_assets(shader_list, casting_namespaces):
        filtered = []
        for shader in shader_list:
            if any([shader.startswith(namespace + ":") for namespace in casting_namespaces]):
                continue
            filtered.append(shader)
        return filtered

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        self.file.trash_local()

        job.set_progress(0, 100, "Initialize")

        utils.open_new_scene(self.file.path(), self.get_maya_settings(), messager=worker.message)

        if main_source:
            utils.import_file(main_source.get_direct_read_path())
        self.pre_configure_scene(job, worker)

        # Import references for assets coming from casting
        for casted in self.get_entity().casting.mapped_items():
            namespace = casted.namespace.get()
            utils.reap_reference(namespace, rmv_namespace=False)

        self.set_shader_assignation_attributes()
        self.export()
        self.post_configure_scene(job, worker)

        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From {}:{}".format(main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def get_export_content(self):
        export_content = list(self.get_shading_engines_assignations().keys())
        if not export_content:
            raise RuntimeError(
                "No shader found. \n"
                "Check your render actor selection set"
            )

        return export_content

    def export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        export_list = self.get_export_content()
        utils.export_scene(self.file.path(), export_list)


class MayaRenderShader(MayaShader):
    TYPENAME = "RenderShader"
    IGNORE_CASTING = False

    """
    Used for shader assignation in Confo Render
    We don't ignore casting as we want to apply shaders on everything including casting.
    """

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from third_party.smks_core.api.smks_studio import get_shading_engines_assignations
        super().pre_configure_scene(job, worker)
        spheres_group = maya_utils.cmds.group(name=self.get_shading_spheres_group_name(), em=True, w=True)
        output_set = maya_utils.find_backward_compatible_set(self.get_asset().get_render_actor_set_name())
        maya_objects = maya_utils.filter_set_content(output_set)
        shading_engines = get_shading_engines_assignations(maya_objects)
        sphere_radius = 1.0
        for i, shading_engine in enumerate(shading_engines.keys()):
            shading_sphere_transform = maya_utils.cmds.polySphere(
                name=f"{shading_engine}_shd", radius=sphere_radius, sx=10, sy=10)[0]
            maya_utils.cmds.parent(shading_sphere_transform, spheres_group)
            sphere_shape = maya_utils.cmds.listRelatives(shading_sphere_transform, shapes=True)[0]
            # Shift spheres of each other
            maya_utils.cmds.xform(shading_sphere_transform, t=(i*sphere_radius*2, 0, 0))
            maya_utils.cmds.sets(sphere_shape, e=True, forceElement=shading_engine)

    def get_export_content(self):
        export_list = super().get_export_content()
        export_list.append(self.get_shading_spheres_group_name())

        return export_list

    def get_shading_spheres_group_name(self):
        return f"{self.get_asset().name()}_shd"


class MayaDisplayShader(MayaShader):
    """
    Used for shader assignation on MayaAnimActor
    We ignore casting as the Rig comes with its own shaders
    """
    TYPENAME = "DisplayShader"
    IGNORE_CASTING = True

    def update_rig_actors(self):
        """
        Regenerate ActorAnim, MayaGPUCacheActor and MayaGPUActor if they already exist.
        """
        from .rig import RigTask
        from .rig import MayaAnimActor, MayaGPUCacheActor

        rig = self._asset.get_task_of_type(RigTask, create=False)

        if not rig:
            logging.getLogger("kabaret.smks_studio").debug(
                f"Skipped update of rig actors when {__class__.__name__} was generated:"
                f"{RigTask.__name__} is missing from {self.get_asset().name()}")
            return

        anim_actor_product = rig.get_product_of_type(MayaAnimActor, create=False)
        gpu_cache_actor_product = rig.get_product_of_type(MayaGPUCacheActor, create=False)

        if gpu_cache_actor_product:
            gpu_cache_actor_product.generate(do_publish=True, do_validate=True)
        if anim_actor_product:
            anim_actor_product.generate(do_publish=True, do_validate=True)
    
    def pre_configure_scene(self, job, worker):
        import maya.cmds as cmds
        
        super().pre_configure_scene(job, worker)
        logger = logging.getLogger("kabaret.smks_studio.shading")

        # Remove link between SG and render shader
        logger.debug("Removing link between SG and render shader")

        for shadingGroup in cmds.ls(type="shadingEngine"):
            connection = cmds.listConnections(shadingGroup + ".aiSurfaceShader", source=True, plugs=True)
            if connection:
                cmds.disconnectAttr(connection[0], shadingGroup + ".aiSurfaceShader")
            connection = cmds.listConnections(shadingGroup + ".displacementShader", source=True, plugs=True)
            if connection:
                cmds.disconnectAttr(connection[0], shadingGroup + ".displacementShader")

    def build(self, job, worker):
        super().build(job, worker)
        self.update_rig_actors()


class MayaBifrostActor(MayaActor):
    SET_NAME = "bifrost_output"
    TYPENAME = "ActorBifrost"

    def get_environment_namespace(self):
        return "Lighting"

    def export_set_name(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        return utils.find_backward_compatible_set(self.get_asset().get_bifrost_actor_set_name())

    def export_all_when_no_content(self):
        return False

    def pre_configure_scene(self, job, worker):
        return

    def post_configure_scene(self, job, worker):
        return

    def update_from_source(self, source, wait_timeout=0):
        return


def import_and_assign_render_shader(asset, namespace=""):
    """
    Search for shading task in the current asset and check if MayaRenderShader output is available.
    If MayaRenderShader output is found, shader assignations is retrieved from shader file
    and shaders are reassigned in the current scene, based on the namespace the shader is given.
    Shaders will be assigned on shapes contained in the "shader_assignation" attribute,
    and only if the retrieved shapes starts with the same namespace as the namespace of the shader
    EX: if namespace of shader is "asset_id1:RenderShader", shapes that have the asset_id1
    namespace and that are contained  in the "shader_assignation" attribute will be assigned

    Args:
        asset (smks_studio.flow.burrow.project.asset.Asset): asset to retrieve shader
        namespace (str): Namespace given to the imported shader
    """
    from .shading import MayaShadingTask
    from smks_studio.flow.common.dcc_scripts.maya import utils
    shading = asset.get_task_of_type(MayaShadingTask, create=False)
    logger = logging.getLogger("kabaret.smks_studio.maya")

    if not shading:
        logger.warning(f"No Shading Task found for {asset.name()}, "
                       f"skipping render shader assignation")
        return
    shader_product = shading.get_product_of_type(MayaRenderShader, create=False)
    if not shader_product:
        logger.warning(f"No {MayaRenderShader.__name__} found for asset {asset.name()}, "
                       f"skipping render shader assignation")
        return

    file_path = shader_product.get_direct_read_path()

    if not os.path.exists(file_path):
        logger.warning(f"File path {file_path} does not exist, "
                       f"skipping render shader assignation")
        return

    logger.debug("Importing {}".format(file_path))
    imported_objects = utils.ensure_reference(file_path, namespace=namespace)
    # Retrieve shading engines
    shading_engines = [obj for obj in imported_objects if utils.cmds.objectType(obj) == "shadingEngine"]

    # Make shaders hierarchy and parent shading spheres under it
    shading_spheres_group = f"{namespace}:{shader_product.get_shading_spheres_group_name()}"
    parent_group = f"|SHADERS|{asset.ASSET_SHORT_TYPE}_SHD|{asset.name()}_shd"
    utils.ensure_group_exists(parent_group)

    if not utils.cmds.objExists(shading_spheres_group):
        logger.warning(f"No shading sphere group found in RenderShader for asset {asset.name()}")
    else:
        utils.cmds.parent(shading_spheres_group, parent_group)

    for shading_engine in shading_engines:
        shading_engine_namespace = shading_engine.split(":")[0]
        assignation = utils.cmds.getAttr(f"{shading_engine}.{MayaShader.SHADER_ATTRIBUTE}")
        for obj in assignation.split(";"):
            shapes = utils.cmds.ls("*" + obj.split(":")[-1], recursive=True)
            for shape in shapes:
                shape_short_name = shape.split("|")[-1]
                shape_asset_namespace = shape_short_name.split(":")[0]
                if shape_asset_namespace == shading_engine_namespace:
                    utils.cmds.sets(shape, e=True, forceElement=shading_engine)


def import_and_assign_display_shader(asset, namespace="MayaDisplayShader"):
    """
    Search for shading task in the current asset and check if MayaDisplayShader output is available.
    If MayaDisplayShader output is found, shader assignations is retrieved from shader file
    and shaders are reassigned in the current scene, ignoring namespaces coming from casting.

    Args:
        asset (smks_studio.flow.burrow.project.asset.Asset): asset to retrieve shader
        namespace (str): Namespace given to the imported shader
    """
    from .shading import MayaShadingTask
    from smks_studio.flow.common.dcc_scripts.maya import utils
    shading = asset.get_task_of_type(MayaShadingTask, create=False)
    logger = logging.getLogger("kabaret.smks_studio.maya")

    if not shading:
        logger.warning(f"No Shading Task found for {asset.name()}, "
                       f"skipping display shader assignation")
        return

    shader_product = shading.get_product_of_type(MayaDisplayShader, create=False)
    if not shader_product:
        logger.warning(f"No {MayaDisplayShader.__name__} found for asset {asset.name()}, "
                       f"skipping display shader assignation")
        return

    file_path = shader_product.get_direct_read_path()

    if not os.path.exists(file_path):
        logger.warning(f"File path {file_path} does not exist, "
                       f"skipping display shader assignation")
        return

    logger.debug("Importing {}".format(file_path))
    imported_objects = utils.import_file(file_path, namespace=namespace)
    shading_engines = [obj for obj in imported_objects if utils.cmds.objectType(obj) == "shadingEngine"]
    for shading_engine in shading_engines:
        try:
            assignation = utils.cmds.getAttr(f"{shading_engine}.shader_assignation")
        except ValueError:
            logger.warning(f"No display shader attribute found for shader group {shading_engine}")
            continue
        for obj in assignation.split(";"):
            shapes = utils.cmds.ls("*" + obj.split(":")[-1], recursive=True)
            for shape in shapes:
                if shape.split(":")[0] not in asset.casting.mapped_names():  # exclude shapes from casting
                    relative = utils.cmds.listRelatives(shape, parent=True, fullPath=True)
                    utils.cmds.sets(relative, e=True, forceElement=shading_engine)
