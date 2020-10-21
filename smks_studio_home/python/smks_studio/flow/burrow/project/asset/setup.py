# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.product import Products, FolderProduct

from smks_studio.flow.common.task.tasks import Tasks, TasksGroupTask
from smks_studio.flow.common.task.product_task import ProductTask

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked


class SetupProduct(MayaProduct):
    pass


class SetupTask(ProductTask):
    _asset = flow.Parent()

    def available_product_types(self):
        return [SetupProduct, MayaAlembicBaked]

    def get_default_product_type(self):
        return SetupProduct
