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

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked

from smks_studio.flow.burrow.work_files.maya.setup import MayaSetupWork

from .asset_task import AssetProductTask


class MayaModAlembic(MayaAlembicBaked):
    FAMILY = 'MeshExport'


class SetupProduct(MayaProduct):
    pass


class SetupTask(AssetProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    _asset = flow.Parent()

    def available_work_types(self):
        return [MayaSetupWork]

    def get_default_work_type(self, for_basename=''):
        return MayaSetupWork

    def available_product_types(self):
        return [SetupProduct, MayaModAlembic]

    def get_default_product_type(self):
        return SetupProduct
