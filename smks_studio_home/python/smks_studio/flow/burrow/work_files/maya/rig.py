# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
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
    MayaWorkContext, SanityChecksRigAction, ShapeRenamer, SanityChecksAction
)


class CreateTexturePreviewAction(SmksAction):

    ICON = "image"

    def run(self, button):
        import sys
        from importlib import reload

        script_path = r"T:\TOOLZ\SCRIPT\Maya\MAYA_2022\create_textures_preview\script"
        sys.path.append(script_path)

        do_reload = "create_textures_preview_V02" in sys.modules

        import create_textures_preview_V02
        if do_reload:
            reload(create_textures_preview_V02)


class ImportFacial(SmksAction):
    ICON = "facial"

    _scene = flow.Parent(2)

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.asset import FacialTask
        from smks_studio.flow.burrow.project.asset.facial import MayaFacialWork

        facial = self._scene.asset.get_task_of_type(FacialTask, create=False)
        if not facial:
            logging.getLogger('kabaret.smks_studio.maya').error("Facial Task not initialised")
            return

        facial_work = facial.get_work_of_type(MayaFacialWork, create=False)
        if not facial_work:
            logging.getLogger('kabaret.smks_studio.maya').error("Facial Work not initialised")
            return

        if not cmds.namespace(exists=":facial"):
            utils.add_reference(facial_work.get_direct_read_path(), namespace='facial')


class MayaRigContext(MayaWorkContext):
    with flow.group("Inputs"):
        import_facial_output = flow.Child(ImportFacial)

    with flow.group("Outputs"):
        add_to_bake_output = flow.Child(AddToBakeOutputAction)
        remove_from_bake_output = flow.Child(RemoveFromBakeOutputAction)

    with flow.group("GPU Outputs"):
        add_to_gpu_controllers = flow.Child(AddToGPUControllerOutputAction)
        remove_from_gpu_controllers = flow.Child(RemoveFromGPUControllerOutputAction)

    with flow.group("Shading Outputs"):
        add_to_posing_output = flow.Child(AddToPosingOutputAction)
        remove_from_posing_output = flow.Child(RemoveFromPosingOutputAction)
        add_to_additional_output = flow.Child(AddToAdditionalOutputAction)
        remove_from_additional_output = flow.Child(RemoveFromAdditionalOutput)

    with flow.group("Turn"):
        create_turn = flow.Child(CreateTurnAction)

    with flow.group("Tools"):
        sanity_checks_rig = flow.Child(SanityChecksRigAction)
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
        return "{}{}".format(asset_name, MayaAlembicBaked.SET_SUFFIX)

    def get_additional_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
        return "{}{}".format(self._task.get_entity().name(), MayaAdditionalOutputAlembic.SET_SUFFIX)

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
        maya_utils.add_objects_to_set(meshes, self.asset.get_bake_output_set_name(),
                                      worker.message)

        # Actorize and add gpu set output for default gpu actor
        controllers, meshes = self.actorize_meshes(meshes, worker)
        maya_utils.cmds.sets([controllers[-1]], name=self.asset.get_gpu_controller_set_name())

    def make_parent_object_from_actor_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = ipt.asset.get()
        group = ("rig_root_grp", "rig_compound_grp", asset.name())

        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        group = ("rig_root_grp", "msh_grp")
        return maya_utils.make_transforms("|".join(group))

    def get_sanity_check(self):
        """
        List of all sanity check for Rig
        """
        return ["Sets Output",
                "Sets Output Content",
                "Bake Output Content",
                "Root Group",
                "Homonyms",
                # "Hierarchy",
                # "Controllers",
                "Rotate Order",
                "Reference Mod"]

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
            meshes_shapes = cmds.listRelatives(meshes, s=True, f=True)
            dimension = self.process_actor_dimension(meshes_shapes, worker)
            world_ctrl = actorize(
                meshes,
                size=max(dimension[0], dimension[2]),
                add_anim_grp=False,
                add_rig_root_grp=True,
                add_bake_output_set=False,
                add_fly=True
            )
            world_ctrl = [str(ctrl) for ctrl in world_ctrl]
            new_meshes = cmds.listRelatives(world_ctrl[-1], allDescendents=True, f=True)
        return world_ctrl, new_meshes

