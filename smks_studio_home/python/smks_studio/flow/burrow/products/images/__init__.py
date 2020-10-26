# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from smks_kabaret.utils import copy_child
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct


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