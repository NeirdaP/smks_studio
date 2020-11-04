# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Textures'

    LOW_DIR = "lo"
    MIDDLE_DIR = "md"
    HIGH_DIR = "hi"

    update_action = copy_child(FolderProduct.update_action).ui(hidden=True)
    files_list = flow.HashParam().ui(hidden=True)

    def add_texture(self, texture_basename, quality_dir=HIGH_DIR):
        originals_dir = os.path.join(self.file.path(), quality_dir)
        if not os.path.isdir(originals_dir):
            os.makedirs(originals_dir)

        texture_path = os.path.join(originals_dir, texture_basename)
        if not os.path.exists(texture_path):
            with open(texture_path, 'w'):
                pass
        return texture_path

    def on_validate(self, file):
        super(TexturesFolderProduct, self).on_validate(file)
        self.files_list.set(dict())
        for root, folders, files in os.walk(self.path()):
            ok = True
            for part in root.split(os.path.sep):
                if part == 'VERSIONS' or part.startswith('.'):
                    ok = False
                    break
            if not ok:
                continue
            for file in files:
                if file.startswith('.'):
                    continue
                self.files_list.set_key(file, os.path.join(root, file))
