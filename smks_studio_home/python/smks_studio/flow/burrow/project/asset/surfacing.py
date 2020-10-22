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


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Texturing'

    LOW_DIR = "lo"
    MIDDLE_DIR = "md"
    HIGH_DIR = "hi"

    update_action = copy_child(FolderProduct.update_action).ui(hidden=True)

    def add_texture(self, texture_basename, quality_dir=HIGH_DIR):
        originals_dir = os.path.join(self.file.path(), quality_dir)
        if not os.path.isdir(originals_dir):
            os.makedirs(originals_dir)

        texture_path = os.path.join(originals_dir, texture_basename)
        if not os.path.exists(texture_path):
            with open(texture_path, 'w'):
                pass
        return texture_path


class SurfacingTask(ProductTask):
    TYPE = 'Surfacing'

    _asset = flow.Parent(2)

    def get_default_product_type(self):
        return TexturesFolderProduct

    def get_default_product_name(self):
        return "TexturesMap"
