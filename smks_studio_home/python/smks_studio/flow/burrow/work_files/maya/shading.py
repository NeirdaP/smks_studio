from kabaret import flow
from smks_studio.flow.burrow.work_files.shading import InitializeShadingAction
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import AddToRenderActorAction, RemoveFromRenderActorAction
from .lighting import MayaLightingContext


class InitializeMayaShadingAction(InitializeShadingAction):
    RENDER_SET_TYPE = "maya"


class MayaShadingContext(MayaLightingContext):
    add_to_render_actor = flow.Child(AddToRenderActorAction)
    remove_from_render_actor = flow.Child(RemoveFromRenderActorAction)


class MayaShadingWork(MayaWork):
    asset = flow.Parent(4)
    initialize_action = flow.Child(InitializeMayaShadingAction).ui(label="Initialize...")
    _maya_context = flow.Child(MayaShadingContext).ui(hidden=True)

    def get_environment_namespace(self):
        return "Lighting"

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_configure_scene(self, worker, is_update):
        self.add_inputs_from_asset(self._asset)
        # Also add inputs from asset's kit
        for asset in self._asset.casting.mapped_items():
            asset = asset.casted.get()
            self.add_inputs_from_asset(asset)

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        project = self.root().project()
        aov_map = project.common_resources.aov_library
        render = project.common_resources.render_settings

        aov_path = aov_map.get_default().path()
        render_settings_path = render.get_default().path()

        maya_utils.import_aovs(aov_path)
        maya_utils.import_render_settings(render_settings_path)

    def add_inputs_from_asset(self, asset):
        from smks_studio.flow.burrow.project.asset.mod import ModTask
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic
        from smks_studio.flow.burrow.project.asset.rig import RigTask, MayaAdditionalOutputAlembic, \
            MayaPoseOutputAlembic

        # Add Mod Alembic from Mod Task (mandatory)
        mod_task = asset.get_task_of_type(ModTask, create=True)
        mod_product = mod_task.outputs.get_product_of_type(ModAlembic, create=True)
        self.get_task().inputs.add_input_from_product(mod_product)

        # Add pose output and additional from Rig Task if they exist (optional)
        rig_task = asset.get_task_of_type(RigTask, create=True)
        pose_output = rig_task.outputs.get_product_of_type(MayaPoseOutputAlembic)
        additional_output = rig_task.outputs.get_product_of_type(MayaAdditionalOutputAlembic)

        for product in (pose_output, additional_output):
            if not product:
                continue
            self.get_task().inputs.add_input_from_product(product)