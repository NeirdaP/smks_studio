# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.task.product_task import ProductTask


class ShotProductTask(ProductTask):

    _shot = flow.Parent(2)

    def __init__(self, parent, name):
        super(ShotProductTask, self).__init__(parent, name)
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)
        if not self.outputs.mapped_names():
            product_type = self.get_default_product_type()
            if product_type:
                self.outputs.add('', product_type)

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(ShotProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._shot.name().title(), self.name().title())
