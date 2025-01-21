from kabaret import flow
from smks_kabaret.flow import SmksAction

from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext
from smks_studio.flow.burrow.work_files.maya.anim import ShowActorsManager
from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor


class AssetManagerAction(SmksAction):
    casting_parent = flow.Parent(6)
    task = flow.Parent(4)
    work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.burrow.work_files.maya.asset_manager import AssetManager
        from smks_studio.flow.common.dcc_scripts.maya import utils
        asset_manager = AssetManager(self.root().project(), self.casting_parent, self.task, self.work)
        utils.dock(asset_manager, title="Asset Manager", width=840, height=710)


class MayaSetDressContext(MayaWorkContext):
    actors_manager = flow.Child(ShowActorsManager)
    asset_manager = flow.Child(AssetManagerAction)

    def on_maya_save(self):
        super(MayaSetDressContext, self).on_maya_save()
        self.get_work().update_actors_types_from_scene()


class MayaSetDressWork(MayaWork):

    _maya_context = flow.Child(MayaSetDressContext).ui(hidden=True)

    def pre_build_work(self):
        self._task.inputs.update_from_casting()
        for i in self._task.inputs.mapped_items():

            if isinstance(i, AssetActorInput):
                i.actor.set_actor_type(MayaGPUActor)

    def get_prod_ready_versions(self):
        return self.file.get_prod_ready_versions()
