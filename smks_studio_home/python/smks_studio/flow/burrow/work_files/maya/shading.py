import os.path

from kabaret import flow

from smks_kabaret.flow import SmksRelative
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import (
    AddToRenderActorAction, RemoveFromRenderActorAction, AddToBifrostOutputAction,
    RemoveFromBifrostOutputAction, UpdateInputsAction, ShapeRenamer, ExportToPainterAction,
    AnimShaderMaker
)
from smks_studio.flow.common.dispatcher.submit.maya_submit import MayaRenderSubmitGroup
from .render import MayaRenderContext
from ...project.asset.turn.turn import CreateTurnAction


class MayaShadingContext(MayaRenderContext):
    with flow.group("Output"):
        add_to_render_actor = flow.Child(AddToRenderActorAction)
        remove_from_render_actor = flow.Child(RemoveFromRenderActorAction)
        add_to_bifrost_output = flow.Child(AddToBifrostOutputAction)
        remove_from_bifrost_output = flow.Child(RemoveFromBifrostOutputAction)

    with flow.group("Surfacing"):
        export_to_painter = flow.Child(ExportToPainterAction)

    with flow.group("Turn"):
        create_turn = flow.Child(CreateTurnAction)  # type: CreateTurnAction

    with flow.group("Inputs"):
        update_inputs = flow.Child(UpdateInputsAction)

    with flow.group("Tools"):
        shape_renamer = flow.Child(ShapeRenamer)
        anim_shader_maker = flow.Child(AnimShaderMaker)


class MayaShadingRenderSubmitGroup(MayaRenderSubmitGroup):
    _work = flow.Parent()

    def get_render_file_object(self):
        return self._work.file

    def get_task(self):
        return self._task

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self._task

    def get_dept(self):
        return "Shading"

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def get_job_prefix(self):
        return ""

    def get_job_path(self):
        shot = self.get_entity()
        path = []
        pack = shot.pack.get()
        if pack:
            path.append(pack)
        else:
            path.append(self.root().project().name())
        return path + [
            shot.name(),
            self.get_dept()
        ]


class MayaShadingWork(MayaWork):
    asset = flow.Parent(4)
    _maya_context = flow.Child(MayaShadingContext) # type: MayaShadingContext
    dispatcher = flow.Child(MayaShadingRenderSubmitGroup)
    submit = SmksRelative(default_type=flow.Action)

    def get_child_relative_oid(self, relation):
        """Used for SmksRelative to forward the submit action"""
        if relation is MayaShadingWork.submit:
            return self.dispatcher.submit.oid()
        return super().get_child_relative_oid(relation)

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    @classmethod
    def get_main_output_set_name_from_asset(cls, asset_name):
        from smks_studio.flow.burrow.project.asset.shading import MayaRenderActor
        return "{}{}".format(asset_name, MayaRenderActor.SET_NAME)

    def pre_build_work(self):
        self.add_inputs_from_asset(self._asset, self._asset.name())
        # Also add inputs from asset's kit
        for asset in self._asset.casting.mapped_items():
            casted = asset.casted.get()
            self.add_inputs_from_asset(asset=casted, namespace=asset.namespace.get())

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_engine = self.root().project().settings.rendering.maya_engine
        render_engine = maya_engine.get()
        if render_engine == maya_engine.RENDERMAN:
            from smks_studio.flow.common.dcc_scripts.maya import renderman
            maya_utils.cmds.loadPlugin("RenderMan_for_Maya")
            renderman.set_as_current_renderer()

        elif render_engine == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            maya_utils.cmds.loadPlugin("mtoa")
            arnold.set_as_current_renderer()

        project = self.root().project()  # type: BurrowProject
        aov_map = project.common_resources.aov_library
        render = project.common_resources.render_settings

        aov = aov_map.get_default()
        if aov:
            path = aov.get_direct_read_path()
            if os.path.isfile(path):
                maya_utils.import_aovs(aov.get_direct_read_path())
                maya_engine = self.root().project().settings.rendering.maya_engine
                if maya_engine.get() == maya_engine.ARNOLD:
                    from smks_studio.flow.common.dcc_scripts.maya import arnold
                    arnold.connect_cryptomattes()

        render_settings = render.get_default()
        if render_settings:
            path = render_settings.get_direct_read_path()
            if os.path.isfile(path):
                maya_utils.import_render_settings(path)

    def add_inputs_from_asset(self, asset, namespace=""):
        from smks_studio.flow.burrow.project.asset.mod import ModTask, MayaModAlembic
        from smks_studio.flow.burrow.project.asset.rig import RigTask, MayaAdditionalOutputAlembic
        from ...project.asset.shared import MayaPosingOutputAlembic
        from smks_studio.flow.burrow.project.asset.groom import GroomAssetTask, MayaGroomAssetWork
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
        mod_product = mod_task.outputs.get_product_of_type(MayaModAlembic, create=True, strict=True)
        mod_input = self.get_task().inputs.add_input_from_product(mod_product)
        mod_input.namespace.set(mod_product.TYPENAME)

        # Add pose output from Mod task if it exists (optional)
        mod_posing_output = mod_task.get_product_of_type(MayaPosingOutputAlembic)
        if mod_posing_output:
            mod_posing_input = self.get_task().inputs.add_input_from_product(mod_posing_output)
            mod_posing_input.namespace.set("{}_{}".format(mod_task.TASK_SHORT_TYPE, mod_posing_output.TYPENAME))

        # Add pose output and additional from Rig task if they exist (optional)
        rig_task = asset.get_task_of_type(RigTask, create=True)

        rig_posing_output = rig_task.outputs.get_product_of_type(MayaPosingOutputAlembic)
        if rig_posing_output:
            rig_posing_input = self.get_task().inputs.add_input_from_product(rig_posing_output)
            rig_posing_input.namespace.set("{}_{}".format(rig_task.TASK_SHORT_TYPE, rig_posing_output.TYPENAME))

        additional_output = rig_task.outputs.get_product_of_type(MayaAdditionalOutputAlembic)
        if additional_output:
            additional_input = self.get_task().inputs.add_input_from_product(additional_output)
            additional_input.namespace.set(additional_output.TYPENAME)

        # Add groom from this asset if it exists
        groom_task = asset.get_task_of_type(GroomAssetTask)
        if not groom_task:
            return
        groom_work = groom_task.get_default_work()
        if not groom_work or not isinstance(groom_work, MayaGroomAssetWork):
            return
        groom_input = self.get_task().inputs.add_input_from_work(groom_work)
        groom_input.namespace.set(groom_task.TASK_SHORT_TYPE)

    def make_parent_object_from_actor_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = ipt.asset_from.get()
        group = ["shad_root_grp", "shad_compound_grp", asset.name()]

        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
        from smks_studio.flow.burrow.project.asset.groom import MayaGroomAssetWork
        from ...project.asset.shared import MayaPosingOutputAlembic
        product = ipt.product.get()
        group = ["shad_root_grp"]

        if isinstance(product, (MayaModAlembic, MayaAdditionalOutputAlembic)):
            group.append("msh_grp")

        elif isinstance(product, MayaPosingOutputAlembic):
            group = ["posing_output"]

        elif isinstance(product, MayaGroomAssetWork):
            group = ["groom_output"]

        else:
            asset = product.get_asset()
            group.append("shad_compound_grp")
            group.append(asset.name())

        return maya_utils.make_transforms("|".join(group))

    def on_validate(self, file):
        super(MayaShadingWork, self).on_validate(file)
        try:
            import maya.cmds
        except ImportError:
            next_action = self.get_task().turns.get_default_turn().submit.oid()
        else:
            next_action = self._maya_context.create_turn.oid()
        return dict(next_action=next_action)

    def mandatory_sets(self):
        """
        Return mandatory set name for Shading
        """
        return [self.asset.get_render_actor_set_name()]

    def optional_sets(self):
        """
        Return optional set name for Shading
        """
        # return [self.asset.get_bifrost_actor_set_name(), self.asset.get_substance_output_set_name()]
        return ""

    def root_group(self):
        return "shad_root_grp"
