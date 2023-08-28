from kabaret import flow
from smks_studio.flow.burrow.project.asset.asset_task import AssetProductTask
from smks_studio.flow.common.task.status import TaskTracker
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.work_files.houdini import HoudiniWork, HoudiniContext
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct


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


class GroomAssetTask(AssetProductTask):
    TYPENAME = 'Groom'
    TASK_SHORT_TYPE = "GRM"
    ICON = 'mustache'
    task_tracker = indexed_relation(flow.Child(GroomAssetTaskTracker), 1)

    def get_environment_namespace(self):
        return "Groom"

    def available_work_types(self):
        return [HoudiniGroomAssetWork]

    def get_default_work_type(self, for_basename=''):
        return HoudiniGroomAssetWork

    def available_product_types(self):
        return [HoudiniFxBlastProduct]

    def get_default_product_type(self):
        return None
