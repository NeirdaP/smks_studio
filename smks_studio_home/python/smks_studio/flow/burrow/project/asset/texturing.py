# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow

from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.products.images import TexturesFolderProduct
from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.burrow.work_files.substance import SubstanceWork
from smks_studio.flow.common.task.status import TaskTracker
from smks_studio.flow.supa_nexus.dpa.file.product import Products
from .asset_task import AssetProductTask


class TexturingProducts(Products):

    def columns(self):
        return ['Name', 'Type', 'Summary', 'Date', "Last Validate Version Optimized"]

    def _fill_row_cells(self, row, item):
        import datetime
        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = item.type_name()
        row['Summary'] = item.summary()
        date = item.file.last_modification.get()
        if date:
            row['Date'] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row['Date'] = "?"
        try:
            row["Last Validate Version Optimized"] = item.file.is_validated_images_optimized.get()
        except AttributeError:
            row["Last Validate Version Optimized"] = ""


class TexturingTaskTracker(TaskTracker):
    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        texturing = prod_tracker.texturing_task_name.get()

        return [texturing]


class TexturingTask(AssetProductTask):
    HELP_LINK = "https://supadocs.supamonks.com/books/burrow/page/task-texturing"
    TYPENAME = 'Texturing'
    TASK_SHORT_TYPE = 'TEX'
    ICON = 'shad'
    outputs = flow.Child(TexturingProducts)
    task_tracker = indexed_relation(flow.Child(TexturingTaskTracker), 1)

    _asset = flow.Parent(2)

    def available_product_types(self):
        return [TexturesFolderProduct]

    def get_default_product_type(self):
        return TexturesFolderProduct

    def available_work_types(self):
        return [SubstanceWork, BlenderWork]

    def get_default_work_type(self, for_basename=''):
        return SubstanceWork

    def get_default_product_name(self):
        return self._group.name()
