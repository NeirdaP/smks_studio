# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.project.asset.turn.turn import CreateTurnAction
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import (
    AddToPosingOutputAction, AddToAdditionalOutputAction,
    RemoveFromPosingOutputAction, RemoveFromAdditionalOutput,
    AddToBakeOutputAction, RemoveFromBakeOutputAction,
    AddToGPUControllerOutputAction, RemoveFromGPUControllerOutputAction,
    MayaWorkContext, ShapeRenamer, SanityChecksAction,
    CreateTexturePreviewAction
)


class ImportFacial(SmksAction):
    _scene = flow.Parent(2)

    def run(self, button):
        import logging
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.asset.facial import MayaFacialWork
        from smks_studio.flow.burrow.project.asset.facial import FacialTask
        facial = self._scene.asset.get_task_of_type(FacialTask, create = False)
        if not facial:
            logging.getLogger('kabaret.smks_studio.maya').error("Facial Task not initialised")
            return

        facial_work = facial.get_work_of_type(MayaFacialWork, create = False)
        if not facial_work:
            logging.getLogger('kabaret.smks_studio.maya').error("Facial Work not initialised")
            return

        filepath = facial_work.get_direct_read_path()
        if not cmds.namespace(exists = ":" + os.path.splitext(os.path.basename(filepath))[0].replace(".", "_")):
            utils.add_reference(facial_work.get_direct_read_path(), 'facial')



class MayaRigContext(MayaWorkContext):

    with flow.group("Inputs"):
        import_facial = flow.Child(ImportFacial)

    with flow.group("Output"):
        add_to_bake_output = flow.Child(AddToBakeOutputAction)
        remove_from_bake_output = flow.Child(RemoveFromBakeOutputAction)

    with flow.group("GPU Output"):
        add_to_gpu_controllers = flow.Child(AddToGPUControllerOutputAction)
        remove_from_gpu_controllers = flow.Child(RemoveFromGPUControllerOutputAction)

    with flow.group("Shading Output"):
        add_to_posing_output = flow.Child(AddToPosingOutputAction)
        remove_from_posing_output = flow.Child(RemoveFromPosingOutputAction)
        add_to_additional_output = flow.Child(AddToAdditionalOutputAction)
        remove_from_additional_output = flow.Child(RemoveFromAdditionalOutput)

    with flow.group("Turn"):
        create_turn = flow.Child(CreateTurnAction)

    with flow.group("Tools"):
        # sanity_checks_rig = flow.Child(SanityChecksRigAction)
        create_texture_previews = flow.Child(CreateTexturePreviewAction)
        shape_renamer = flow.Child(ShapeRenamer)


class MayaRigWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)
    _maya_context = flow.Child(MayaRigContext)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    @classmethod
    def get_main_output_set_name_from_asset(cls, asset_name):
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        return MayaAlembicBaked.SET_NAME

    def get_additional_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
        return MayaAdditionalOutputAlembic.SET_NAME

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.burrow.project.asset.mod import ModTask, MayaModAlembic
        mod_task = self.asset.get_task_of_type(ModTask, create=True)
        mod_product = mod_task.outputs.get_product_of_type(MayaModAlembic, create=True, strict=True)

        product = self.get_task().inputs.add_input_from_product(mod_product)
        product.namespace.set(mod_product.TYPENAME)
        self.get_task().inputs.update_from_casting()

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic

        super(MayaRigWork, self).post_configure_scene(worker, is_update)

        meshes = generate_alembic.list_all_msh()
        bake_output_set_name = maya_utils.find_backward_compatible_set(self.asset.get_bake_output_set_name())
        maya_utils.add_objects_to_set(meshes, bake_output_set_name,
                                      worker.message)

    def make_parent_object_from_actor_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = ipt.asset.get()
        group = ("rig_root_grp", "rig_compound_grp", asset.name())

        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        group = ("rig_root_grp", "msh_grp")
        return maya_utils.make_transforms("|".join(group))

    def mandatory_sets(self):
        """
        Return mandatory set name for Rig
        """
        return [self.asset.get_bake_output_set_name()]

    def optional_sets(self):
        """
        Return optional set name for Rig
        """
        return [self.asset.get_posing_output_set_name(), self.asset.get_additional_output_set_name()]

    def root_group(self):
        return "rig_root_grp"

    def posing_sets(self):
        return [self.asset.get_posing_output_set_name()]

    def get_gpu_controller_set(self):
        return self.asset.get_gpu_controller_set_name()

