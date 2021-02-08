# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
from collections import OrderedDict
from kabaret import flow


from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction


from smks_studio.flow.supa_nexus.dpa.file.product import Products, Product
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson


from .asset_task import AssetProductTask


class BlenderActor(BlenderProduct):

    MATERIALS_OUTPUT_NAMES = ['hi']
    TEXTURES_MAP_QUALITY = 'hi'

    def _update_main_source(self):
        pass

    def pre_make_product(self):
        try:
            product = self._asset.get_task("Lookdev").default_product()
        except flow.MappedNameError:
            return
        if product:
            input = self._task.inputs.add_input_from_product(product)
            if not self.main_source.get():
                self.main_source.set(input)

    def switch_material_quality(self):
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

        for image in bpy.data.images:
            new_path = image.filepath.replace('\\', '/')\
                .replace("/hi/", "/%s/" % self.TEXTURES_MAP_QUALITY) \
                .replace("/lo/", "/%s/" % self.TEXTURES_MAP_QUALITY)
            if not os.path.exists(new_path):
                dir_path = os.path.dirname(new_path)
                if os.path.isdir(dir_path):
                    basename = os.path.splitext(os.path.basename(new_path))[0]
                    for element in os.listdir(dir_path):
                        if os.path.splitext(element)[0] == basename:
                            image.filepath = os.path.join(dir_path, element)
                            continue
            else:
                image.filepath = new_path

    def configure_actor(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.flow.common.dcc_scripts.blender import lighting

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        for object in bpy.data.objects:
            utils.set_maya_name_attribute([object])
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object["Actor_Version"] = version

            object.select_set(True)
            #bpy.ops.object.transforms_to_deltas(mode='ALL')
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        utils.unselect_all()

        project = self.root().project()
        lib_aov = self._task.inputs.add_input_from_file(project.common_resources.lighting.aov_library)

        for aov in ("normal_camera", "position_world"):
            lighting.assign_aov(aov, aov_library_file=lib_aov.path())

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        if main_source:
            utils.append_blender_objects(main_source.get_direct_read_path(),
                                         collection_pattern="*%s*:MODEL*" % self._asset.name())
        else:
            raise RuntimeError("Cannot make Actor: there is no main source !")

        self.switch_material_quality()
        self.configure_actor()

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
    MATERIALS_OUTPUT_NAMES = ['md', 'lo']

    @classmethod
    def type_name(cls):
        return "Actor Render MD"


class BlenderActorRenderLO(BlenderActor):
    FAMILY = 'ActorRenderLO'
    MATERIALS_OUTPUT_NAMES = ['lo', 'md']
    TEXTURES_MAP_QUALITY = 'lo'

    @classmethod
    def type_name(cls):
        return "Actor Render LO"


class BlenderActorRenderProxy(BlenderActor):
    FAMILY = 'ActorRenderProxy'
    MATERIALS_OUTPUT_NAMES = ['lo', 'md']
    TEXTURES_MAP_QUALITY = 'lo'

    @classmethod
    def type_name(cls):
        return "Actor Render Proxy"

    def configure_actor(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderActorRenderProxy, self).configure_actor()

        for object in bpy.data.objects:
            if object.type == "MESH":
                for modifier in object.modifiers:
                    if "SMOOTH" in modifier.type or modifier.type == "SUBSURF":
                        modifier.show_viewport = False
                        modifier.show_render = False
                modifier = object.modifiers.new("Decimate", "DECIMATE")
                modifier.ratio = 0.15
                utils.set_object_as_current(object)
                bpy.ops.object.modifier_apply(modifier=modifier.name)


class MayaActor(MayaProduct):

    def get_setup_input(self):
        from .setup import SetupTask, SetupProduct, MayaProduct
        setup_task = self._asset.get_task_of_type(SetupTask)
        if setup_task:
            product = setup_task.get_product_of_type(SetupProduct) or setup_task.get_product_of_type(MayaProduct)
            if product and os.path.exists(product.get_direct_read_path()):
                return self._task.inputs.add_input_from_product(product)
        return None

    def get_lookdev_input(self):
        from .lookdev import LookdevTask, BlenderModellingFBX
        lookdev_task = self._asset.get_task_of_type(LookdevTask)
        if lookdev_task:
            product = lookdev_task.get_product_of_type(BlenderModellingFBX)
            if product:
                return self._task.inputs.add_input_from_product(product)
        return None

    def pre_make_product(self):
        setup_input = self.get_setup_input()
        if setup_input:
            self.main_source.set(setup_input)
            return
        lookdev_input = self.get_lookdev_input()
        if lookdev_input:
            self.main_source.set(lookdev_input)

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.remove_smooth_preview()
        utils.reap_references(worker.message)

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

    def post_configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import compute_smart_path, make_smart_path

        textures_path_cache = dict()
        for texture_attr, path in shading.textures_path():
            path = compute_smart_path(path)
            if not os.path.exists(path):
                path = self.find_texture_path(path, textures_path_cache, worker.message) or path
            cmds.setAttr(texture_attr, make_smart_path(path), type="string")
        utils.fix_broken_shader()

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        self.file.trash_local()

        job.set_progress(0, 100, "Initialize")
        if main_source:
            utils.import_file(main_source.get_direct_read_path())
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


class MayaLayoutActor(MayaActor):

    FAMILY = 'ActorLayout'

    def pre_configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_core.rigging.actor import actorize
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name, get_shapes_to_export
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import unlockChildrenOf, unlock_assets_from_list
        from smks_core.rigging.name import RABBIDS_NAMING_CONVENTION

        super(MayaLayoutActor, self).pre_configure_scene(job, worker)

        meshes = utils.list_set_content(get_bksn_name(self._asset.name())) or cmds.ls(geometry=True, l=True)
        meshes = [mesh for mesh in meshes if 'c_rigadd' not in mesh.lower()]
        if not meshes:
            raise RuntimeError("Cannot find any meshes in %s" % get_bksn_name(self._asset.name()))

        unlock_assets_from_list(meshes)
        unlockChildrenOf("ALL", ["msh_specu"])

        if len(cmds.ls("WORLD", l=True)) > 1:
            raise RuntimeError("Many 'WORLD' detected !")

        world_ctrl = []
        for ctrl in ("Offset_w*", "Offset_fly", "WORLD", "*WALK", "*FLY"):
            world_ctrl += cmds.ls(ctrl, l=True)

        to_keep = set()

        parents = utils.get_shapes_transforms(meshes)
        if world_ctrl:
            for ctrl in world_ctrl:
                if not cmds.objExists(ctrl):
                    world_ctrl.remove(ctrl)
                    continue
                utils.unlock_transforms(ctrl)
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except:
                    pass
                to_delete = []

                for child in cmds.ls("%s|*" % ctrl, transforms=True, l=True):
                    if child not in world_ctrl:
                        sub_children = cmds.listRelatives(child, allDescendents=True)
                        if not sub_children or not any(sub_child not in parents for sub_child in sub_children):
                            to_delete.append(child)

                worker.message("DELETE", to_delete)
                cmds.delete(to_delete)
            if parents:
                parent = cmds.ls("c_FLY", l=True, v=True) or cmds.ls("c_WALK", l=True, v=True) or world_ctrl[-1]
                for mesh_parent in parents:

                    if not cmds.objExists(mesh_parent):
                        continue
                    worker.message("Move %s" % mesh_parent)
                    utils.unlock_transforms(mesh_parent)
                    try:
                        new_parent = cmds.parent(mesh_parent, parent)
                    except Exception:
                        pass
                    else:
                        to_keep.update(new_parent)

            else:
                to_keep.update(meshes)
            worker.message(to_keep)
            to_keep.update(world_ctrl)
        else:
            if parents:
                ctrls = actorize(list(parents), add_anim_grp=False, add_root_grp=True, add_vray_attr=False,
                                 add_bksn=False, add_fly=True, naming_convention=RABBIDS_NAMING_CONVENTION)
            else:
                ctrls = actorize(meshes, add_anim_grp=False, add_root_grp=True, add_vray_attr=False, add_bksn=False,
                                 add_fly=True, naming_convention=RABBIDS_NAMING_CONVENTION)
            to_keep.update(get_shapes_to_export(ctrls, worker.message))
        to_keep.update(cmds.ls("*c_rigAdd", l=True))

        for o in list(to_keep):
            if cmds.objExists(o):
                to_keep.update(utils.get_relatives(o))
            else:
                to_keep.remove(o)

        utils.delete_all_leaves(to_keep=to_keep)
        utils.clean_unsed_transforms(to_keep=to_keep)


    FAMILY = 'ActorLayout'
    products = flow.Parent()

    @classmethod
    def type_name(cls):
        return "Maya Layout Actor"

    def pre_make_product(self):
        from .setup import SetupTask
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        alembic_file = self.products.get_product_of_type(MayaGPUCacheActor)
        if alembic_file:
            self.main_source.set(alembic_file)
            return

        product = self._asset.get_task_of_type(SetupTask).get_product_of_type(MayaAlembicBaked)
        if product and not self.main_source.get():
            input = self._task.inputs.add_input_from_product(product)
            self.main_source.set(input)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_core.rigging.name import RABBIDS_NAMING_CONVENTION

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.rigging.actor import actorize
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_core.utils.maya.bounding_boxes import get_node_dimensions

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        self.file.trash_local()
        export_path = self.file.path()

        setup_input = self.get_setup_input()

        if setup_input and os.path.exists(setup_input.get_direct_read_path()):
            utils.open_scene(setup_input.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)

        nodes = utils.import_file(source_path)
        # node = bake.import_gpu_cache(source_path, "%sCache" % self._asset.name(), worker.message)

        for node in nodes:
            print(node)
            cmds.setAttr("%s.overrideEnabled" % node, True)
            cmds.setAttr("%s.overrideDisplayType" % node, 2)
            parent_node = '|{0}'.format(node.split('|')[1])

        dimension = get_node_dimensions(parent_node)

        world_ctrl = []
        for ctrl in ("Offset_w*", "Offset_fly", "WORLD", "*WALK", "*FLY"):
            world_ctrl += cmds.ls(ctrl, l=True)

        if world_ctrl:
            for ctrl in world_ctrl:
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except RuntimeError:
                    pass
            to_keep = set(world_ctrl)
            to_keep.update(nodes)
            to_keep.update(utils.all_parents(world_ctrl))
            to_keep.update(utils.get_relatives(parent_node) + cmds.ls(node, l=True))
            worker.message(sorted(to_keep, key=lambda x: len(x)))
            for object in cmds.ls("*", transforms=True, l=True):
                if not cmds.objExists(object) or object in to_keep:
                    continue
                worker.message("Delete %s" % object)
                cmds.delete(object)
            parent = cmds.ls("c_FLY", l=True, v=True) or cmds.ls("c_WALK", l=True, v=True) or world_ctrl[-1]
            cmds.parent(parent_node, parent)
        else:
            actorize([parent_node], size=max(dimension[0], dimension[2]), add_anim_grp=False, add_root_grp=True,
                     add_vray_attr=False, add_bksn=False, add_fly=True, naming_convention=RABBIDS_NAMING_CONVENTION)

        utils.save_scene(str(export_path), worker.message)

        if job.do_publish.get():
            worker.message("Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class MayaAnimActor(MayaActor):
    FAMILY = 'ActorAnim'


class MayaGPUActor(MayaActor):
    FAMILY = 'ActorGPU'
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

        product = self._asset.get_task_of_type(SetupTask).get_product_of_type(MayaAlembicBaked)
        if product and not self.main_source.get():
            input = self._task.inputs.add_input_from_product(product)
            self.main_source.set(input)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_core.rigging.name import RABBIDS_NAMING_CONVENTION

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.rigging.actor import actorize
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_core.utils.maya.bounding_boxes import get_node_dimensions

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        self.file.trash_local()
        export_path = self.file.path()

        setup_input = self.get_setup_input()

        if setup_input and os.path.exists(setup_input.get_direct_read_path()):
            utils.open_scene(setup_input.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)

        alembic_nodes = utils.import_file(source_path)
        dimension = [1, 1, 1]
        for shape in cmds.ls(alembic_nodes, shapes=True, long=True):
            parent_node = shape[0][1:].split('|')[0] or shape[0]
            try:
                dimension = get_node_dimensions(parent_node)
            except Exception as e:
                worker.message("Cannot process dimension of %s: %r" % (parent_node, e))

        node = bake.import_gpu_cache(source_path, "%sCache" % self._asset.name(), worker.message)
        cmds.setAttr("%s.overrideEnabled" % node, True)
        cmds.setAttr("%s.overrideDisplayType" % node, 2)

        world_ctrl = []
        for ctrl in ("Offset_w*", "Offset_fly", "WORLD", "*WALK", "*FLY"):
            world_ctrl += cmds.ls(ctrl, l=True)

        if world_ctrl:
            for ctrl in world_ctrl:
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except RuntimeError:
                    pass
            to_keep = set(world_ctrl)
            to_keep.update(utils.all_parents(world_ctrl))
            to_keep.update(utils.get_relatives(node) + cmds.ls(node, l=True))
            worker.message(sorted(to_keep, key=lambda x: len(x)))
            for object in cmds.ls("*", transforms=True, l=True):
                if not cmds.objExists(object) or object in to_keep:
                    continue
                worker.message("Delete %s" % object)
                worker.message("Delete %s" % object)
                cmds.delete(object)
            parent = cmds.ls("c_FLY", l=True, v=True) or cmds.ls("c_WALK", l=True, v=True) or world_ctrl[-1]
            cmds.parent(node, parent)
        else:
            actorize([node], size=max(dimension[0], dimension[2]), add_anim_grp=False, add_root_grp=True,
                     add_vray_attr=False, add_bksn=False, add_fly=True, naming_convention=RABBIDS_NAMING_CONVENTION)
            cmds.delete(alembic_nodes)

        self.post_configure_scene(job, worker)

        utils.save_scene(str(export_path), worker.message)

        if job.do_publish.get():
            worker.message("Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From %s:%s" % (main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class MayaGPUCacheActor(MayaActor):
    FAMILY = 'ActorGPUCache'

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
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya import generate_double_export_abc
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        self.file.pull_empty()

        worker.set_progress(0, 2, 'Opening Scene.')
        maya_utils.open_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        self.pre_configure_scene(job, worker)
        self.post_configure_scene(job, worker)
        worker.set_progress(1, 2, 'Baking Scene.')

        asset_name = self._asset.name()
        if ActorizationTask.alembic_from_double_export is True:
            generate_double_export_abc.generate_double_export_alembic(asset_name, self.file.working_path())
        else:
            generate_alembic.generateAlembic(asset_name, get_bksn_name(asset_name),
                                             self.file.working_path())

        bake.export_gpu_cache(self.file.working_path(),
                              objects=utils.list_set_content(bake.get_bksn_name(asset_name)),
                              start=1, end=1, messager=worker.message)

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
    FAMILY = 'ActorGEO'

    @classmethod
    def type_name(cls):
        return "Maya GEO Actor"

    def pre_configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import unlockChildrenOf, unlock_assets_from_list

        super(MayaGeoActor, self).pre_configure_scene(job, worker)

        meshes = utils.list_set_content(get_bksn_name(self._asset.name()))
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
    FAMILY = 'ActorAssembly_AD'

    @classmethod
    def type_name(cls):
        return "Maya Assembly"

    def pre_make_product(self):
        from .setup import SetupTask, MayaAlembicBaked
        product = self._asset.get_task_of_type(SetupTask).get_product_of_type(MayaAlembicBaked)
        if product:
            self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.maya import utils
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

        utils.save_scene(self.file.path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class SceneDescriptionActor(SceneDescriptionJson):

    @classmethod
    def type_name(cls):
        return "Scene Description Actor"

    def get_make_product_job_type(self):
        from smks_studio.flow.supa_nexus.dpa.file.product import MakeProductJob
        return MakeProductJob

    def pre_make_product(self):
        from smks_studio.utils.file import file_modification_date
        from .setup import SetupTask
        from .lookdev import LookdevTask

        product_l = self._asset.get_task_of_type(LookdevTask).get_product_of_type(SceneDescriptionJson)
        product_s = self._asset.get_task_of_type(SetupTask).get_product_of_type(SceneDescriptionJson)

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
            self.file.touch()


class ActorsChoices(flow.values.MultiChoiceValue):

    CHOICES = OrderedDict([
        (BlenderActorRenderUHI.type_name(), BlenderActorRenderUHI),
        (BlenderActorRenderHI.type_name(), BlenderActorRenderHI),
        (BlenderActorRenderMD.type_name(), BlenderActorRenderMD),
        (BlenderActorRenderLO.type_name(), BlenderActorRenderLO),
        (BlenderActorRenderProxy.type_name(), BlenderActorRenderProxy),
        (MayaAnimActor.type_name(), MayaAnimActor),
        (MayaLayoutActor.type_name(), MayaLayoutActor),
        (MayaGPUCacheActor.type_name(), MayaGPUCacheActor),
        (MayaGPUActor.type_name(), MayaGPUActor),
        (MayaGeoActor.type_name(), MayaGeoActor),
        (MayaAssemblyActor.type_name(), MayaAssemblyActor),
        (SceneDescriptionActor.type_name(), SceneDescriptionActor),
    ])

    @classmethod
    def default(cls):
        return list(cls.CHOICES.keys())

    def choices(self):
        return list(self.CHOICES.keys())

    def get_actors_type(self):
        return [self.CHOICES[key] for key in self.get()]


class AddActorsAction(SmksAction):
    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param(ActorsChoices.default(), ActorsChoices)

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

    STRICT_CHOICES = False
    _task = flow.Parent(2)

    def __init__(self, parent, name):
        super(ExistingActorsChoices, self).__init__(parent, name)

    def choices(self):
        choices = self._task.outputs.mapped_names()
        self.set_default_value(choices)
        if choices and not self.get():
            self.set(choices)
        return choices

    def get_actors(self):
        return [self._task.outputs.get_mapped(name) for name in self.get()]


class BuildActorsAction(SmksAction):
    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param([], ExistingActorsChoices)

    DEFAULT_MESSAGE = "Build Actors:"
    OK = "Build"

    def __init__(self, parent, name):
        super(BuildActorsAction, self).__init__(parent, name)
        self._thread = None

    def process(self, actors):
        import time
        for actor in actors:
            time.sleep(1)
            if not self._thread:
                break
            actor.generate(do_publish=True, do_validate=True).wait(1)

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        if self._thread:
            thread = self._thread
            self._thread = None
            thread.join()
        self._thread = threading.Thread(target=self.process, args=[self.actors.get_actors()])
        self._thread.start()


class ActorOutputs(Products):

    PREDEFINED = (
        MayaAnimActor, MayaLayoutActor, BlenderActorRenderHI, BlenderActorRenderLO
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

    def add(self, basename, object_type=None):
        product = self.get_product_of_type(object_type)
        if not product:
            product = super(ActorOutputs, self).add(basename, object_type)
        product.pre_make_product()
        return product


class ActorizationTask(AssetProductTask):
    TYPENAME = 'Actorize'
    ICON = "actor"

    works = copy_child(AssetProductTask.works).ui(expanded=False, hidden=True)
    outputs = copy_child(AssetProductTask.outputs, ActorOutputs).ui(expanded=True)

    add_actors_action = flow.Child(AddActorsAction).ui(label="Add Actors...")
    build_actors_action = flow.Child(BuildActorsAction).ui(label="Build Actors...")
    alembic_from_double_export = flow.BoolParam().ui(icon="actor")


    def __init__(self, parent, name):
        super(ActorizationTask, self).__init__(parent, name)
        self._thread = None

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return [BlenderActorRenderUHI, BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
                BlenderActorRenderProxy, MayaAnimActor, MayaAssemblyActor, MayaGPUCacheActor, MayaGPUActor]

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
        for type in actors_type:
            if isinstance(type, str):
                type = ActorsChoices.CHOICES.get(type)
            actor = self.outputs.get_product_of_type(type)
            if not actor:
                actor = self.outputs.add("", type)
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

