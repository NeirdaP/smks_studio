# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.products.houdini import HoudiniProduct
from smks_studio.flow.burrow.products.houdini.blast import HoudiniFxBlastProduct
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.asset import MayaLayoutActor, MayaAnimActor
from smks_studio.flow.burrow.project.asset.rig import MayaGPUCacheActor
from smks_studio.flow.burrow.project.shot.lighting import BlenderLightingTask
from smks_studio.flow.burrow.work_files.houdini import HoudiniFXWork
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.burrow.products.houdini.export import HoudiniAlembicExport, HoudiniUSDExport, HoudiniVDBExport, HoudiniVDBSequenceExport


class InitRenderAction(flow.Action):
    _product = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if not self._product.file.is_versioned():
            self._product.file.add_to_versioning()
            self._product.touch()


class FXRenderProduct(RenderProduct):
    init = flow.Child(InitRenderAction)

    @classmethod
    def type_name(cls):
        return "FX Render"


class FxTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        fx = prod_tracker.fx_task_name.get()

        return [fx]


class FXTask(BlenderLightingTask):
    TYPENAME = "FX"
    TASK_SHORT_TYPE = "FXS"
    ICON = "fxs"
    task_tracker = indexed_relation(flow.Child(FxTaskTracker), 1)

    @classmethod
    def departments(cls):
        from smks_kabaret.flow.user import UserDepartments
        return [UserDepartments.FX]

    def get_default_work_type(self):
        return HoudiniFXWork

    def available_work_types(self):
        return [HoudiniFXWork]

    def enabled_casting_actor_types(self):
        return [MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor]

    def available_product_types(self):
        return [HoudiniProduct, HoudiniFxBlastProduct, FXRenderProduct, HoudiniAlembicExport, HoudiniUSDExport, HoudiniVDBExport, HoudiniVDBSequenceExport]

    def get_default_product_type(self):
        return HoudiniProduct
