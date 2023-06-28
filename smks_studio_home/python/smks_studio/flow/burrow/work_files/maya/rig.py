# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow
from smks_studio.flow.burrow.project.asset.turn.turn import CreateTurnAction
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import AddToPosingOutputAction, AddToAdditionalOutputAction, \
    RemoveFromPosingOutputAction, RemoveFromAdditionalOutput, AddToBakeOutputAction, RemoveFromBakeOutputAction, \
    MayaWorkContext, SanityChecksRigAction, ShapeRenamer


class MayaRigContext(MayaWorkContext):
    add_to_bake_output = flow.Child(AddToBakeOutputAction)
    remove_from_bake_output = flow.Child(RemoveFromBakeOutputAction)
    add_to_posing_output = flow.Child(AddToPosingOutputAction)
    remove_from_posing_output = flow.Child(RemoveFromPosingOutputAction)
    add_to_additional_output = flow.Child(AddToAdditionalOutputAction)
    remove_from_additional_output = flow.Child(RemoveFromAdditionalOutput)
    sanity_checks_rig = flow.Child(SanityChecksRigAction)
    create_turn = flow.Child(CreateTurnAction)
    shape_renamer = flow.Child(ShapeRenamer)


class MayaRigWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)
    _maya_context = flow.Child(MayaRigContext)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    @classmethod
    def get_main_output_set_name_from_asset(cls, asset_name):
        from smks_studio.flow.burrow.project.asset.rig import MayaPosingOutputAlembic
        return "{}{}".format(asset_name, MayaPosingOutputAlembic.SET_SUFFIX)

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

    def make_parent_object_from_actor_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = ipt.asset.get()
        group = ("rig_root_grp", "rig_compound_grp", asset.name())

        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        group = ("rig_root_grp", "msh_grp")
        return maya_utils.make_transforms("|".join(group))



