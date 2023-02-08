# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.asset.mod import MayaModContext
from smks_studio.flow.common.action.maya_client_actions import AddToPoseOutputAction, AddToAdditionalOutputAction, \
    RemoveFromPoseOutputAction, RemoveFromAdditionalOutput


class MayaRigContext(MayaModContext):
    add_to_pose_output = flow.Child(AddToPoseOutputAction)
    remove_from_pose_output = flow.Child(RemoveFromPoseOutputAction)
    add_to_additional_output = flow.Child(AddToAdditionalOutputAction)
    remove_from_additional_output = flow.Child(RemoveFromAdditionalOutput)


class MayaRigWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)
    _maya_context = flow.Child(MayaRigContext)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_configure_scene(self, worker, is_update):
        from smks_studio.flow.burrow.project.asset.mod import ModTask
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic
        from smks_studio.flow.burrow.project.asset.rig import RigTask
        from smks_studio.flow.burrow.project.asset.rig import MayaAnimActor
        mod_task = self.asset.get_task_of_type(ModTask, create=True)
        mod_product = mod_task.outputs.get_product_of_type(ModAlembic, create=True)

        self.get_task().inputs.add_input_from_product(mod_product)

        for asset in self.asset.casting.mapped_items():
            asset = asset.casted.get()
            rig_task = asset.get_task_of_type(RigTask, create=True)
            anim_actor = rig_task.outputs.get_product_of_type(MayaAnimActor, create=True)
            self.get_task().inputs.add_input_from_product(anim_actor)

    def post_configure_scene(self, worker, is_update):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.rig_add_fix import fix_rig_add

        super(MayaRigWork, self).post_configure_scene(worker, is_update)

        meshes = generate_alembic.list_all_msh()
        maya_utils.add_objects_to_set(meshes, get_bksn_name(self._asset.name()),
                                      worker.message)

        all = cmds.ls("|ALL")
        if not all:
            all = cmds.group(empty=True, n='ALL')
        else:
            all = all[0]

        geo = cmds.ls("|ALL|GEO")
        if not geo:
            geo = cmds.group(empty=True, n='GEO', parent=all)
        else:
            geo = geo[0]

        for mesh in meshes:
            if not cmds.objExists(mesh):
                continue
            if not cmds.listRelatives(mesh, p=True):
                cmds.parent(mesh, geo)

        fix_rig_add(worker.message)
