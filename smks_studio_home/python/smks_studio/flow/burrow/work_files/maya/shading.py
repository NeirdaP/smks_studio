import logging
from kabaret import flow
from smks_kabaret.flow import SmksAction

from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import AddToRenderActorAction, RemoveFromRenderActorAction, \
    SanityChecksShadingAction, AddToBifrostOutputAction, RemoveFromBifrostOutputAction
from .render import MayaRenderContext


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


class MayaShadingContext(MayaRenderContext):
    add_to_render_actor = flow.Child(AddToRenderActorAction)
    remove_from_render_actor = flow.Child(RemoveFromRenderActorAction)
    add_to_bifrost_output = flow.Child(AddToBifrostOutputAction)
    remove_from_bifrost_output = flow.Child(RemoveFromBifrostOutputAction)
    update_inputs = flow.Child(UpdateInputsAction)
    sanity_checks_shading = flow.Child(SanityChecksShadingAction)


class MayaShadingWork(MayaWork):
    asset = flow.Parent(4)
    _maya_context = flow.Child(MayaShadingContext).ui(hidden=True)

    def get_environment_namespace(self):
        return "Lighting"

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_configure_scene(self, job, worker):
        self.add_inputs_from_asset(self._asset, self._asset.name())
        # Also add inputs from asset's kit
        for asset in self._asset.casting.mapped_items():
            casted = asset.casted.get()
            self.add_inputs_from_asset(asset=casted, namespace=asset.namespace.get())

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        project = self.root().project()  # type: BurrowProject
        aov_map = project.common_resources.aov_library
        render = project.common_resources.render_settings

        aov = aov_map.get_default()
        if aov:
            maya_utils.import_aovs(aov.path())

        render_settings = render.get_default()
        if render_settings:
            maya_utils.import_render_settings(render_settings.get_direct_read_path())

    def add_inputs_from_asset(self, asset, namespace=""):
        from smks_studio.flow.burrow.project.asset.mod import ModTask, MayaModAlembic
        from smks_studio.flow.burrow.project.asset.rig import RigTask, MayaAdditionalOutputAlembic, \
            MayaPosingOutputAlembic
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask, MayaRenderActor
        if asset is not self.asset:
            # Add Render Actor of asset
            shading_task = asset.get_task_of_type(MayaShadingTask)
            if not shading_task:
                self.logger.warning("Render Actor does not exist for asset {}".format(asset.name()))
                return
            render_actor = shading_task.get_product_of_type(MayaRenderActor)
            if not render_actor:
                self.logger.warning("Render Actor does not exist for asset {}".format(asset.name()))
                return
            input_name = "{}_{}".format(namespace, MayaRenderActor.TYPENAME)
            render_actor_input = self.get_task().inputs.add_input_from_product(render_actor, input_name)
            render_actor_input.namespace.set(namespace)
            return

        # Add Mod Alembic from Mod Task (mandatory)
        mod_task = asset.get_task_of_type(ModTask, create=True)
        mod_product = mod_task.outputs.get_product_of_type(MayaModAlembic, create=True)
        mod_input = self.get_task().inputs.add_input_from_product(mod_product)
        mod_input.namespace.set(mod_product.TYPENAME)

        # Add pose output and additional from Rig Task if they exist (optional)
        rig_task = asset.get_task_of_type(RigTask, create=True)
        posing_output = rig_task.outputs.get_product_of_type(MayaPosingOutputAlembic)
        additional_output = rig_task.outputs.get_product_of_type(MayaAdditionalOutputAlembic)

        for product in (posing_output, additional_output):
            if not product:
                continue
            product_input = self.get_task().inputs.add_input_from_product(product)
            product_input.namespace.set(product.TYPENAME)

    def make_parent_object_from_actor_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = ipt.asset_from.get()
        group = ["shad_root_grp", "shad_compound_grp", asset.name()]

        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic, MayaPosingOutputAlembic
        product = ipt.product.get()
        group = ["shad_root_grp"]

        if isinstance(product, (MayaModAlembic, MayaAdditionalOutputAlembic)):
            group.append("msh_grp")

        elif isinstance(product, MayaPosingOutputAlembic):
            group = ["posing_output"]

        else:
            asset = product.get_asset()
            group.append("shad_compound_grp")
            group.append(asset.name())

        return maya_utils.make_transforms("|".join(group))

    def get_sanity_check(self):
        """
        List of all sanity check for Shadding
        """
        return ["Sets Output",
                "Homonyms",
                "Root Group"
                ]
