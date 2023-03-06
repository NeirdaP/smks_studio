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
        mod_task = self.asset.get_task_of_type(ModTask, create=True)
        mod_product = mod_task.outputs.get_product_of_type(ModAlembic, create=True)

        product = self.get_task().inputs.add_input_from_product(mod_product)
        product.namespace.set(mod_product.TYPENAME)
        self.get_task().inputs.update_from_casting()

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        super(MayaRigWork, self).post_configure_scene(worker, is_update)

        meshes = generate_alembic.list_all_msh()
        maya_utils.add_objects_to_set(meshes, get_bksn_name(self._asset.name()),
                                      worker.message)

    def make_parent_object_from_asset(self, asset):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        if asset is self.asset:
            group = ("ALL", "GEO")
        else:
            group = ("ALL", "RIG", asset.name())

        return maya_utils.make_transforms("|".join(group))
