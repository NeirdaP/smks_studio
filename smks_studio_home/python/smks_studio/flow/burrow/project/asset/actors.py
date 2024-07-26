# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import glob
import logging
import os
from collections import OrderedDict

from kabaret import flow

from smks_kabaret.flow import SmksAction, indexed_relation
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.asset_description.blender import BlenderAssetDescription
from smks_studio.flow.burrow.products.asset_description.maya import MayaAssetDescription
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.images import TexturesFolder
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
from smks_studio.flow.burrow.project.asset.asset_task import AssetInputs
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.json_file import JsonFile
from smks_studio.flow.common.jobs.local_job import (
    PythonLocalJob, RunJobAction, SingleRunningJobs, ShowWarning, ShowFormattedLog
)
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from .asset_task import AssetProductTask
from smks_studio.flow.common.file.usd import USDFile

REPATH_REGEX = None


def repair_texture_path(path, low=False, environ=None):
    from smks_studio.utils.file import compute_smart_path

    import re
    global REPATH_REGEX

    if not REPATH_REGEX:
        REPATH_REGEX = re.compile(r'.VALID/(\w\w)/?')

    path = path.replace('\\', '/')

    if '/OUTPUTS/' not in path:
        return path

    texture_basename = os.path.basename(path)
    new_path = compute_smart_path(path, environ=environ).replace('.WORK/', '.VALID/')
    if '.VALID/' not in new_path:
        texture_root, texture_path = new_path.rsplit('/OUTPUTS/', 1)
        textures_outputs = os.path.join(texture_root, 'OUTPUTS')
        if os.path.isdir(textures_outputs):
            for texture_folder in os.listdir(textures_outputs):
                texture_folder = 'VERSIONS/%s.VALID/%s' % (
                texture_folder, TexturesFolder.LOW_DIR if low else TexturesFolder.HIGH_DIR)
                texture_folder = '%s/OUTPUTS/%s' % (texture_root, texture_folder)
                if os.path.isfile(os.path.join(texture_folder, texture_basename)):
                    new_path = os.path.join(texture_folder, texture_basename)
                    break

    new_path = new_path.replace('\\', '/')
    if not REPATH_REGEX.findall(new_path):
        if low:
            new_path = new_path.replace('.VALID/', '.VALID/{}/'.format(TexturesFolder.LOW_DIR))
        else:
            new_path = new_path.replace('.VALID/', '.VALID/{}/'.format(TexturesFolder.HIGH_DIR))
    else:
        if low:
            if '/{}/'.format(TexturesFolder.LOW_DIR) not in new_path:
                new_path = REPATH_REGEX.sub('.VALID/{}/'.format(TexturesFolder.LOW_DIR), new_path)
        elif '/{}/'.format(TexturesFolder.HIGH_DIR) not in new_path:
            new_path = REPATH_REGEX.sub('.VALID/{}/'.format(TexturesFolder.HIGH_DIR), new_path)
    return new_path


def retrieve_shader(asset):
    """
    Search for shading task in the current asset and check if MayaDisplayShader output is available.
    If MayaDisplayShader output is found, shader assignations is retrieved from shader file
    and shaders are reassigned in the current scene.
    """
    from .shading import MayaShadingTask
    from .shading import MayaDisplayShader
    import maya.cmds as cmds
    from smks_studio.flow.common.dcc_scripts.maya import utils
    shading = asset.get_task_of_type(MayaShadingTask, create=False)
    logger = logging.getLogger("kabaret.smks_studio.maya")

    if not shading:  #shading task
        return

    display_shader_product = shading.get_product_of_type(MayaDisplayShader, create=False)
    if not display_shader_product:  #DisplayShader product of shading taks
        return

    file_path = display_shader_product.get_direct_read_path()

    if not os.path.exists(file_path):
        return

    list_shader = cmds.ls(type="shadingEngine")
    for shading_engine in list_shader:
        shader = cmds.listConnections(shading_engine + ".surfaceShader", source=True)

        if not shader:
            logger.warning("No MayaDisplayShader product found in shading task")
            continue
        if not cmds.attributeQuery("shader_assignation", node=shader[0], exists=True):
            continue

        cmds.delete(shader[0])

    logger.debug("Importing {}".format(file_path))
    utils.import_file(file_path, namespace='MayaDisplayShader')

    list_shader = cmds.ls(type="shadingEngine")

    for shading_engine in list_shader:
        connections = cmds.listConnections(shading_engine, source=True, plugs=True, connections=True)
        connections_dict = {}
        for i in range(len(connections)):
            if i % 2 != 0:
                continue
            source_object = connections[i+1].split(".")[0]
            connections_dict[source_object] = {"source": {connections[i+1]}, "destination": {connections[i]}}
        shader = cmds.listConnections(shading_engine+".surfaceShader", source=True)

        if not shader:
            logger.warning("No MayaDisplayShader product found in shading task")
            continue
        if (not cmds.attributeQuery("shader_assignation", node=shader[0], exists=True) or
                not cmds.getAttr("{}.shader_assignation".format(shader[0]))):
            continue

        assignation = cmds.getAttr(shader[0]+".shader_assignation")

        casting = list(asset.casting.get_casting_info().keys())

        for obj in assignation.split(";"):
            shapes = cmds.ls("*" + obj.split(":")[-1], recursive=True)

            for shape in shapes:
                if shape.split(":")[0] not in casting:  # exclude shapes from casting
                    relative = cmds.listRelatives(shape, parent=True, fullPath=True)
                    transform_shapes = cmds.listRelatives(relative, s=True)
                    for transform_shape in transform_shapes:
                        if transform_shape in connections_dict.keys():
                            connection = connections_dict[transform_shape]
                            cmds.disconnectAttr(connection["source"], connection["destination"])
                    cmds.sets(relative, e=True, forceElement=shading_engine)

    import maya.mel as mel
    mel.eval("MLdeleteUnused;")


class BlenderActor(BlenderProduct):
    """
    A blender Actor take the shading product and add some stuff to make it renderable
    especially it takes AOV library to define custom render pass ()
    """

    MATERIALS_OUTPUT_NAMES = [TexturesFolder.HIGH_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.HIGH_DIR

    def _update_main_source(self):
        pass

    def pre_make_product(self):
        """
        Add Shading product into the input and set it as the main source of the actor
        """
        from smks_studio.flow.burrow.project.asset.shading import BlenderShadingTask
        product = self._asset.get_task_of_type(BlenderShadingTask, create=True).default_product()
        if product:
            input = self._task.inputs.add_input_from_product(product)
            if not self.main_source.get():
                self.main_source.set(input)

    def switch_material_quality(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import shading

        for material in bpy.data.materials:
            for output_name in self.MATERIALS_OUTPUT_NAMES:
                try:
                    shading.set_active_output_node(material, output_name)
                except RuntimeError:
                    pass
                else:
                    break

        images_dict = dict()

        for image in bpy.data.images:
            # Check for UDIMs
            images_dict[image.filepath] = glob.glob(image.filepath.replace("<UDIM>", "*"))

        for image in bpy.data.images:

            if not image.filepath or image.is_library_indirect:
                # Render Result and Viewer Node stock some images without filepath
                # And imported turn images must not be repath
                continue

            for image_path in images_dict[image.filepath]:
                if not os.path.exists(image_path):
                    if TexturesFolder.HIGH_DIR in image_path:
                        # Here we don't allow the generation of the actor if it's a texture inside a resolution folder
                        raise RuntimeError("Used resolution texture {} that doesn't exists".format(image_path))
                    else:
                        # There are a node using an un-existing texture but it can be intentional
                        worker.warning("Used texture {} doesn't exists".format(image_path))
                        continue

            new_path = image.filepath.replace('\\', '/')
            if '/hi/' not in new_path:
                new_path = new_path.replace("/{}/".format(TexturesFolder.HIGH_DIR),
                                            "/{}/".format(self.TEXTURES_MAP_QUALITY)) \
                    .replace("/{}/".format(TexturesFolder.LOW_DIR), "/{}/".format(self.TEXTURES_MAP_QUALITY))
            else:  # Condition for old asset with older texture folder name
                new_path = new_path.replace("/hi/", "/{}/".format(self.TEXTURES_MAP_QUALITY)) \
                    .replace("/lo/", "/{}/".format(self.TEXTURES_MAP_QUALITY))

            # Check for UDIMs
            new_paths = glob.glob(new_path.replace("<UDIM>", "*"))

            if not new_paths:
                raise RuntimeError("There is no image into {} folder resolution texture for {}.<br/>"
                                   "Please validate your texture folder to generate other "
                                   "resolutions".format(self.TEXTURES_MAP_QUALITY, new_path))

            image.filepath = new_path

    def ensure_objects_are_freezed(self, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.utils.math_utils import transform_is_identity

        for root in utils.find_objects("*:ROOT.*"):
            transforms = utils.get_asset_transforms(root)
            if not transform_is_identity((transforms["translation"], transforms["rotation"],
                                          transforms["scale"])):
                worker.warning("Please freeze Blender ROOT %s" % root.name)
                utils.freeze_transforms([root])

    def configure_actor(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.flow.common.dcc_scripts.blender import lighting
        from smks_studio.flow.common.dcc_scripts.blender import shading

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        for object in bpy.data.objects:
            utils.set_maya_name_attribute([object])
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object["Actor_Version"] = version

        # ADD CUSTOMS AOV
        project = self.root().project()
        lib_aov = self._task.inputs.add_input_from_file(project.common_resources.aov_library)

        for aov in ("normal_camera", "position_world"):
            lighting.assign_aov(aov, aov_library_file=lib_aov.path())

        shading.clean_materials()
        self.ensure_objects_are_freezed(worker)

        # HIDE COLLECTIONS
        for col in bpy.data.collections:
            if "HIDE" in col.name:
                utils.remove_all_in_collection(col)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.flow.burrow.project.asset.shading import BlenderShadingTask
        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        if not main_source:
            try:
                main_source = self._asset.get_task_of_type(BlenderShadingTask).default_product()
            except flow.MappedNameError:
                raise RuntimeError("Cannot make Actor: there is no Shading work possible as main source !")
            else:
                self.main_source.set(main_source)

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        utils.append_blender_objects(main_source.get_direct_read_path(),
                                     collection_pattern="*%s*:MODEL*" % self._asset.name())
        self.switch_material_quality(worker)
        self.configure_actor(worker)

        utils.save_scene(self.file.working_path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class BlenderActorRenderUHI(BlenderActor):
    TYPENAME = 'ActorRenderUHI'

    @classmethod
    def type_name(cls):
        return "Actor Render UHI"


class BlenderActorRenderHI(BlenderActor):
    TYPENAME = 'ActorRender{}'.format(TexturesFolder.HIGH_DIR)

    @classmethod
    def type_name(cls):
        return "Actor Render {}".format(TexturesFolder.HIGH_DIR)


class BlenderActorRenderMD(BlenderActor):
    TYPENAME = 'ActorRender{}'.format(TexturesFolder.MIDDLE_DIR)
    MATERIALS_OUTPUT_NAMES = [TexturesFolder.MIDDLE_DIR, TexturesFolder.LOW_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.MIDDLE_DIR

    @classmethod
    def type_name(cls):
        return "Actor Render {}".format(TexturesFolder.MIDDLE_DIR)


class BlenderActorRenderMDLO(BlenderActor):
    TYPENAME = 'ActorRender{}'.format(TexturesFolder.MIDDLE_LOW_DIR)
    MATERIALS_OUTPUT_NAMES = [TexturesFolder.MIDDLE_LOW_DIR, TexturesFolder.LOW_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.MIDDLE_LOW_DIR

    @classmethod
    def type_name(cls):
        return "Actor Render {}".format(TexturesFolder.MIDDLE_LOW_DIR)


class BlenderActorRenderMDHI(BlenderActor):
    TYPENAME = "ActorRender{}".format(TexturesFolder.MIDDLE_HIGH_DIR)
    MATERIALS_OUTPUT_NAMES = [TexturesFolder.MIDDLE_HIGH_DIR, TexturesFolder.MIDDLE_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.MIDDLE_HIGH_DIR

    @classmethod
    def type_name(cls):
        return "Actor Render {}".format(TexturesFolder.MIDDLE_HIGH_DIR)


class BlenderActorRenderLO(BlenderActor):
    TYPENAME = "ActorRender{}".format(TexturesFolder.LOW_DIR)
    MATERIALS_OUTPUT_NAMES = [TexturesFolder.LOW_DIR, TexturesFolder.MIDDLE_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.LOW_DIR

    @classmethod
    def type_name(cls):
        return "Actor Render {}".format(TexturesFolder.LOW_DIR)

    def configure_actor(self, worker):
        import bpy
        super(BlenderActorRenderLO, self).configure_actor(worker)

        for object in bpy.data.objects:
            if object.type == "MESH":
                for modifier in object.modifiers:
                    if "SMOOTH" in modifier.type or modifier.type == "SUBSURF":
                        modifier.levels -= 1
                        if modifier.levels <= 0:
                            object.modifiers.remove(modifier)
                            break
                        modifier.render_levels -= 1


class BlenderActorRenderProxy(BlenderActor):
    TYPENAME = 'ActorRenderProxy'
    MATERIALS_OUTPUT_NAMES = [TexturesFolder.LOW_DIR, TexturesFolder.MIDDLE_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.LOW_DIR

    @classmethod
    def type_name(cls):
        return "Actor Render Proxy"

    def configure_actor(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderActorRenderProxy, self).configure_actor(worker)

        for object in bpy.data.objects:
            if object.type == "MESH":
                for modifier in object.modifiers:
                    if "SMOOTH" in modifier.type or modifier.type == "SUBSURF":
                        modifier.show_viewport = False
                        modifier.show_render = False
                modifier = object.modifiers.new("Decimate", "DECIMATE")
                modifier.ratio = 0.15
                utils.set_object_as_current(object)
                if bpy.context.object is object:
                    bpy.ops.object.modifier_apply(modifier=modifier.name)


class MayaUSD(MayaProduct):
    TYPENAME = "MayaUSD"

    def _injection_provider(self, slot_name, default_type):
        return USDFile

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        # Here i don't call super as i found out it is not necessary,
        # and more importantly it's making the usd export fail in this precise scenario
        # Usd will try to create the usd file himself, by exporting in a temp file, then renaming it to the right name.
        # But if the official file is already created by Kabaret (as the super would do) it fails to do the renaming.

        main_source = self.main_source.get()
        self.file.trash_local()
        job.set_progress(0, 100, "Initialize")
        utils.open_new_scene(self.file.path(), self.get_maya_settings(), messager=worker.message)

        worker.set_progress(10, 100, "Open {}".format(main_source))
        if main_source:
            utils.import_file(main_source.get_direct_read_path())

            if main_source.get_direct_read_path().endswith(".abc"):
                utils.apply_transforms(utils.ls("|*"))
                utils.remove_transforms(utils.ls("*"))
                utils.apply_transforms(utils.ls("*"))
                utils.conform_objects_names(messager=worker.message)
        else:
            raise RuntimeError("No source found")

        worker.set_progress(30, 100, "Pre Configure")
        self.pre_configure_scene(job, worker)
        
        self.export()

        worker.set_progress(90, 100, "Save")
        if job.do_publish.get():
            worker.set_progress(95, 100, "Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From {}:{}".format(main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.cmds.loadPlugin("mayaUsdPlugin")
        utils.export_usd(self.file.path(), self.get_export_content())

    def get_export_content(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        export_content = []
        if self.get_export_set_name():
            export_content = utils.list_set_content(
                self.get_export_set_name()
            )
        return export_content

    def get_export_set_name(self):
        """
        Implement this by returning the name of a set you want the content to be exported
        If None is returned, will export the whole scene
        :return: Name of the set
        :rtype: str or None
        """
        return None

    def pre_configure_scene(self, job, worker):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        maya_utils.remove_all_namespaces()


class MayaSmoothedUSD(MayaUSD):

    def pre_configure_scene(self, job, worker):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        super().pre_configure_scene(job, worker)

        for obj in maya_utils.filter_objects(self.get_export_content(), all_descendants=True):
            try:
                divisions = maya_utils.cmds.getAttr("{}.{}".format(obj, MayaModAlembic.SMOOTH_ATTR))
            except ValueError as e:
                print(e)
                continue
            else:
                try:
                    # Ensure open subdiv catmull-clark and preserve edges & corners 
                    maya_utils.cmds.polySmooth(obj, divisions=divisions, subdivisionType=2, osdFvarBoundary=1)
                except RuntimeError as e:
                    logger = logging.getLogger("kabaret.smks_studio")
                    logger.debug("Smoothing failed on {}, skipping".format(obj))


class MayaActor(MayaProduct):

    def pre_make_product(self):
        if not self.main_source.get():
            work = self.get_task().get_default_work()
            self.main_source.set(work)

    def get_environment_namespace(self):
        return "Anim"

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from third_party.smks_core.api.smks_studio import remove_all_anim_curves
        super(MayaActor, self)._apply_open_hooks()

        utils.remove_invalid_references()
        utils.remove_smooth_preview()
        if self.should_reap_references():
            self.reap_references(worker)
        remove_all_anim_curves()

    def reap_references(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetInput
        if not self.get_task().inputs.mapped_items():
            # In case work was injected
            utils.reap_references(rmv_namespace=True, messager=worker.message)
        else:
            utils.reap_references(rmv_namespace=False, messager=worker.message)
            # Remove namespaces coming from this asset

            for ipt in self.get_task().inputs.mapped_items():
                if isinstance(ipt, AssetInput):
                    asset = ipt.asset.get()
                else:
                    product = ipt.product.get()
                    if product:
                        asset = product.get_asset()
                    else:
                        continue
                if asset is self.get_asset():
                    namespace = ipt.namespace.get()
                    if not namespace:
                        namespace = ipt.name()
                    if utils.cmds.namespace(exists=namespace):
                        utils.cmds.namespace(removeNamespace=namespace, mergeNamespaceWithRoot=True)

    def should_reap_references(self):
        return True

    def repath_to_low(self, path):
        path = path.replace('\\', '/')

        if 'OUTPUTS' in path:  # Tweak to get valid folder, depend of versioning, should not be here
            new_path = path
            if 'VERSIONS' not in new_path:
                new_path = new_path.replace('OUTPUTS', 'OUTPUTS/VERSIONS')
            output_folder = new_path.split('VERSIONS/')[-1].split('/')[0]
            if 'VALID' not in output_folder:
                new_path = new_path.replace(output_folder, "%s.VALID" % output_folder)
            if os.path.exists(os.path.dirname(new_path)):
                path = new_path

        new_path = path.replace("/{}/".format(TexturesFolder.HIGH_DIR),
                                "/{}/".format(TexturesFolder.LOW_DIR))
        if not os.path.exists(new_path):
            dir_path = os.path.dirname(new_path)
            if os.path.isdir(dir_path):
                basename = os.path.splitext(os.path.basename(new_path))[0]
                for element in os.listdir(dir_path):
                    if os.path.splitext(element)[0] == basename:
                        path = os.path.join(dir_path, element)
        else:
            path = new_path
        return path

    def repath_textures_to_low(self, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.utils.file import compute_smart_path, make_smart_path

        textures_path_cache = dict()
        for texture_attr, path in shading.textures_path():
            path = compute_smart_path(path)
            if not os.path.exists(path):
                try:
                    path = self.find_texture_path(path, textures_path_cache, worker.message) or path
                except ValueError as e:
                    worker.message(str(e))
            path = self.repath_to_low(path)
            cmds.setAttr(texture_attr, make_smart_path(path), type="string")

    def find_texture_path(self, original_path, textures_path_cache, messager):
        """
        :param original_path:
        :param textures_path_cache: dict storing textures already found according to theirs basenames
        :return:
        """
        from smks_studio.utils.python.string import titlelized
        from .texturing import TexturingTask

        basename = os.path.basename(original_path)

        if basename in textures_path_cache:
            return textures_path_cache[basename]

        asset_path = original_path.split('assets/', 1)[-1]
        try:
            type, name, texture_path = asset_path.split('/', 2)
        except ValueError:
            messager("Cannot determine new path, %s (%s) does not correspond to scripted rules"
                     % (asset_path, original_path))
            return
        name = titlelized(name)
        new_path = ''
        try:
            asset = self.root().project().assets.get_mapped(name)
        except flow.MappedNameError:
            pass
        else:
            texturing = asset.get_task_of_type(TexturingTask)
            if texturing:
                for output in texturing.outputs.mapped_items():
                    output_path = output.file.path()
                    if not os.path.isdir(output_path):
                        continue
                    for root, folders, files in os.walk(output_path):
                        for file in files:
                            textures_path_cache[file] = os.path.join(root, file)
            if basename in textures_path_cache:
                return textures_path_cache[basename]
        return new_path

    def set_shaders_color_for_meshes(self, meshes, attribute, color, force_disconnect=True):
        import maya.cmds as cmds
        from third_party.smks_core.api.smks_studio import get_assigned_shaders

        shaders = set()
        for object in cmds.ls(meshes, shapes=True):
            object_shaders = get_assigned_shaders(object)
            if object_shaders:
                shaders.add(str(object_shaders[0]))

        for shader in shaders:
            shader_attr = "%s.%s" % (shader, attribute)
            if cmds.objExists(shader_attr):
                if force_disconnect:
                    connection = cmds.connectionInfo(shader_attr, sourceFromDestination=True)
                    if connection:
                        cmds.disconnectAttr(connection, shader_attr)
                cmds.setAttr(shader_attr, *color, type="double3")

    def clean_eyes(self):
        # clean specular of eyes meshes
        self.set_shaders_color_for_meshes(["msh_eyeball*", "msh_iris*", "msh_pupil*", "msh_cornea*"],
                                          "specularColor", [0, 0, 0])

        # clean transparency of msh_specu*
        self.set_shaders_color_for_meshes(["msh_specu*"],
                                          "transparency", [0, 0, 0])

    def fix_broken_textures(self):
        import maya.cmds as cmds
        from smks_studio.utils.file import compute_smart_path, make_smart_path
        from .texturing import TexturingTask

        available_textures = dict()
        texturing = self._asset.get_task_of_type(TexturingTask)
        if not texturing:
            return
        for output in texturing.outputs.mapped_items():
            output_valid_path = output.get_direct_read_path()
            if output_valid_path and os.path.isdir(output_valid_path):
                for image in os.listdir(output_valid_path):
                    available_textures[image.rsplit('.', 1)[0].lower().replace('_', '')] = os.path.join(
                        output_valid_path, image)

        for node in cmds.ls(type='file'):
            path = cmds.getAttr("%s.fileTextureName" % node)
            if not os.path.exists(compute_smart_path(path)):
                basename = os.path.basename(path).rsplit('.', 1)[0]
                print("%s does not exists" % basename)
                basename = basename.lower().replace('_', '')
                if basename in available_textures:
                    cmds.setAttr("%s.fileTextureName" % node,
                                 make_smart_path(available_textures[basename]), type="string")

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.asset import Asset

        self.fix_broken_textures()
        utils.fix_broken_shader()
        utils.unload_useless_plugins()
        self.clean_eyes()
        # self.repath_textures_to_low(worker)
        utils.clean_shape_names()
        utils.match_shapes_namespaces_with_transforms()

        renamed = utils.search_and_replace("_mshShape", "_msh")
        if renamed:
            worker.warning("These transforms has been renamed: {}".format(', '.join(renamed)))

        if isinstance(self._asset, Asset):
            # Remove Pose Output content
            utils.cmds.delete(utils.list_set_content(
                self._asset.get_posing_output_set_name())
            )

        utils.reap_references()
        utils.remove_all_namespaces()
        super(MayaActor, self).post_configure_scene(job, worker)

    def get_export_content(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        export_content = []
        if self.get_export_set_name():
            export_content = utils.list_set_content(
                self.get_export_set_name()
            )
        return export_content

    def export_all_when_no_content(self):
        return True

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        self.file.trash_local()

        job.set_progress(0, 100, "Initialize")
        utils.open_new_scene(self.file.path(), self.get_maya_settings(), messager=worker.message)

        worker.set_progress(10, 100, "Open {}".format(main_source))
        if main_source:
            utils.import_file(main_source.get_direct_read_path())
            if main_source.get_direct_read_path().endswith(".abc"):
                utils.apply_transforms(utils.ls("|*"))
                utils.remove_transforms(utils.ls("*"))
                utils.apply_transforms(utils.ls("*"))
                utils.conform_objects_names(messager=worker.message)
        else:
            raise RuntimeError("No setup source found")

        worker.set_progress(30, 100, "Pre Configure")
        self.pre_configure_scene(job, worker)

        worker.set_progress(70, 100, "Post Configure")
        self.post_configure_scene(job, worker)
        export_content = self.get_export_content()

        worker.set_progress(90, 100, "Save")
        if export_content:
            utils.export_scene(
                self.file.path(),
                export_content
            )
        else:
            if not self.export_all_when_no_content():
                utils.cmds.file(new=True, force=True)
            utils.save_scene(self.file.path())

        if job.do_publish.get():
            worker.set_progress(95, 100, "Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From {}:{}".format(main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

        self.send_to_actorize_task()

    def get_export_set_name(self):
        """
        Implement this by returning the name of a set you want the content to be exported
        If None is returned, will export the whole scene
        :return: Name of the set
        :rtype: str or None
        """
        return None

    def send_to_actorize_task(self):
        actorize_task = self.get_asset().get_task_of_type(ActorizationTask, create=True)
        actorize_task.reference_actor(self)


class MayaGeoActor(MayaActor):
    TYPENAME = 'ActorGEO'

    @classmethod
    def type_name(cls):
        return "Maya GEO Actor"

    def pre_configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import unlockChildrenOf, unlock_assets_from_list

        super(MayaGeoActor, self).pre_configure_scene(job, worker)

        meshes = utils.filter_set_content(get_bksn_name(self._asset.name()))
        unlock_assets_from_list(meshes)
        unlockChildrenOf("ALL", ["msh_specu"])

        to_keep = set()
        for mesh in cmds.ls(meshes, transforms=True):
            to_keep.update(cmds.parent(mesh, world=True))

        for o in list(to_keep):
            to_keep.update(utils.get_relatives(o))

        utils.delete_all_leaves(to_keep=to_keep)
        utils.clean_unsed_transforms(to_keep=to_keep)


class MayaAssemblyActor(MayaActor):
    TYPENAME = 'ActorAssembly'

    @classmethod
    def type_name(cls):
        return "Maya Assembly"

    def pre_make_product(self):
        from .rig import RigTask, MayaAlembicBaked
        rig_task = self._asset.get_task_of_type(RigTask)

        if rig_task is None:
            return

        product = rig_task.get_product_of_type(MayaAlembicBaked)
        if product:
            self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        from .rig import MayaAlembicBaked

        super(MayaProduct, self).build(job, worker)
        job.set_progress(0, 100, "Initialize")
        self.pre_configure_scene(job, worker)

        cmds.loadPlugin('sceneAssembly.mll')
        assembly = cmds.assembly(type="assemblyDefinition", name="%s_Assembly" % self._asset.name())
        cmds.assembly(assembly, edit=True, createRepresentation='Locator', repName="Locator")
        products = self._products.mapped_items()
        products += [input.product.get() for input in self._task.inputs.mapped_items()
                     if isinstance(input, ProductRefInput)]

        for product in products:
            if isinstance(product, MayaGeoActor):
                cmds.assembly(assembly, edit=True, createRepresentation='Scene',
                              repName=product.name(), input=product.get_direct_read_path())
                cmds.assembly(assembly, edit=True, repLabel=product.name(),
                              newRepLabel='Layout')
            elif isinstance(product, MayaAlembicBaked):
                cmds.assembly(assembly, edit=True, createRepresentation='Cache',
                              repName=product.name(), repLabel="GPU",
                              input=product.get_direct_read_path())
                cmds.assembly(assembly, edit=True, repLabel=product.name(),
                              newRepLabel='GPU')

        self.save_and_publish(worker, job)


class ActorsJson(JsonFile):
    """
    Json file designed to be a child of a work
    References in the json all the actors found in the inputs of the task,
    with some info on their current version, type, and namespace
    """
    _work = flow.Parent()

    def build(self):
        import json
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput

        self.add_to_versioning()

        actors_dict = {}
        for task_input in self._work.get_task().inputs.mapped_items():
            if isinstance(task_input, AssetActorInput):
                actor_dict = self.get_dict_from_actor_input(actor_input=task_input)
                actors_dict[task_input.name()] = actor_dict

                if type(task_input) is SetActorInput:
                    set_actors_dict = {}
                    set_actors = task_input.actors.mapped_items()

                    for set_actor in set_actors:
                        set_actors_dict[set_actor.name()] = self.get_dict_from_actor_input(set_actor)

                    actor_dict["actors"] = set_actors_dict

        with open(self.path(), 'w') as json_file:
            json.dump(actors_dict, json_file, indent=4)

        work_version = self._work.get_valid_versions()[-1]

        self.do_publish("Work: {}".format(work_version), also_validate=True, trigger_on_validate=False)

    def get_dict_from_actor_input(self, actor_input):
        version = actor_input.version.get()
        actor_type = actor_input.actor.get()
        if not version or not actor_type:
            return
        if version == "VALID":
            actor = actor_input.actor.get_actor()
            concrete_version = actor.get_valid_versions()[-1]
            version = "{} ({})".format(version, concrete_version)

        actor_dict = {
            "type": actor_type,
            "version": version
        }
        return actor_dict


class SceneDescriptionActor(SceneDescriptionJson):

    @classmethod
    def type_name(cls):
        return "Scene Description Actor"

    def get_make_product_job_type(self, for_source):
        from smks_studio.flow.supa_nexus.dpa.file.product import MakeProductJob
        return MakeProductJob

    def pre_make_product(self):
        from smks_studio.utils.file import file_modification_date
        from .rig import RigTask
        from .shading import BlenderShadingTask

        shading_task = self._asset.get_task_of_type(BlenderShadingTask)
        product_l = shading_task.get_product_of_type(SceneDescriptionJson) if shading_task else None
        rig_task = self._asset.get_task_of_type(RigTask)
        product_s = rig_task.get_product_of_type(SceneDescriptionJson) if rig_task else None

        product = None
        file_date = 0
        if product_l:
            file_date = file_modification_date(product_l.get_direct_read_path())
            product = product_l
        if product_s and file_modification_date(product_s.get_direct_read_path()) > file_date:
            product = product_s
        if product:
            self.main_source.set(product)

    def build(self, job, worker):
        import shutil

        main_source = self.main_source.get()
        if not main_source:
            return

        Product.build(self, job, worker)
        shutil.copyfile(main_source.get_direct_read_path(), self.file.path())

        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.touch()


class ActorsChoices(flow.values.MultiChoiceValue):

    def __init__(self, parent, name):
        from .rig import MayaLayoutActor, MayaAnimActor, MayaGPUActor, MayaGPUCacheActor
        from .shading import MayaRenderActor

        super(ActorsChoices, self).__init__(parent, name)
        self.choices_dict = OrderedDict([
            (SceneDescriptionActor.type_name(), SceneDescriptionActor),
            (MayaAnimActor.type_name(), MayaAnimActor),
            (MayaLayoutActor.type_name(), MayaLayoutActor),
            (MayaGPUCacheActor.type_name(), MayaGPUCacheActor),
            (MayaGPUActor.type_name(), MayaGPUActor),
            (MayaAssemblyActor.type_name(), MayaAssemblyActor)
        ])

        render_settings = self.root().project().settings.rendering

        if render_settings.render_software.get() == render_settings.render_software.MAYA:
            self.choices_dict.update({MayaRenderActor.type_name(): MayaRenderActor})

        else:
            self.choices_dict.update(
                {
                    BlenderActorRenderUHI: BlenderActorRenderUHI,
                    BlenderActorRenderHI: BlenderActorRenderHI,
                    BlenderActorRenderMDHI: BlenderActorRenderMDHI,
                    BlenderActorRenderMD: BlenderActorRenderMD,
                    BlenderActorRenderMDLO: BlenderActorRenderMDLO,
                    BlenderActorRenderLO: BlenderActorRenderLO,
                    BlenderActorRenderProxy: BlenderActorRenderProxy,
                    SceneDescriptionActor: SceneDescriptionActor
                }
            )

    def choices(self):

        return list(self.choices_dict.keys())

    def get_actors_type(self):
        return [self.choices_dict[key] for key in self.get()]

    def get_available_types(self):
        return list(self.choices_dict.values())


class AddActorsAction(SmksAction):
    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param([], ActorsChoices)

    DEFAULT_MESSAGE = "Add Actors:"
    OK = "Add"

    def __init__(self, parent, name):
        super(AddActorsAction, self).__init__(parent, name)
        self._thread = None

    def run(self, button):
        if button is self.CANCEL:
            return
        self._task.add_actors(self.actors.get_actors_type(), build=True)


class ExistingActorsChoices(flow.values.MultiChoiceValue):
    """
    Actor types choices, use the existing outputs as list of choices
    Set a default value to None to get all actors as default
    """

    STRICT_CHOICES = False
    _task = flow.Parent(2)

    def __init__(self, parent, name):
        super(ExistingActorsChoices, self).__init__(parent, name)

    def choices(self):
        choices = self._task.outputs.mapped_names()
        self.set_default_value(choices)
        if choices and super(ExistingActorsChoices, self).get() is None:
            self.set(choices)
        return choices

    def get(self):
        return super(ExistingActorsChoices, self).get() or []

    def get_actors(self):
        """
        :rtype: list[BlenderActor|MayaActor]
        """
        return [self._task.outputs.get_mapped(name) for name in self.get()]


class GenerateActorsAction(SmksAction):
    """
    Submit several Actors generations.

    Select which actors to generate.
    """

    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param(None, ExistingActorsChoices)  # type: ExistingActorsChoices
    force = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Build Actors:"
    OK = "Build"

    def __init__(self, parent, name):
        super(GenerateActorsAction, self).__init__(parent, name)
        self._thread = None

    def process(self, actors, force):
        import time

        logger = logging.getLogger("kabaret.smks_studio.actors")
        for actor in actors:
            time.sleep(1)
            if not self._thread:
                break
            try:
                actor.generate(do_publish=True, do_validate=True, force=force).wait(2)
            except RuntimeError as e:
                logger.error("Cannot Generate {}:{}".format(actor.name(), e))

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        if self._thread:
            thread = self._thread
            self._thread = None
            thread.join()
        self._thread = threading.Thread(target=self.process, args=[
            self.actors.get_actors(), self.force.get()
        ])
        self._thread.start()


class ActorInputs(AssetInputs):

    def reference_actor(self, actor):
        ipt_name = actor.name()
        if self.has_mapped_name(ipt_name):
            ref = self.get_mapped(ipt_name)
        else:
            ref = self.add(actor.name(), ProductRefInput)
        ref.product.set(actor)
        return ref

    def columns(self):
        return ["Name", "Type", "Task", "Summary", "Date"]

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.file import file_modification_date
        import datetime
        actor = item.product.get()
        row["Name"] = item.name()
        file = item.get_file()
        date = 0
        if file:
            date = file.last_modification.get()
        else:
            date = file_modification_date(item.path())

        row["Type"] = actor.type_name()
        row["Task"] = actor.get_task().TYPENAME
        row["Summary"] = actor.summary()

        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row["Date"] = "?"


class ActorSanityCheckJob(PythonLocalJob):
    _actor = flow.Parent(2)
    show_warnings = flow.Child(ShowWarning)
    show_formatted_log = flow.Child(ShowFormattedLog)

    def run_job(self, worker):
        import time
        from smks_studio.utils.color import VALID_COLOR, WARNING_COLOR

        delta = time.time() - self._actor._last_check.get()
        asset = self._actor._asset

        worker.set_log_filename(self.get_log_filename())
        warnings = self._actor.check_actors()
        self.write_formatted_log(self._jobs.report.path())

        logger = logging.getLogger("kabaret.smks_studio.actors")

        """
        try:
            asset.update_from_prod_tracker()
        except RuntimeError:
            import traceback
            logger.error(traceback.format_exc())
            worker.warning("Cannot update prod tracker ! (See logs for more information)")
            return
        """
        try:
            deliver_task = asset.get_task("Assets_Deliver")
        except flow.MappedNameError:
            logger.debug("No task Assets_Deliver in %s !" % asset.name())
            return

        if warnings:
            if deliver_task and (delta > 60 or 'VALID' in self._actor.last_status.get()):
                deliver_task.add_comment("Sanity Check met some errors !"
                                         "\nPlease check %s" % self._jobs.report.path(),
                                         status="Retake Technique ou Interne")
            self._actor.last_status.set("<h3><font color='%s'>This asset has some errors</font></h3>" % WARNING_COLOR)
        else:
            if deliver_task and (delta > 60 or 'errors' in self._actor.last_status.get()):
                deliver_task.add_comment("Sanity Check has been passed !", status="Approval")
            self._actor.last_status.set("<h3><font color='%s'>VALID</font></h3>" % VALID_COLOR)


class SubmitSanityCheck(RunJobAction):
    _jobs = flow.Parent()

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._jobs


class HTMLFile(File):

    def path_extension(self):
        return "html"


class ActorSanityCheckJobs(SingleRunningJobs):
    _actor = flow.Parent()

    submit = flow.Child(SubmitSanityCheck)
    report = flow.Child(HTMLFile)

    @classmethod
    def mapped_type(cls):
        return ActorSanityCheckJob

    def path(self):
        return self._actor.path()


class ActorizationTask(AssetProductTask):
    TYPENAME = 'Actorize'
    TASK_SHORT_TYPE = "ACT"
    ICON = "actor"

    _last_check = flow.Param(0)
    last_status = indexed_relation(flow.Param(""), 1).ui(editor="label", label='')

    works = copy_child(AssetProductTask.works).ui(expanded=False, hidden=True)
    inputs = copy_child(AssetProductTask.inputs, ActorInputs).ui(expanded=True, label="Actors")
    outputs = copy_child(AssetProductTask.outputs).ui(expanded=False, hidden=True)

    def __init__(self, parent, name):
        super(ActorizationTask, self).__init__(parent, name)
        self._thread = None

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return []

    def reference_actor(self, actor):
        return self.inputs.reference_actor(actor)

    def process_actors(self, actors, build=True):
        import time
        for actor in actors:
            time.sleep(1)
            if not self._thread:
                break
            path = actor.get_direct_read_path()
            if build or not os.path.exists(path):
                try:
                    actor.generate(do_publish=True, do_validate=True).wait()
                except Exception as e:
                    print(e)

    def add_actors(self, actors_type, build=False):
        import threading

        actors = []
        for actor_type in actors_type:
            if isinstance(actor_type, str):
                actor_type = ActorsChoices.CHOICES.get(actor_type)
            actor = self.outputs.get_product_of_type(actor_type, create=True)
            actor.pre_make_product()
            actors.append(actor)
        self._thread = threading.Thread(target=self.process_actors, args=[actors, build])
        self._thread.start()
        self.outputs.touch()

    def build_actors(self, actors_names):
        import threading

        actors = []
        for name in actors_names:
            actor = self.outputs.get_mapped(name)
            actors.append(actor)
        self._thread = threading.Thread(target=self.process_actors, args=[actors, True])
        self._thread.start()
        self.outputs.touch()

    def check_textures(self, description, description_name, warnings, check_lo=True):
        from smks_studio.utils.file import compute_smart_path
        environ = dict()

        try:
            environ['PROJECT_ASSETS_PATH'] = self.root().project().get_assets_path()
            environ['PROJECT_SHOTS_PATH'] = self.root().project().get_shots_path()
        except (AttributeError, NotImplementedError):
            pass
        environ['PROJECT_PATH'] = self.root().project().path()

        project_drive, project_folder = os.path.splitdrive(self.root().project().path())

        for texture in description.get("textures", []):
            texture = texture.replace('\\', '/')
            errors = []
            if not os.path.exists(compute_smart_path(texture, environ)):
                errors.append('Original does not exist')
            if 'OUTPUTS' in texture:
                texture_drive, _ = os.path.splitdrive(self.root().project().path())
                if texture_drive != project_drive:
                    errors.append("Is not in project drive ({})".format(project_drive))
                if 'VERSIONS' not in texture and 'VALID' not in texture:
                    errors.append('Is not VALID')
                elif check_lo:
                    if '/{}/'.format(TexturesFolder.LOW_DIR) not in texture:
                        errors.append('{} have not the resolution'.format(texture, TexturesFolder.LOW_DIR))
                else:
                    if '/{}/'.format(TexturesFolder.HIGH_DIR) not in texture:
                        errors.append('{} have not the resolution'.format(texture, TexturesFolder.HIGH_DIR))
                valid_textures = repair_texture_path(texture, check_lo, environ=environ)
                if not os.path.exists(compute_smart_path(valid_textures, environ=environ)):
                    errors.append('Cannot find VALID (%s)' % valid_textures)
            if errors:
                warnings.append("(%s) Texture %s has some errors:\n\t- %s"
                                % (description_name, texture, '\n\t- '.join(errors)))

    def check_blender_root_and_ids(self, shading_description, warnings):
        from smks_studio.utils.math_utils import transform_is_identity
        try:
            roots = shading_description['extra'].get('roots', dict())
        except KeyError as e:
            print(e)
            return
        if not roots:
            warnings.append("No Blender ROOT found !")
        elif len(roots) > 1:
            warnings.append("Too much Blender ROOT found ! (%s)" % (', '.join(list(roots))))
        else:
            root_name, root = list(roots.items())[0]
            root_id = root.get('id', 1)
            transforms = root.get('transforms')
            if transforms:
                if not transform_is_identity((transforms["translation"], transforms["rotation"],
                                              transforms["scale"])):
                    warnings.append("Please freeze Blender ROOT %s" % root_name)
            for name, mesh in shading_description['meshes'].items():
                id = name.rsplit('.', 1)[-1]
                try:
                    id = int(id)
                except (TypeError, ValueError) as e:
                    id = 0
                if id != root_id:
                    warnings.append("Blender object %s ID does not match to root ID (%03d)" % (name, root_id))

    def check_c_rig_add(self, rig_description, warnings):
        setup_attributes = set()
        if "extra" not in rig_description:
            return
        maya_c_rig_adds = rig_description["extra"].get("controllers", dict())
        if maya_c_rig_adds:
            for c_rig_add, data in maya_c_rig_adds.items():
                for attr, value in data['user_attributes'].items():
                    setup_attributes.add(attr.replace('_', '').lower())

            if not setup_attributes:
                warnings.append("Cannot find any C Rig Add attributes in Maya Setup !")
            else:
                blender_c_rig_adds = rig_description["extra"].get("controllers", dict())
                for c_rig_add, data in blender_c_rig_adds.items():
                    for attr, value in data['user_attributes'].items():
                        maya_attr = attr.split('__')[0]
                        maya_attr = maya_attr.replace('_', '').lower()
                        if maya_attr not in setup_attributes:
                            warnings.append("Cannot match Blender attribute %s (%s) in Maya !" % (attr, maya_attr))

    def check_actors(self):
        from . import LibraryTask
        import os
        import time
        import json

        shading_description = self.get_product_of_type(BlenderAssetDescription)
        rig_description = self.get_product_of_type(MayaAssetDescription)

        if not shading_description or not rig_description:
            return

        shading_path = shading_description.get_direct_read_path()
        setup_path = rig_description.get_direct_read_path()
        if not os.path.isfile(shading_path):
            return
        if not os.path.isfile(setup_path):
            return
        warnings = []

        logger = logging.getLogger("kabaret.smks_studio.asset")
        with open(shading_path) as fp:
            shading_description = json.load(fp)

        with open(setup_path) as fp:
            rig_description = json.load(fp)

        self.check_textures(rig_description, "Maya", warnings)
        self.check_textures(shading_description, "Blender", warnings, check_lo=False)

        setup_meshes = set(
            mesh['shape'].rsplit(':', 1)[-1].lower().replace('_', '').replace('-', '')
            for mesh in rig_description.get("meshes", dict()).values() if 'shape' in mesh
        )

        if not rig_description["meshes"]:
            if not isinstance(self._asset, LibraryTask):
                warnings.append("Cannot find any mesh in Maya Setup ! (Please check BKSN)")
        else:
            for mesh_name, data in shading_description.get("meshes", dict()).items():
                if not data.get('parent'):
                    warnings.append("Blender object %s has not parent !" % mesh_name)
                user_attributes = data.get("user_attributes", dict())
                try:
                    maya_name = user_attributes["maya_name"]
                except KeyError:
                    warnings.append("Cannot find 'maya_name' in %s !" % mesh_name)
                    continue
                maya_name = maya_name.lower().replace('_', '').replace('-', '') + 'shape'
                match = [mesh for mesh in setup_meshes if maya_name in mesh]
                if not match:
                    warnings.append("Cannot match Blender object %s (maya_name: %s, short_name: %s) in Maya !"
                                    % (mesh_name, user_attributes["maya_name"], maya_name))
                elif len(match) > 1:
                    warnings.append("Too many match for Blender object %s (maya_name: %s, short_name: %s) in Maya !"
                                    "\n\t%s" % (mesh_name, user_attributes["maya_name"], maya_name, ', '.join(match)))

        self.check_c_rig_add(rig_description, warnings)
        self.check_blender_root_and_ids(shading_description, warnings)

        if warnings:
            for warning in warnings:
                logger.warning(warning)
        self._last_check.set(time.time())
        return warnings

