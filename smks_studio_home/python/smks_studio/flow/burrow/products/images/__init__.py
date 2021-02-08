# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import threading
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset

from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct

SUPA_LOGO = r"L:\IMAGESBANK\_SUPA_LOGO\SUPAMONKS-LOGO_white-BGBlack.png"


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


class SendToProdTracker(SmksAction):

    _product = flow.Parent()
    _task = flow.Parent(3)
    _tasks = flow.Parent(4)

    conversion_preset = flow.Param("", ConversionPreset).watched()

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def send_to_prod_traker(self, source_path, project, prod_tracker_id, start, duration, preset=None):
        import glob
        import json
        import tempfile

        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()

        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        data = {}
        sounds = []

        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            sounds = data.get("sounds", [])
            if data.get("sound"):
                sounds.append(data.get("sound"))
            for i in range(len(sounds)):
                sounds[i]["path"] = os.path.join(directory, sounds[i]["filename"])
            fps = data.get("frame_rate", fps)

        if data:
            duration = data.get('frame_count')

        format = 'mp4'
        if preset:
            parameters = preset.get_parameters()
            if parameters.get('output_video_format'):
                format = parameters['output_video_format']
                del parameters['output_video_format']
        else:
            parameters = dict()

        preview = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
        ConvertVideo.convert_sequence(source_path, start, duration, fps, preview, format, sounds=sounds, **parameters)
        try:
            prod_tracker.add_preview(prod_tracker_id, preview)
        except:
            pass

    def get_product_images_info(self):
        """
        :return: tuple (sequence directory, start frame, duration)
        """
        import shutil
        from smks_studio.utils.file import get_sequence_pattern, get_sequence_glob_pattern, get_frame_id
        folder = self._product.folder

        product = folder.default_product(force_update=True)
        if not product:
            product = self._product.folder.products(True, True)
            if not product:
                raise RuntimeError("Cannot find images !")
            product = product[0]
        source_path = get_sequence_pattern(product[1])
        start = product[2]
        duration = product[3] - product[2] + 1
        current_frame = start
        directory = os.path.dirname(source_path)
        for file in sorted(os.listdir(directory)):
            try:
                frame = get_frame_id(file)
            except ValueError:
                pass
            else:
                while frame > current_frame + 1:
                    basename = file.split('.')[0]
                    shutil.copyfile(SUPA_LOGO,
                                    os.path.join(directory, "%s.%s.png" % (basename, current_frame+1)))
                    current_frame += 1
                current_frame = frame
        return source_path, start, duration

    def _process(self):
        id = self._task._prod_tracker_id.get()
        project = self.root().project()
        preset = self.conversion_preset.get_preset()
        prod_tracker = project.production_tracker_client()

        folder = self._product.folder
        source_path, start, duration = self.get_product_images_info()
        self.send_to_prod_traker(source_path, project, id, start, duration, preset)
        logging.getLogger("kabaret.smks_studio.maya").info("%s:%s has been sended to prod tracker !" %
                                                           (self._product.name(), folder.get_valid_versions()))

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()
