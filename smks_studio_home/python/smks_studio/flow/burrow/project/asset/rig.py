# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import json

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.file.json_file import JsonFile
from smks_kabaret.flow import indexed_relation
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
from smks_studio.flow.burrow.work_files.maya import BuildMayaWorkJob, MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext, ShapeRenamer
from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.supa_nexus.dpa.file.input import VersionableInput
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from .actors import MayaGeoActor, MayaActor
from .asset_task import AssetInputs, AssetProductTask
from .shared import MayaPosingOutputAlembic
from ...work_files.maya.rig import MayaRigWork
from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic


class RigModAlembic(MayaModAlembic):
    SET_SUFFIX = "_bake_output"


class MayaAdditionalOutputAlembic(MayaAlembicBaked):
    TYPENAME = "AdditionalOutput"
    SET_SUFFIX = "_additional_output"

    def get_export_set_name(self):
        return self.get_asset().get_additional_output_set_name()

    def get_descendants(self):
        return False


class RigProduct(MayaProduct):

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

    def delete_non_deformer_history(self, worker):
        import maya.cmds as cmds

        for shape in cmds.ls(geometry=True):
            try:
                cmds.select([shape])
                cmds.bakePartialHistory(prePostDeformers=True)
            except Exception as e:
                worker.warning(str(e))

    def _process_scene(self, job, worker):
        import maya.cmds as cmds
        from third_party.smks_core.utils.maya.animation import remove_all_anim_curves
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import compute_smart_path, make_smart_path
        utils.reap_references(worker.message)

        worker.message("Process Shaders")
        textures_path_cache = dict()
        for texture_attr, path in shading.textures_path():
            path = compute_smart_path(path)
            if not path.strip():
                worker.warning("%s is empty !" % texture_attr)
                cmds.delete(texture_attr.split('.', 1)[0])
                continue
            if not os.path.exists(path):
                worker.message("Repath {}".format(path))
                path = self.find_texture_path(path, textures_path_cache, worker.message) or path
            cmds.setAttr(texture_attr, make_smart_path(path), type="string")

        # self.delete_non_deformer_history(worker)
        self.set_bksn()
        utils.fix_broken_shader(worker.message)
        remove_all_anim_curves()  # temporary solution, must be driven with a parameter

    def set_bksn(self):

        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        geo_group = 'GEO'
        bksn_name = bake.get_bksn_name(self._asset.name())

        if not cmds.objExists(bksn_name):
            bksn_objects = self._get_all_bksn_objects([geo_group])
            maya_utils.add_objects_to_set(bksn_objects, bksn_name)

    def _get_all_bksn_objects(self, grps):

        import maya.cmds as cmds

        obj_list = []
        for grp in grps:

            if not cmds.objExists(grp):
                continue

            child_list = cmds.listRelatives(grp, f=1)
            if not child_list:
                continue

            for child in child_list:

                try:
                    is_mesh = cmds.objectType(child, i='mesh')
                except:
                    cmds.error(
                        '"%s" is not a unique name, please use the "get homonyms" tool in the mod section '
                        'of the supa tools and fix all clashing names before validate' % child)

                if is_mesh:
                    obj_list.append(grp)
                else:
                    obj_list.extend(self._get_all_bksn_objects(grps=[child]))

        return obj_list


class ForRigInput(VersionableInput):
    source = flow.Connection(Product)

    _maya_context = flow.Child(MayaWorkContext)

    def get_context_node(self):
        return self._maya_context

    def _injection_provider(cls, slot_name, default_type):
        return MayaBinaryScene

    def get_build_input_job_type(self):
        return BuildMayaWorkJob

    def is_ref_valid(self):
        if self.source.get():
            return True
        else:
            return False

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def update_from_source(self, source, wait_timeout=0):
        self.initialize(do_publish=True, do_validate=True)

    def _ingest_source(self, worker, source, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        input_path = source.get_direct_read_path()
        ext = os.path.splitext(input_path)[1]

        if ext in ('.mb', '.ma', '.fbx', '.abc'):
            nodes = maya_utils.import_file(input_path, preserve_references=False)

            # If it is an FBX we need to freeze transform the rotation and scale
            maya_utils.apply_transforms(maya_utils.ls("|*"))
            maya_utils.remove_transforms(maya_utils.ls("*"))
            maya_utils.apply_transforms(maya_utils.ls("*"))

            maya_utils.apply_pipeline_scale(maya_utils.ls("*"), ext,
                                            source.export_origin.get(),
                                            source.scale_info.get())

            maya_utils.apply_transforms(maya_utils.ls("*"))

        maya_utils.conform_objects_names(messager=worker.message)

    def _ingest_input(self, worker, main_source_path, input):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.common.dcc_scripts.maya import shading

        input_path = input.get_direct_read_path()

        if isinstance(input, ProductRefInput) or isinstance(input, VersionableInput):
            if isinstance(input, ProductRefInput):
                product = input.product.get()
                if isinstance(product, TexturesFolderProduct):
                    input_path = product.get_direct_read_path(product.LOW_DIR)
                    worker.message("Input %r:%s" % (product, input_path))
                    shading.repath_texture(input_path, worker.message)
                    return

    def configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.remove_smooth_preview()

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(ForRigInput, self).build(job, worker)

        is_update = job.update.get()
        source = self.source.get()
        if not source:
            raise RuntimeError("No source found for building this input !")

        self._ingest_source(worker, source, is_update)

        self.configure_scene(job, worker)

        maya_utils.save_scene(self.file.working_path(), worker.message)
        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())


class AddForRigInput(SmksAction):
    from smks_studio.flow.burrow.project.asset.asset_task import TaskChoice
    _inputs = flow.Parent()
    _tasks = flow.Parent(3)

    source_task = flow.Param('', TaskChoice)

    DEFAULT_MESSAGE = "Add ForRig Input:"
    OK = "Add"

    def run(self, button):
        from ...products.cross_dcc.modelling import ModAlembic
        from ...products.blender.modelling import BlenderModellingFBX

        if button is self.CANCEL:
            return

        input = self._inputs.add("ForRig", ForRigInput)
        source_task = self.source_task.get_task()

        for product in source_task.products.mapped_items():
            if isinstance(product, (MayaAlembicBaked, BlenderModellingFBX)):
                input.source.set(product)
                break
        input.initialize(do_publish=True, do_validate=True)
        self._inputs.touch()


class RigInputs(AssetInputs):
    add_for_rig_input = flow.Child(AddForRigInput)


class RigTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        rig = prod_tracker.rig_task_name.get()

        return [rig]


class RigTask(AssetProductTask):
    TYPENAME = 'Rig'
    TASK_SHORT_TYPE = "RIG"
    DEFAULT_ENV = "Anim"
    ICON = 'rig'
    task_tracker = indexed_relation(flow.Child(RigTaskTracker), 1)

    inputs = copy_child(AssetProductTask.inputs, RigInputs)

    def __init__(self, parent, name):
        super(RigTask, self).__init__(parent, name)

        self._thread = None

    @classmethod
    def enabled_casting_actor_types(cls):
        return [
            MayaAnimActor, MayaGeoActor,
            MayaLayoutActor, MayaGPUActor
        ]

    def available_work_types(self):
        return [MayaRigWork]

    def get_default_work_type(self, for_basename=''):
        return MayaRigWork

    def available_product_types(self):
        return [RigModAlembic,
                MayaAnimActor,
                MayaGPUActor,
                MayaGPUCacheActor,
                MayaPosingOutputAlembic,
                MayaAdditionalOutputAlembic,
                MayaAnimActorCheck]

    def get_default_product_type(self):
        return None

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

    def build_actors(self):
        import threading

        actor_types = [MayaAnimActor, MayaGPUCacheActor]
        actors = []

        for actor_type in actor_types:
            actor = self.outputs.get_product_of_type(actor_type, create=True)
            actor.pre_make_product()
            actors.append(actor)
        self._thread = threading.Thread(target=self.process_actors, args=[actors, True])
        self._thread.start()
        self.outputs.touch()

    def on_validate(self, product):
        super(RigTask, self).on_validate(product)

        if isinstance(product, MayaRigWork):
            # TODO: What to do with the Maya Layout Actor?
            self.ensure_product_from_work(product, MayaAnimActor)
            self.ensure_product_from_work(product, MayaGPUCacheActor)
            self.ensure_product_from_work(product, MayaPosingOutputAlembic)
            self.ensure_product_from_work(product, MayaAdditionalOutputAlembic)

        product_anim_actor = self.get_product_of_type(MayaAnimActor)
        if isinstance(product_anim_actor, MayaAnimActor):
            self.ensure_product_from_work(product_anim_actor, MayaAnimActorCheck)

        if isinstance(product, MayaGPUCacheActor):
            self.ensure_product_from_work(product, MayaGPUActor)

        self.works.touch()


class MayaLayoutActor(MayaActor):
    """
    Maya actor which import RigProduct but clean it to get the less controllers and rig stuff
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
            world_ctrl = actorize(
                meshes,
                size=max(dimension[0], dimension[2]),
                add_anim_grp=False,
                add_rig_root_grp=True,
                add_bake_output_set=False,
                add_fly=True
            )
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

        worker.set_progress(9, 10, "Post Configure")
        self.post_configure_scene(job, worker)

        worker.set_progress(9, 10, "Saving")

        utils.export_scene(str(self.file_path()), objects=world_ctrls + meshes,
                           messager=worker.message)
        self._publish_from_job(worker, job)


class MayaAnimActorCheck(MayaProduct):
    TYPENAME = "ActorAnimCheck"

    def dict_shader(self, attribut):
        import maya.cmds as cmds
        dict_res = {}
        for item in cmds.ls(type='shape'):
            shading_engine = cmds.listConnections(item, type='shadingEngine')
            if shading_engine:
                shader = f'{shading_engine[0]}.{attribut}'
                res = cmds.listConnections(shader, source=True)
                if res:
                    dict_res[item] = res[0]
        return dict_res

    def compare_dict(self, actor_anim_shaders, shading_shaders):
        result = []
        if actor_anim_shaders and shading_shaders:
            for key in actor_anim_shaders.keys():
                if key in shading_shaders.keys():
                    if actor_anim_shaders[key] != shading_shaders[key]:
                        result.append([key, actor_anim_shaders[key], shading_shaders[key]])
        if len(result) > 0:
            return {"Error": result}
        else:
            return {"OK": result}

    def build(self, job, worker):
        """
        One of the main methods, it is used in the initialisation process/job to build the file.
        Use worker to notify the progression of your build
        It's run in a mayapy process so you can use maya.cmds
        :param LocalJob job: the Job object describing and running the initialisation process
        :param worker.WorkerSession worker: Kabaret session which host the job
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask

        super(MayaProduct, self).build(job, worker)
        product_file = self.file.path()
        source = self.main_source.get()
        actor_anim_shaders = {}
        entity = self.get_task().get_entity()
        shading_work = entity.get_task_of_type(MayaShadingTask).get_default_work()
        path_shading_work = shading_work.get_direct_read_path()
        shading_shaders = {}

        worker.set_progress(0, 2, 'Check Actor Anim Scene.')
        if source:
            maya_assets_module.open_scene(source.get_direct_read_path(), self.get_maya_settings(),
                                          worker.message)
            actor_anim_shaders = self.dict_shader("surfaceShader")
        worker.set_progress(1, 2, 'Check Shading Scene.')
        if shading_work:
            maya_assets_module.open_scene(path_shading_work, self.get_maya_settings(),
                                          worker.message)
            shading_shaders = self.dict_shader("aiSurfaceShader")

        with open(product_file, 'w') as json_file:
            json.dump(self.compare_dict(actor_anim_shaders, shading_shaders), json_file, indent=4)
        self.file.do_publish("Check Done", job.do_validate.get())
        self.file.touch()

    def _injection_provider(self, slot_name, default_type):
        return JsonFile


class MayaAnimActor(MayaActor):
    TYPENAME = "ActorAnim"

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_core.naming_conventions import DEFAULT_NAMING_CONVENTION
        from smks_core.rigging.elements import RigElements

        super(MayaAnimActor, self).pre_configure_scene(job, worker)

        naming_convention = DEFAULT_NAMING_CONVENTION
        core_name = naming_convention.get_first_controller_name()

        first_controller_name = naming_convention.get_name(core_name=core_name,
                                                           item_type=RigElements.CONTROLLER,
                                                           side=None, extra_part='')
        try:
            maya_utils.cmds.addAttr(
                first_controller_name,
                ln="version",
                dataType="string",
            )
            maya_utils.cmds.setAttr(
                "{}.version".format(first_controller_name),
                self.file.compute_new_version(),
                type="string",
                lock=True
            )

        except Exception as e:
            print("Add version attribute failed: {}".format(e))

        self.retrieve_shader()


class MayaGPUActor(MayaActor):
    """
    Maya Actor which contains GPU Cache and setup it with main controllers WORLD, WALK, FLY
    """
    TYPENAME = 'ActorGPU'
    products = flow.Parent()
    CONTROLLER_SET_SUFFIX = "_gpu_controller"

    @classmethod
    def type_name(cls):
        return "Maya GPU Actor"

    def pre_make_product(self):
        gpu_cache = self.products.get_product_of_type(MayaGPUCacheActor)
        if gpu_cache:
            self.main_source.set(gpu_cache)
            return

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

        gpu_controller_set = self.get_asset().get_gpu_controller_set_name()
        world_ctrl = utils.filter_set_content(
            gpu_controller_set,
            object_types=["transform"],
            all_descendants=False
        )

        # if not world_ctrl:
        #     worker.warning("Cannot find controllers from {}".format(gpu_controller_set))
        #     # TODO: Use a projet parameters to define naming convention
        #     for ctrl in get_convention("Supamonks").get_core_controllers().values():
        #         world_ctrl += cmds.ls(ctrl, l=True)

        if world_ctrl:
            worker.message("Use controllers {}".format(world_ctrl[0]))
            for ctrl in world_ctrl:
                try:
                    cmds.setAttr("%s.visibility" % ctrl, 1)
                except RuntimeError:
                    pass
            parent = world_ctrl[-1]
            cmds.parent(cache_node, parent)
        else:
            worker.cancel("Cannot find GPU controllers")
            return None
        utils.lock_transforms(cache_node)
        return world_ctrl

    def build(self, job, worker):
        import maya.cmds as cmds

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()
        self.file.trash_local()
        export_path = self.file.path()

        if not isinstance(main_source, Product):
            raise RuntimeError("Expected a gpu product as main source")

        rig_work = main_source.main_source.get()
        if not isinstance(rig_work, MayaWork):
            raise RuntimeError("Expected a maya work as {} source".format(main_source))

        worker.set_progress(1, 10, "Init scene")

        utils.open_new_scene(export_path, self.get_maya_settings(), worker.message)

        worker.set_progress(3, 10, "Import Cache {}".format(main_source))
        node = bake.import_gpu_cache(source_path,
                                     "{}Cache".format(self._asset.name(), messager=worker.message))
        cmds.setAttr("%s.overrideEnabled" % node, False)
        cmds.setAttr("%s.overrideDisplayType" % node, 2)

        worker.set_progress(7, 10, "Actorize Cache")
        utils.import_file(
            rig_work.get_direct_read_path(), messager=worker.message,
            namespace="", preserve_references=False
        )
        world_ctrls = self.actorize_cache(source_path, node, worker)
        worker.set_progress(8, 10, "Cleanup")

        to_keep = world_ctrls + utils.cmds.listRelatives(node, allDescendents=True, f=True)
        utils.delete_others(to_keep)
        utils.clean_unsed_transforms()

        self.post_configure_scene(job, worker)

        worker.set_progress(9, 10, "Saving")
        self.save_and_publish(worker, job)
        self.send_to_actorize_task()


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
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        self.file.pull_empty()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        self.retrieve_shader()
        self.pre_configure_scene(job, worker)
        self.post_configure_scene(job, worker)
        worker.set_progress(1, 2, 'Baking Scene.')

        objects = utils.filter_set_content(self._asset.get_bake_output_set_name())
        objects = utils.ls(objects, visible=True)

        utils.delete_others(objects)

        bake.export_gpu_cache(
            self.file.local_path(),
            objects=utils.ls("|::*", transforms=True),
            start=1, end=1, messager=worker.message
        )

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

        self.send_to_actorize_task()
