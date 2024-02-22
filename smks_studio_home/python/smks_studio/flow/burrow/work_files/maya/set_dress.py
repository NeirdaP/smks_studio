from kabaret import flow
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.project.asset.rig import MayaAnimActor
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext
from smks_studio.flow.burrow.work_files.maya.anim import ShowActorsManager, UpdateInputsAction


class MayaSetDressContext(MayaWorkContext):
    actors_manager = flow.Child(ShowActorsManager)

    def on_maya_save(self):
        super(MayaSetDressContext, self).on_maya_save()
        self.get_work().update_actors_types_from_scene()


class MayaSetDressWork(MayaWork):

    _maya_context = flow.Child(MayaSetDressContext).ui(hidden=True)

    def pre_build_work(self):
        self._task.inputs.update_from_casting()
        for i in self._task.inputs.mapped_items():
            if isinstance(i, AssetActorInput):
                i.actor.set_actor_type(MayaAnimActor)

    def get_valid_versions(self):
        return self.file.get_valid_versions()
