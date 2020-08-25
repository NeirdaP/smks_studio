from kabaret import flow

from smks_kabaret.utils import inherited

from smks_studio.flow.supa_nexus.dpa import product_task


class ProductTask(product_task.ProductTask):

    _parent = flow.Parent()

    @inherited
    def available_work_file_types(self):
        raise NotImplementedError("No method available_work_file_types found in parents")

    @inherited
    def available_users(self):
        raise NotImplementedError("No method available_users found in parents")
