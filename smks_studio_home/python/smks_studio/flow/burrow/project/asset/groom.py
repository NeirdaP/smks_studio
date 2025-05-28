from kabaret import flow
from smks_studio.flow.burrow.project.asset.asset_task import AssetProductTask
from smks_studio.flow.common.task.status import TaskTracker
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.work_files.houdini import HoudiniWork, HoudiniContext
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext, AddToSelectionSetAction, RemoveFromSetAction


class GroomAssetTaskTracker(TaskTracker):
    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        groom = prod_tracker.groom_asset_task_name.get()

        return [groom]


class HoudiniGroomAssetWork(HoudiniWork):
    _houdini_context = flow.Child(HoudiniContext)
    asset = flow.Parent(4).ui(hidden=True)

    def get_context_node(self):
        return self._houdini_context

    def get_montage(self):
        return self._asset.get_montage()


class AddToGroomOutputAction(AddToSelectionSetAction):
    _context = flow.Parent()

    def get_selection_set_name(self):
        return self._context.get_task().get_asset().get_groom_output_set_name()


class RemoveFromOutputAction(RemoveFromSetAction):
    _context = flow.Parent()

    def get_selection_set_name(self):
        return self._context.get_task().get_asset().get_groom_output_set_name()


class MayaGroomAssetContext(MayaWorkContext):
    add_to_groom_output = flow.Child(AddToGroomOutputAction)
    remove_from_groom_output = flow.Child(RemoveFromOutputAction)


class MayaGroomAssetWork(MayaWork):
    _maya_context = flow.Child(MayaGroomAssetContext)

    def get_asset(self):
        return self.get_entity()


class GroomAssetTask(AssetProductTask):
    TYPENAME = 'Groom'
    TASK_SHORT_TYPE = "GRM"
    ICON = 'mustache'
    DEFAULT_ENV = "Groom"
    AVAILABLE_PRODUCT_TYPES = {
        HoudiniFxBlastProduct
    }
    task_tracker = indexed_relation(flow.Child(GroomAssetTaskTracker), 1)

    def available_work_types(self):
        return [HoudiniGroomAssetWork, MayaGroomAssetWork]

    def get_default_work_type(self, for_basename=''):
        return HoudiniGroomAssetWork

    def available_product_types(self):
        return self.AVAILABLE_PRODUCT_TYPES

    def get_default_product_type(self):
        return None

