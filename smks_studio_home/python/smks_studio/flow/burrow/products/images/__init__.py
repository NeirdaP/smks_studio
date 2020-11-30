# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import threading
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct


class GenerateMultiResolutions(SmksAction):
    _product = flow.Parent()

    OK = "Generate"
    DEFAULT_MESSAGE = "Generate low and middle resolutions from high ?"

    def get_buttons(self):
        path = self._product.folder.get_direct_read_path()
        if not os.path.isdir(os.path.join(path, self._product.HIGH_DIR)):
            self.message.set("Cannot find %s" % os.path.join(path, self._product.HIGH_DIR))
            return [self.CANCEL]
        return super(GenerateMultiResolutions, self).get_buttons()

    def run(self, button):
        import time
        if button is self.CANCEL:
            return
        self._product.generate_multi_resolutions(asynchrone=True)
        time.sleep(3)


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Textures'

    LOW_DIR = "lo"
    MIDDLE_DIR = "md"
    HIGH_DIR = "hi"

    update_action = flow.Child(flow.Action).ui(hidden=True)
    generate_multi_resolutions_action = flow.Child(GenerateMultiResolutions).ui(label="Generate Multi Resolutions...")
    files_list = flow.HashParam().ui(hidden=True)

    def get_direct_read_path(self, folder=HIGH_DIR):
        if not folder:
            return super(TexturesFolderProduct, self).get_direct_read_path()
        return os.path.join(super(TexturesFolderProduct, self).get_direct_read_path(), folder)

    def get_direct_write_path(self, folder=HIGH_DIR):
        if not folder:
            return self.file.get_direct_write_path()
        return os.path.join(self.file.get_direct_write_path(), folder)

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
        import time
        super(TexturesFolderProduct, self).on_validate(file)
        if os.path.isdir(os.path.join(self.folder.get_direct_read_path(), self.HIGH_DIR)):
            self.generate_multi_resolutions(asynchrone=True)
            time.sleep(4)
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

    def generate_multi_resolutions(self, asynchrone=False):
        if asynchrone:
            threading.Thread(target=self.generate_multi_resolutions, args=[]).start()
            return

        from smks_studio.utils.image import resize_images_from_folder
        src_path = self.folder.get_version_path("VALID")
        logger = logging.getLogger("kabaret.smks_studio.image")

        sources_path = os.path.join(src_path, self.HIGH_DIR)
        if not os.path.exists(sources_path):
            sources_path = src_path

        resize_images_from_folder(sources_path, os.path.join(src_path, self.MIDDLE_DIR),
                                  2048, lambda msg, progress: logger.info("%s\nprogress:%s" % (msg, progress * 50)))
        resize_images_from_folder(sources_path, os.path.join(src_path, self.LOW_DIR),
                                  512, lambda msg, progress: logger.info("%s\nprogress:%s" % (msg, 50+progress * 50)))
        logger.info("Multi resolution textures created\nprogress:100")
