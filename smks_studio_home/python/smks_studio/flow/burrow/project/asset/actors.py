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
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.jobs.local_job import (
    PythonLocalJob, RunJobAction, SingleRunningJobs, ShowWarning, ShowFormattedLog
)
from smks_studio.flow.supa_nexus.dpa.file.product import Products, Product
from .asset_task import AssetProductTask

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


class BlenderActor(BlenderProduct):
    """
    A blender Actor take the lookdev product and add some stuff to make it renderable
    especially it takes AOV library to define custom render pass ()
    """

    MATERIALS_OUTPUT_NAMES = [TexturesFolder.HIGH_DIR]
    TEXTURES_MAP_QUALITY = TexturesFolder.HIGH_DIR

    def _update_main_source(self):
        pass

    def update_from_source(self, source, wait_timeout=0):
        from . import SetTask
        if isinstance(self._asset, SetTask):
            return
        super(BlenderActor, self).update_from_source(source, wait_timeout)

    def pre_make_product(self):
        """
        Add Lookdev product into the input and set it as the main source of the actor
        """
        from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask
        product = self._asset.get_task_of_type(BlenderLookdevTask, create=True).default_product()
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
        from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask
        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        if not main_source:
            try:
                main_source = self._asset.get_task_of_type(BlenderLookdevTask).default_product()
            except flow.MappedNameError:
                raise RuntimeError("Cannot make Actor: there is no Lookdev work possible as main source !")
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


class MayaActor(MayaProduct):

    def get_environment_namespace(self):
        return "Anim"

    def get_setup_input(self):
        from .setup import SetupTask, SetupProduct, MayaProduct
        setup_task = self._asset.get_task_of_type(SetupTask)
        if setup_task:
            product = setup_task.get_product_of_type(SetupProduct) or setup_task.get_product_of_type(MayaProduct)
            if product and os.path.exists(product.get_direct_read_path()):
                return self._task.inputs.add_input_from_product(product)
        return None

    def get_lookdev_input(self):
        from .lookdev import BlenderLookdevTask, BlenderModellingFBX
        lookdev_task = self._asset.get_task_of_type(BlenderLookdevTask)
        if lookdev_task:
            product = lookdev_task.get_product_of_type(BlenderModellingFBX)
            if product:
                return self._task.inputs.add_input_from_product(product)
        return None

    def get_mod_input(self):
        from .mod import ModTask, ModAlembic
        mod_task = self._asset.get_task_of_type(ModTask)
        if mod_task:
            product = mod_task.get_product_of_type(ModAlembic)
            if product:
                return self._task.inputs.add_input_from_product(product)
        return None

    def pre_make_product(self):
        setup_input = self.get_setup_input()
        if setup_input:
            self.main_source.set(setup_input)
            return
        lookdev_input = self.get_mod_input()
        if lookdev_input:
            self.main_source.set(lookdev_input)

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.remove_smooth_preview()
        utils.reap_references(worker.message)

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
        from .surfacing import SurfacingTask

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
            surfacing = asset.get_task_of_type(SurfacingTask)
            if surfacing:
                for output in surfacing.outputs.mapped_items():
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
        from smks_core.utils.maya.shaders import get_assigned_shaders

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
        from .surfacing import SurfacingTask

        available_textures = dict()
        surfacing = self._asset.get_task_of_type(SurfacingTask)
        if not surfacing:
            return
        for output in surfacing.outputs.mapped_items():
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

        self.fix_broken_textures()
        utils.fix_broken_shader()
        utils.unload_useless_plugins()
        self.clean_eyes()
        self.repath_textures_to_low(worker)

        # Rename ShapeDeformed shapes to make sure they match the mod
        for shape_deformed in utils.cmds.ls("*ShapeDeformed", type="mesh"):
            original_name = shape_deformed.replace("ShapeDeformed", "Shape")

            if utils.cmds.objExists(original_name):
                orig_name = original_name.replace("Shape", "ShapeOrig")
                utils.cmds.rename(original_name, orig_name)

            utils.cmds.rename(shape_deformed, original_name)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        self.file.trash_local()

        job.set_progress(0, 100, "Initialize")
        utils.open_new_scene(self.file.path(), self.get_maya_settings(), messager=worker.message)
        if main_source:
            utils.import_file(main_source.get_direct_read_path())

            if main_source.get_direct_read_path().endswith(".abc"):
                utils.apply_transforms(utils.ls("|*"))
                utils.remove_transforms(utils.ls("*"))
                utils.apply_transforms(utils.ls("*"))
                utils.conform_objects_names(messager=worker.message)
        else:
            raise RuntimeError("No setup source found")

        utils.reap_references(worker.message)
        self.pre_configure_scene(job, worker)

        self.post_configure_scene(job, worker)
        utils.save_scene(self.file.path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class MayaRenderActor(MayaActor):
    FAMILY = "ActorRender"

    def pre_make_product(self):
        pass

    def get_environment_namespace(self):
        return "Lighting"


class MayaLayoutActor(MayaActor):
    """
    Maya actor which import SetupProduct but clean it to get the less controllers and rig stuff
    It use NamingConvention.get_core_controllers() to get main controllers to keep
    """
    TYPENAME = 'ActorLayout'

    def process_actor_dimension(self, meshes, worker):
        import maya.cmds as cmds
        from smks_core.utils.maya.bounding_boxes import get_node_dimensions

        dimension = [1, 1, 1]
        for shape in cmds.ls(meshes, shapes=True, long=True):
            parent_node = shape[1:].split('|')[0]
            parent_node = ('|' + parent_node) if parent_node else shape
            try:
                dimension = get_node_dimensions(parent_node)
            except Exception as e:
                worker.message("Cannot process dimension of %s (%s): %r" % (parent_node, shape, e))
            else:
                worker.message("Dimension of {}: {}".format(parent_node, dimension))
                break
        return dimension

    def actorize_meshes(self, meshes, worker):
        """
        Move meshes into main controllers, if main controllers cannot be found, it use
        rigging.actor.actorize to create them
        """
        import maya.cmds as cmds

        from smks_core.rigging.actor import actorize
        try:
            from smks_core.naming_conventions import get_convention
        except ImportError as e:
            print(e)
            from smks_core.naming import get_convention
        from smks_studio.flow.common.dcc_scripts.maya import utils

        worker.message("Setup {}".format(meshes))

        world_ctrl = []

        # TODO: Use a projet parameters to define naming convention
        for ctrl in get_convention("Supamonks").get_core_controllers().values():
            world_ctrl += cmds.ls(ctrl, l=True)

        if world_ctrl:
            for ctrl in world_ctrl:
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except RuntimeError:
                    pass
            parent = world_ctrl[-1]
            new_meshes = []
            for mesh in meshes:
                try:
                    new_meshes.append(cmds.parent(mesh, parent)[0])
                except RuntimeError as e:
                    worker.message(str(e))
                    new_meshes.append(mesh)
            utils.lock_transforms(new_meshes)
        else:
            dimension = self.process_actor_dimension(meshes, worker)
            world_ctrl = actorize(meshes, size=max(dimension[0], dimension[2]),
                                  add_anim_grp=False, add_setup_root_grp=True,
                                  add_vray_attr=False, add_bksn=False, add_fly=True)
            world_ctrl = [str(ctrl) for ctrl in world_ctrl]
            new_meshes = cmds.listRelatives(world_ctrl, allDescendents=True, f=True)
        return world_ctrl, new_meshes

    def delete_others(self, to_keep, meshes):
        """
        Clean extra rig stuff
        """
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils

        shapes_to_keep = cmds.listRelatives(to_keep, shapes=True, f=True) or []
        meshes_to_keep = cmds.listRelatives(meshes, allDescendents=True, f=True) or []
        connected = cmds.listConnections(to_keep, d=True, s=False)
        to_keep = set(shapes_to_keep + meshes_to_keep + connected)

        for existing in cmds.ls("::*", l=True, geometry=True, transforms=True):
            if all(existing not in tk for tk in to_keep):
                try:
                    cmds.delete(existing)
                except ValueError:
                    pass

        cmds.delete(cmds.ls(type='tweak'))
        cmds.delete(cmds.ls(type='blendShape'))

        # utils.delete_all_leaves(to_keep)
        utils.clean_unsed_transforms(to_keep=to_keep)

    def build(self, job, worker):
        import maya.cmds as cmds

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        super(MayaProduct, self).build(job, worker)

        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        export_path = self.file.path()
        asset_name = self._asset.name()

        worker.set_progress(1, 10, "Init scene")
        if source_path and os.path.exists(source_path):
            utils.open_scene(source_path, self.get_maya_settings(), worker.message)
        else:
            utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)

        bksn_content = utils.filter_set_content(bake.get_bksn_name(asset_name))
        meshes = utils.get_shapes_transforms(utils.get_shapes(bksn_content))

        worker.set_progress(7, 10, "Actorize Meshes")
        world_ctrls, meshes = self.actorize_meshes(meshes, worker)
        worker.set_progress(8, 10, "Cleanup")
        self.delete_others(world_ctrls + cmds.ls("::c_rigAdd*"), meshes)

        self.post_configure_scene(job, worker)

        worker.set_progress(9, 10, "Saving")

        utils.export_scene(str(self.file_path()), objects=world_ctrls + meshes,
                           messager=worker.message)
        self._publish_from_job(worker, job)


class MayaAnimActor(MayaActor):
    TYPENAME = 'ActorAnim'


class MayaGPUActor(MayaActor):
    """
    Maya Actor which contains GPU Cache and setup it with main controllers WORLD, WALK, FLY
    """
    TYPENAME = 'ActorGPU'
    products = flow.Parent()

    @classmethod
    def type_name(cls):
        return "Maya GPU Actor"

    def pre_make_product(self):
        from .setup import SetupTask
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        gpu_cache = self.products.get_product_of_type(MayaGPUCacheActor)
        if gpu_cache:
            self.main_source.set(gpu_cache)
            return

        setup_task = self._asset.get_task_of_type(SetupTask)

        if setup_task is None:
            return

        product = setup_task.get_product_of_type(MayaAlembicBaked)
        if product and not self.main_source.get():
            input = self._task.inputs.add_input_from_product(product)
            self.main_source.set(input)

    def process_actor_dimension(self, source_path, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.utils.maya.bounding_boxes import get_node_dimensions

        alembic_nodes = utils.import_file(source_path)
        dimension = [1, 1, 1]
        for shape in cmds.ls(alembic_nodes, shapes=True, long=True):
            parent_node = shape[1:].split('|')[0]
            parent_node = ('|' + parent_node) if parent_node else shape
            try:
                dimension = get_node_dimensions(parent_node)
            except Exception as e:
                worker.message("Cannot process dimension of %s (%s): %r" % (parent_node, shape, e))
            else:
                worker.message("Dimension of {}: {}".format(parent_node, dimension))
                break
        cmds.delete(alembic_nodes)
        return dimension

    def actorize_cache(self, source_path, cache_node, worker):
        import maya.cmds as cmds

        from smks_core.rigging.actor import actorize
        try:
            from smks_core.naming_conventions import get_convention
        except ImportError as e:
            print(e)
            from smks_core.naming import get_convention
        from smks_studio.flow.common.dcc_scripts.maya import utils

        world_ctrl = []

        # TODO: Use a projet parameters to define naming convention
        for ctrl in get_convention("Supamonks").get_core_controllers().values():
            world_ctrl += cmds.ls(ctrl, l=True)

        if world_ctrl:
            worker.message("Use found controllers {}".format(world_ctrl[0]))
            for ctrl in world_ctrl:
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except RuntimeError:
                    pass
            parent = world_ctrl[-1]
            cmds.parent(cache_node, parent)
        else:
            worker.message("Cannot find controllers, use SMKS Core Actorization")
            dimension = self.process_actor_dimension(source_path, worker)
            world_ctrl = actorize([cache_node], size=max(dimension[0], dimension[2]),
                                  add_anim_grp=False, add_setup_root_grp=True,
                                  add_vray_attr=False, add_bksn=False, add_fly=True)
            world_ctrl = [str(ctrl) for ctrl in world_ctrl]
        utils.lock_transforms(cache_node)
        return world_ctrl

    def delete_others(self, to_keep, cache_node):
        import maya.cmds as cmds
        to_keep = set(cmds.listRelatives(to_keep, shapes=True, f=True) +
                      cmds.listRelatives(cache_node, allDescendents=True, f=True) +
                      cmds.listConnections(to_keep, d=True, s=False))

        for existing in cmds.ls("::*", l=True):
            if all(existing not in tk for tk in to_keep):
                try:
                    cmds.delete(existing)
                except (ValueError, RuntimeError):
                    pass

    def build(self, job, worker):
        import maya.cmds as cmds

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        self.file.trash_local()
        export_path = self.file.path()

        setup_input = self.get_setup_input()

        worker.set_progress(1, 10, "Init scene")
        if setup_input and os.path.exists(setup_input.get_direct_read_path()):
            utils.open_scene(setup_input.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)

        worker.set_progress(3, 10, "Import Cache")
        node = bake.import_gpu_cache(source_path, "%sCache" % self._asset.name(), messager=worker.message)
        cmds.setAttr("%s.overrideEnabled" % node, False)
        cmds.setAttr("%s.overrideDisplayType" % node, 2)

        worker.set_progress(7, 10, "Actorize Cache")
        world_ctrls = self.actorize_cache(source_path, node, worker)
        worker.set_progress(8, 10, "Cleanup")
        self.delete_others(world_ctrls, node)

        self.post_configure_scene(job, worker)

        worker.set_progress(9, 10, "Saving")
        self.save_and_publish(worker, job)


class MayaGPUCacheActor(MayaActor):
    """
    Alembic export
    """
    TYPENAME = 'ActorGPUCache'

    @classmethod
    def type_name(cls):
        return "GPU Cache Actor"

    def _injection_provider(self, slot_name, default_type):
        from smks_studio.flow.common.file.versioning import Versionable
        from smks_studio.flow.common.file.alembic import AlembicArchive
        if default_type == Versionable:
            return AlembicArchive
        return super(MayaGPUCacheActor, self)._injection_provider(slot_name, default_type)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        self.file.pull_empty()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        self.pre_configure_scene(job, worker)
        self.post_configure_scene(job, worker)
        worker.set_progress(1, 2, 'Baking Scene.')

        asset_name = self._asset.name()

        meshes = maya_utils.filter_set_content("::{}".format(bake.get_bksn_name(asset_name)))
        meshes = maya_utils.get_shapes(meshes, worker.message)

        if self._task.alembic_from_double_export.get():
            # TODO: not sure it works
            generate_alembic.double_alembic_export_by_geocache(meshes, self.file.local_path())
            maya_utils.open_new_scene("", self.get_maya_settings(), worker.message)
            maya_utils.import_file(self.file.local_path())

        bake.export_gpu_cache(self.file.local_path(),
                              objects=utils.filter_set_content(bake.get_bksn_name(asset_name)),
                              start=1, end=1, messager=worker.message)

        self.file.push_to_remote(True)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (source, source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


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
        from .setup import SetupTask, MayaAlembicBaked
        setup_task = self._asset.get_task_of_type(SetupTask)

        if setup_task is None:
            return

        product = setup_task.get_product_of_type(MayaAlembicBaked)
        if product:
            self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from .setup import MayaAlembicBaked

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


class SceneDescriptionActor(SceneDescriptionJson):

    @classmethod
    def type_name(cls):
        return "Scene Description Actor"

    def get_make_product_job_type(self, for_source):
        from smks_studio.flow.supa_nexus.dpa.file.product import MakeProductJob
        return MakeProductJob

    def pre_make_product(self):
        from smks_studio.utils.file import file_modification_date
        from .setup import SetupTask
        from .lookdev import BlenderLookdevTask

        lookdev_task = self._asset.get_task_of_type(BlenderLookdevTask)
        product_l = lookdev_task.get_product_of_type(SceneDescriptionJson) if lookdev_task else None
        setup_task = self._asset.get_task_of_type(SetupTask)
        product_s = setup_task.get_product_of_type(SceneDescriptionJson) if setup_task else None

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


class ActorOutputs(Products):
    PREDEFINED = (
        MayaAnimActor,
        MayaLayoutActor,
        MayaRenderActor,
    )

    def __init__(self, parent, name):
        from . import SetTask
        super(ActorOutputs, self).__init__(parent, name)
        if isinstance(self._asset, SetTask):
            if not self.mapped_names():
                self.add('', SceneDescriptionActor)
        else:
            if len(self.mapped_names()) < 3:
                for actor in self.PREDEFINED:
                    self.add('', actor)

    def add(self, basename, object_type=None, main_source=None):
        product = self.get_product_of_type(object_type)
        if not product:
            product = super(ActorOutputs, self).add(basename, object_type, main_source)
        elif main_source:
            product.main_source.set(main_source)
        product.pre_make_product()
        return product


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
    outputs = copy_child(AssetProductTask.outputs, ActorOutputs).ui(expanded=True)

    add_actors_action = flow.Child(AddActorsAction).ui(label="Add Actors...")
    generate_actors_action = flow.Child(GenerateActorsAction).ui(label="Generate Actors...")
    sanity_check_jobs = flow.Child(ActorSanityCheckJobs)
    alembic_from_double_export = flow.BoolParam().ui(
        icon="actor",
        tooltip="This option allow to make a double alembic export by geocache "
                "before exporting meshes into the Maya GPU Actor"
    )

    def __init__(self, parent, name):
        super(ActorizationTask, self).__init__(parent, name)
        self._thread = None

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return self.add_actors_action.actors.get_available_types()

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

    def check_blender_root_and_ids(self, lookdev_description, warnings):
        from smks_studio.utils.math_utils import transform_is_identity
        try:
            roots = lookdev_description['extra'].get('roots', dict())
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
            for name, mesh in lookdev_description['meshes'].items():
                id = name.rsplit('.', 1)[-1]
                try:
                    id = int(id)
                except (TypeError, ValueError) as e:
                    id = 0
                if id != root_id:
                    warnings.append("Blender object %s ID does not match to root ID (%03d)" % (name, root_id))

    def check_c_rig_add(self, setup_description, warnings):
        setup_attributes = set()
        if "extra" not in setup_description:
            return
        maya_c_rig_adds = setup_description["extra"].get("controllers", dict())
        if maya_c_rig_adds:
            for c_rig_add, data in maya_c_rig_adds.items():
                for attr, value in data['user_attributes'].items():
                    setup_attributes.add(attr.replace('_', '').lower())

            if not setup_attributes:
                warnings.append("Cannot find any C Rig Add attributes in Maya Setup !")
            else:
                blender_c_rig_adds = setup_description["extra"].get("controllers", dict())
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

        lookdev_description = self.get_product_of_type(BlenderAssetDescription)
        setup_description = self.get_product_of_type(MayaAssetDescription)

        if not lookdev_description or not setup_description:
            return

        lookdev_path = lookdev_description.get_direct_read_path()
        setup_path = setup_description.get_direct_read_path()
        if not os.path.isfile(lookdev_path):
            return
        if not os.path.isfile(setup_path):
            return
        warnings = []

        logger = logging.getLogger("kabaret.smks_studio.asset")
        with open(lookdev_path) as fp:
            lookdev_description = json.load(fp)

        with open(setup_path) as fp:
            setup_description = json.load(fp)

        self.check_textures(setup_description, "Maya", warnings)
        self.check_textures(lookdev_description, "Blender", warnings, check_lo=False)

        setup_meshes = set(
            mesh['shape'].rsplit(':', 1)[-1].lower().replace('_', '').replace('-', '')
            for mesh in setup_description.get("meshes", dict()).values() if 'shape' in mesh
        )

        if not setup_description["meshes"]:
            if not isinstance(self._asset, LibraryTask):
                warnings.append("Cannot find any mesh in Maya Setup ! (Please check BKSN)")
        else:
            for mesh_name, data in lookdev_description.get("meshes", dict()).items():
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

        self.check_c_rig_add(setup_description, warnings)
        self.check_blender_root_and_ids(lookdev_description, warnings)

        if warnings:
            for warning in warnings:
                logger.warning(warning)
        self._last_check.set(time.time())
        return warnings

    def on_validate(self, product):
        super(ActorizationTask, self).on_validate(product)
        if isinstance(product, MayaAnimActor):
            asset_description = self.get_product_of_type(MayaAssetDescription, create=True)
            asset_description.main_source.set(product)
            asset_description.generate(force=True, do_publish=True, do_validate=True)
        elif isinstance(product, BlenderActorRenderHI):
            asset_description = self.get_product_of_type(BlenderAssetDescription, create=True)
            asset_description.main_source.set(product)
            asset_description.generate(force=True, do_publish=True, do_validate=True)
        elif isinstance(product, MayaAssetDescription) or isinstance(product, BlenderAssetDescription):
            job = self.sanity_check_jobs.create_job(force=True)
            job.submit()
            self.sanity_check_jobs.touch()
            job.touch()

