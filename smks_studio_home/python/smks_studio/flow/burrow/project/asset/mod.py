# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import threading

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksRelative
from smks_kabaret.flow import indexed_relation
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.burrow.work_files.maya import MayaWork, BuildMayaWorkJob
from smks_studio.flow.common.action.maya_client_actions import (
    AddToModOutputAction, RemoveFromModOutputAction,
    AddSubstanceOutputAction, ShapeRenamer,
    AddToModFacialOutputAction, RemoveFromModFacialOutputAction
)

from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext, \
    AddToPosingOutputAction, RemoveFromPosingOutputAction
from smks_studio.flow.common.dispatcher.submit.maya_submit import SubmitMayaRenderAction, MayaRenderSubmitGroup
from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.supa_nexus.dpa.file.input import VersionableInput
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from .asset_task import AssetProductTask, AssetInputs, AssetDispatcherTask
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
from smks_kabaret.values.choices import SmksMultiChoice
from .turn.turn import CreateTurnAction

from .shared import MayaPosingOutputAlembic


class ModProduct(MayaProduct):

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
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import compute_smart_path, make_smart_path
        utils.reap_references(worker.message)

        textures_path_cache = dict()
        for texture_attr, path in shading.textures_path():
            path = compute_smart_path(path)
            if not path.strip():
                worker.warning("%s is empty !" % texture_attr)
                cmds.delete(texture_attr.split('.', 1)[0])
                continue
            if not os.path.exists(path):
                path = self.find_texture_path(path, textures_path_cache, worker.message) or path
            cmds.setAttr(texture_attr, make_smart_path(path), type="string")

        # self.delete_non_deformer_history(worker)
        self.set_bksn()
        utils.fix_broken_shader()
        utils.reap_references(worker.message)
        utils.save_scene(self.file.path())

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
        errors = []

        for grp in grps:

            if not cmds.objExists(grp):
                continue

            child_list = cmds.listRelatives(grp, f=1)
            if not child_list:
                continue

            for child in child_list:
                try:
                    is_mesh = cmds.objectType(child, i='mesh')
                except Exception as e:
                    errors.append('Cannot check {}: {}'.format(child, e))
                    continue

                if is_mesh:
                    obj_list.append(grp)
                else:
                    obj_list.extend(self._get_all_bksn_objects(grps=[child]))

        if errors:
            logging.getLogger('kabaret.smks_studio.maya').error('\n'.join(errors))

        return obj_list


class ForModInput(VersionableInput):
    source = flow.Connection(Product)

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
            maya_utils.import_file(input_path, preserve_references=False)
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

        super(ForModInput, self).build(job, worker)

        is_update = job.update.get()
        source = self.source.get()
        if not source:
            raise RuntimeError("No source found for building this input !")

        self._ingest_source(worker, source, is_update)
        for input in self._task.inputs.mapped_items():
            self._ingest_input(worker, source.get_direct_read_path(), input)

        self.configure_scene(job, worker)

        maya_utils.save_scene(self.file.working_path(), worker.message)
        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())


class AddForModInput(SmksAction):
    _inputs = flow.Parent()
    _tasks = flow.Parent(3)

    source = flow.Connection(Product)

    DEFAULT_MESSAGE = "Add ForMod Input:"
    OK = "Add"

    def allow_context(self, context):
        from .shading import BlenderShadingTask
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        shading = self._tasks.get_task_of_type(BlenderShadingTask)
        if shading:
            fbx = shading.get_product_of_type(BlenderModellingFBX)
            if fbx:
                self.source.set(fbx)
        return super(AddForModInput, self).allow_context(context)

    def run(self, button):
        if button is self.CANCEL:
            return
        if not self.source.get():
            self.set_error_message("Please set a valid source !")
            return
        input = self._inputs.add("ForMod", ForModInput)
        input.source.set(self.source.get())
        input.initialize(do_publish=True, do_validate=True)
        self._inputs.touch()

    def update_from_source(self, source, wait_timeout=0):
        pass


class ModInputs(AssetInputs):
    add_for_rig_input = flow.Child(AddForModInput)


class MayaModAlembic(MayaAlembicBaked):
    TYPENAME = "ModOutput"
    SET_SUFFIX = "_mod_output"
    SMOOTH_ATTR = "subdivision_level"

    def get_objects_to_export(self, all_descendants=False):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        bksn_set_name = self._asset.get_bksn_set_name()
        mod_output_set_name = self.get_export_set_name()
        objects = maya_utils.list_set_content(bksn_set_name, all_descendants) + \
                  maya_utils.list_set_content(mod_output_set_name, all_descendants)
        return objects

    def get_export_set_name(self):
        return self.get_asset().get_mod_output_set_name()

    def get_attributes_to_export(self):
        return [self.SMOOTH_ATTR]
    
    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        super().pre_configure_scene(job, worker)

        selection = self.get_objects_to_export(True)
        maya_utils.cmds.select(selection, replace=True)

        for node in selection:
            if maya_utils.cmds.nodeType(node) == "mesh":
                for attribute in self.get_attributes_to_export():
                    attr_exists = maya_utils.cmds.attributeQuery(attribute, node=node, exists=True)
                    smooth_level_attribute = maya_utils.cmds.getAttr("{}.smoothLevel".format(node))
                    smooth_mesh_preview_attribute = "{}.displaySmoothMesh".format(node)
                    if not maya_utils.cmds.getAttr(smooth_mesh_preview_attribute): # Smooth Mesh Preview unchecked
                        logger = logging.getLogger("kabaret.smks_studio.maya")
                        logger.info(f"Attribute {smooth_mesh_preview_attribute} is equal to 0, Smooth Mesh Preview is unchecked")

                    if not attr_exists:
                        maya_utils.cmds.addAttr(node, longName=attribute, defaultValue=smooth_level_attribute)
                        maya_utils.cmds.setAttr("{}.{}".format(node, attribute), channelBox=True)
                    else:
                        maya_utils.cmds.setAttr("{}.{}".format(node, attribute), smooth_level_attribute, channelBox=True)


class MayaSmoothedModFBX(MayaModAlembic):
    TYPENAME = "SmoothedModOutput"

    def _injection_provider(self, slot_name, default_type):
        from smks_studio.flow.common.file.fbx import FBXScene
        return FBXScene

    def pre_configure_scene(self, job, worker):
        super().pre_configure_scene(job, worker)
        self.apply_smooth()

    def apply_smooth(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        smooth_plug = "{}.smooth".format(self.get_export_set_name())
        try:
            smooth = maya_utils.cmds.getAttr(smooth_plug)
        except ValueError:
            smooth = 0

        if not smooth:
            return

        for obj in maya_utils.filter_objects(self.get_objects_to_export(), object_types=["mesh"]):

            maya_utils.cmds.polySmooth(
                obj, mth=0, sdt=2, ovb=1, ofb=3, ofc=0, ost=0, ocr=0, dv=smooth, bnr=1,
                c=1, kb=1, ksb=1, khe=1, kt=1, kmb=1, suv=1, peh=0, sl=1, dpe=1,
                ps=0.1, ro=1, ch=1)

    def export(self):
        import maya.cmds as cmds
        import maya.mel as mel

        cmds.loadPlugin("fbxmaya.dll", quiet=True)

        objects = self.get_objects_to_export()
        product_file = self.file.path().replace("\\", "/")

        if objects:
            cmds.select(objects, replace=True)
            mel.eval('FBXExport -f "{}" -s'.format(product_file))


class MayaSubstanceFBX(MayaSmoothedModFBX):
    TYPENAME = "SubstanceOutput"
    SET_SUFFIX = "_substance_output"

    selection_set_name = flow.Param("")

    def get_export_set_name(self):
        return self.selection_set_name.get()


class UpdateInputsAction(SmksAction):
    ICON = "update"
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    DEFAULT_MESSAGE = "Import asset that are not in the scene and update all assets"

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return

        logger = logging.getLogger("kabaret.smks_studio.maya")

        self._work.update(only_missing=True)

        logger.info("Update Ended")


class SubstanceOutputChoices(SmksMultiChoice):
    def unfiltered_choices(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        choices = maya_utils.ls("*{}".format(MayaSubstanceFBX.SET_SUFFIX), type="objectSet")
        return choices


class ExportSubstanceOutputsAction(SmksAction):
    ICON = "substance_painter"
    _context = flow.Parent()
    substance_outputs = flow.Param([], SubstanceOutputChoices)

    def needs_dialog(self):
        return True

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        outputs = self._context.get_work().get_task().outputs
        if button == self.CANCEL:
            return
        maya_utils.cmds.undoInfo(openChunk=True)
        for selection_set_name in self.substance_outputs.get():
            output_name = selection_set_name[:-len(MayaSubstanceFBX.SET_SUFFIX)]
            if outputs.has_mapped_name(output_name):
                output = outputs.get_mapped(output_name)
            else:
                output = outputs.add(output_name, object_type=MayaSubstanceFBX)
            output.selection_set_name.set(selection_set_name)
            output.file.add_to_versioning()
            output.apply_smooth()
            output.export()
            output.do_publish("", True)
        maya_utils.cmds.undoInfo(closeChunk=True)
        maya_utils.cmds.undo()


class MayaModContext(MayaWorkContext):

    with flow.group("Outputs"):
        add_to_mod_output = flow.Child(AddToModOutputAction)
        remove_from_mod_output = flow.Child(RemoveFromModOutputAction)
        add_to_posing_output = flow.Child(AddToPosingOutputAction)
        add_to_mod_facial_output = flow.Child(AddToModFacialOutputAction)
        remove_from_mod_facial_output = flow.Child(RemoveFromModFacialOutputAction)
        remove_from_posing_output = flow.Child(RemoveFromPosingOutputAction)
        add_substance_output = flow.Child(AddSubstanceOutputAction)
        export_substance_outputs = flow.Child(ExportSubstanceOutputsAction)
    # submit_group = flow.Child(MayaTurnRenderSubmitGroup).ui(hidden=True)
    # submit = SmksRelative(default_type=flow.Action)

    with flow.group("Turn"):
        create_turn = flow.Child(CreateTurnAction)

    with flow.group("Tools"):
        # sanity_checks_mod = flow.Child(SanityChecksModAction)
        shape_renamer = flow.Child(ShapeRenamer)

    # def get_child_relative_oid(self, relation):
    #     if relation is MayaModContext.submit:
    #         return self.submit_group.submit.oid()
    #     return super(MayaModContext, self).get_child_relative_oid(relation)


    def get_turn(self):
        return self.get_task().turns.get_mapped("intern")


class MayaModWork(MayaWork):
    _maya_context = flow.Child(MayaModContext)
    asset = flow.Parent(4).ui(hidden=True)

    def get_context_node(self):
        return self._maya_context

    def pre_build_work(self):
        # Add Mod output of asset that are in casting
        for item in self.asset.casting.mapped_items():
            # Skip if item is a variation, update_from_casting will handle it
            if item.is_variation():
                continue

            asset = item.casted.get()
            mod_output = asset.get_mod_output()
            if not mod_output:
                logging.getLogger("kabaret.smks_studio").debug(
                    "Asset '{}' has no mod output, skipping this asset".format(asset.name())
                )
                continue
            mod_output_input = self.get_task().inputs.add_input_from_product(mod_output, item.reference_id.get())
            mod_output_input.namespace.set(item.reference_id.get())

        super().pre_build_work()

    def make_parent_object_from_asset_input(self, ipt):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        asset = ipt.asset_from.get()
        group = ("modeling_compound_grp", asset.name())
        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        asset = ipt.product.get().get_asset()
        group = ("modeling_compound_grp", asset.name())
        return maya_utils.make_transforms("|".join(group))

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def mandatory_sets(self):
        """
        Return mandatory set name for Mod
        """
        return [self.asset.get_mod_output_set_name()]

    def optional_sets(self):
        """
        Return optional set name for Mod
        """
        return []  # self.asset.get_substance_output_set_name()

    def posing_sets(self):
        return [self.asset.get_posing_output_set_name()]


class ModTaskTracker(TaskTracker):
    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        mod = prod_tracker.modeling_task_name.get()

        return [mod]


class MayaModAlembicFacial(MayaAlembicBaked):
    TYPENAME = "ModFacialOutput"
    SET_SUFFIX = "_mod_facial_output"

    def get_objects_to_export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        bksn_set_name = self._asset.get_bksn_set_name()
        mod_output_set_name = self.get_export_set_name()
        objects = maya_utils.list_set_content(bksn_set_name) + \
            maya_utils.list_set_content(mod_output_set_name)
        return objects

    def get_export_set_name(self):
        return self.get_asset().get_mod_facial_output_set_name()



class ModTask(AssetDispatcherTask):
    TYPENAME = "Mod"
    TASK_SHORT_TYPE = "MOD"
    ICON = "mod"
    task_tracker = indexed_relation(flow.Child(ModTaskTracker), 1)
    inputs = copy_child(AssetDispatcherTask.inputs, ModInputs)

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            MayaGeoActor
        )
        from . import MayaGPUActor
        from . import MayaAnimActor
        from . import MayaLayoutActor
        return [
            MayaAnimActor, MayaGeoActor, MayaLayoutActor, MayaGPUActor
        ]

    def available_work_types(self):
        return [MayaModWork]

    def get_default_work_type(self, for_basename=''):
        return MayaModWork

    def available_product_types(self):
        return [MayaModAlembic,
                MayaModAlembicFacial,
                MayaSmoothedModFBX,
                MayaSubstanceFBX,
                MayaPosingOutputAlembic,
                MayaSceneDescription
                ]

    def get_default_product_type(self):
        return MayaModAlembic

    def on_validate(self, product):
        super(ModTask, self).on_validate(product)

        if isinstance(product, MayaWork) or isinstance(product, BlenderWork):
            self.ensure_product_from_work(product, MayaModAlembic, strict=True)
            self.ensure_product_from_work(product, MayaSmoothedModFBX, strict=True)
            self.ensure_product_from_work(product, MayaPosingOutputAlembic, strict=True)
            self.ensure_product_from_work(product, MayaSceneDescription, strict=True)
