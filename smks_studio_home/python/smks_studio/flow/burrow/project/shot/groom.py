from kabaret import flow

from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.burrow.work_files.houdini import HoudiniWork
from smks_studio.flow.common.action.houdini_client_actions import HoudiniContext
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct


class HoudiniGroomShotWork(HoudiniWork):
    _shot = flow.Parent(4)
    _houdini_context = flow.Child(HoudiniContext)
    asset = flow.Parent(4).ui(hidden=True)

    def get_context_node(self):
        return self._houdini_context

    def get_montage(self):
        return self._shot.get_montage()


class GroomShotTaskTracker(TaskTracker):
    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        groom = prod_tracker.groom_shot_task_name.get()

        return [groom]


class GroomShotTask(ShotProductTask):
    TYPENAME = "Groom"
    TASK_SHORT_TYPE = "GRM"
    ICON = "mustache"
    AVAILABLE_PRODUCT_TYPES = {
        HoudiniFxBlastProduct
    }
    task_tracker = indexed_relation(flow.Child(GroomShotTaskTracker), 1)

    def get_default_work_type(self, for_basename=""):
        return HoudiniGroomShotWork

    def available_work_types(self):
        return [HoudiniGroomShotWork]

    def enabled_casting_actor_types(self):
        return []

    def available_product_types(self):
        return self.AVAILABLE_PRODUCT_TYPES

    def get_montage(self):
        return self.get_shot().get_montage()

    def get_default_product_type(self):
        return None
