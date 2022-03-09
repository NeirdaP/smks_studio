# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.action.maya_client_actions import MayaContext

from smks_studio.flow.supa_nexus.dpa.file.input import VersionableInput
from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.maya import MayaBinaryScene

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.asset_description.maya import MayaAssetDescription
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked

from smks_studio.flow.burrow.work_files.maya import BuildMayaWorkJob

from .asset_task import AssetProductTask, AssetInputs
from ...products.maya.attributes_json import AttributesJsonProduct
from ...work_files.maya.setup import MayaSetupWork


class MayaModAlembic(MayaAlembicBaked):
    FAMILY = 'MeshExport'

    origin_export = flow.Param("Maya").ui(editable=False)
    scale_info = flow.Param(0.1).ui(editable=False)


class SetupProduct(MayaProduct):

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
                    cmds.error('"%s" is not a unique name, please use the "get homonyms" tool in the mod section '
                               'of the supa tools and fix all clashing names before validate' % child)

                if is_mesh:
                    obj_list.append(grp)
                else:
                    obj_list.extend(self._get_all_bksn_objects(grps=[child]))

        return obj_list


class ForSetupInput(VersionableInput):

    source = flow.Connection(Product)

    _maya_context = flow.Child(MayaContext)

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
            maya_utils.clean_transforms(maya_utils.ls("|*"))
            maya_utils.remove_transforms(maya_utils.ls("*"))
            maya_utils.clean_transforms(maya_utils.ls("*"))

            scale = 1
            if ext == ".abc":
                if source.export_origin.get() == "Blender" or source.export_origin.get() == "Houdini":
                    scale = 10*(1/source.scale_info.get())
                else:
                    scale = 1*(1/source.scale_info.get())
            elif ext == ".fbx":
                if source.export_origin.get() == "Blender" or source.export_origin.get() == "Houdini":
                    scale = 0.1*(1/source.scale_info.get())
                else:
                    scale = 1*(1/source.scale_info.get())
            maya_utils.set_transformations(maya_utils.ls("*"), translates=(0, 0, 0),
                                           rotates=(0, 0, 0),
                                           scales=(scale, scale, scale))
            maya_utils.clean_transforms(maya_utils.ls("*"))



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

        super(ForSetupInput, self).build(job, worker)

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


class TaskChoice(flow.values.ChoiceValue):

    _tasks = flow.Parent(4)
    _task = flow.Parent(3)
    _inputs = flow.Parent(2)

    def __init__(self, parent, name):
        super(TaskChoice, self).__init__(parent, name)
        self._tasks_dict = {}

    def choices(self):
        if not self._tasks_dict:
            self._compute_tasks()
        return self._tasks_dict.keys()

    def _compute_tasks(self):
        for task in self._tasks.mapped_items():
            self._tasks_dict[task.name()] = task
            if task.name() == "Lookdev":
                self.set_default_value(task.name())
        return self._tasks_dict

    def get_task(self):
        try:
            return self._tasks_dict[self.get()]
        except KeyError:
            return next(iter(self._tasks_dict.values()))


class AddForSetupInput(SmksAction):

    _inputs = flow.Parent()
    _tasks = flow.Parent(3)

    source_task = flow.Param('', TaskChoice)

    DEFAULT_MESSAGE = "Add ForSetup Input:"
    OK = "Add"

    def run(self, button):
        from ...products.cross_dcc.modelling import ModAlembic
        from ...products.blender.modelling import BlenderModellingFBX

        if button is self.CANCEL:
            return

        input = self._inputs.add("ForSetup", ForSetupInput)
        source_task = self.source_task.get_task()

        for product in source_task.products.mapped_items():
            if isinstance(product, (MayaModAlembic, ModAlembic, BlenderModellingFBX)):
                input.source.set(product)
        input.initialize(do_publish=True, do_validate=True)
        self._inputs.touch()


class SetupInputs(AssetInputs):
    add_for_setup_input = flow.Child(AddForSetupInput)


class SetupTask(AssetProductTask):
    USE_ASSET_CASTING = True
    TYPENAME = 'Setup'
    ICON = 'setup'

    inputs = copy_child(AssetProductTask.inputs, SetupInputs)

    def __init__(self, parent, name):
        super(SetupTask, self).__init__(parent, name)
        if len(self.outputs.mapped_names()) < 1:
            self.get_product_of_type(SetupProduct, create=True)

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            MayaGPUActor, MayaGeoActor,
            MayaLayoutActor, MayaAnimActor
        )
        return [
            MayaAnimActor, MayaGeoActor,
            MayaLayoutActor, MayaGPUActor
        ]

    def get_environment_namespace(self):
        return "Anim"

    def available_work_types(self):
        return [MayaSetupWork]

    def get_default_work_type(self, for_basename=''):
        return MayaSetupWork

    def available_product_types(self):
        return [SetupProduct, MayaModAlembic, AttributesJsonProduct, MayaAssetDescription]

    def get_default_product_type(self):
        return SetupProduct

    def on_validate(self, product):
        from .actors import ActorizationTask, MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor, MayaGPUActor

        super(SetupTask, self).on_validate(product)

        if isinstance(product, MayaSetupWork):
            asset_description = self.products.get_product_of_type(MayaAssetDescription, create=True)
            if not asset_description.main_source.get():
                asset_description.main_source.set(product)
                asset_description.generate(force=True, do_publish=True, do_validate=True)
            self.ensure_product_from_work(product, SetupProduct, wait_timeout=2)

            # Todo: Create Maya Mod Alembic if exists
            # Todo: Add main_source of the product when adding product to put it on main source
            # Todo: Add tool-tip to explain that if the main_source is validate it will init the file

        if isinstance(product, SetupProduct):
            actor_task = self._asset.get_task_of_type(ActorizationTask, create=True)
            actor_task.add_actors([MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor, MayaGPUActor])
        self.works.touch()


class MayaFacialWork(MayaSetupWork):
    FAMILY = 'Facial'
    pass


class FacialTask(AssetProductTask):
    USE_ASSET_CASTING = True
    TYPENAME = 'Facial'
    ICON = 'facial'

    @classmethod
    def enabled_casting_actor_types(cls):
        from .actors import (
            MayaGPUActor, MayaGeoActor, MayaLayoutActor, MayaAnimActor
        )
        return [
            MayaAnimActor, MayaGeoActor, MayaLayoutActor, MayaGPUActor
        ]

    def get_environment_namespace(self):
        return "Anim"

    def available_work_types(self):
        return [MayaFacialWork]

    def get_default_work_type(self, for_basename=''):
        return MayaFacialWork

    def available_product_types(self):
        return [SetupProduct]

    def get_default_product_type(self):
        return SetupProduct

    def on_validate(self, product):
        super(FacialTask, self).on_validate(product)

        if isinstance(product, MayaSetupWork):
            self.ensure_product_from_work(product, MayaProduct)
