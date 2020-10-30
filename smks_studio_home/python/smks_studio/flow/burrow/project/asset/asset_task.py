# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.task.product_task import ProductTask




class AssetProductTask(ProductTask):

    _asset = flow.Parent(2)

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(AssetProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._asset.name().title(), self.name().title())