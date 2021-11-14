# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import threading
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.file.reviewable import ReviewableFolder

from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.prod_trackers import ProdTrackerAction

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


class TexturesFolder(ReviewableFolder):

    def create_new_version(self, version, also_validate, in_repo=False, inherit_previous_version=False, message=''):
        """
        Create new version and copy previous textures in the new version
        """
        from smks_studio.utils.file import copy_folder, REPLACE_IF_EXISTS

        vs_system = self.root().project().versioning_system()
        head_version = vs_system.get_head_version()
        current_version_path = ''

        if not inherit_previous_version:
            # inherit_previous_version already copy previous valid textures, skip copy if this parameters is set to True
            current_version_path = vs_system.get_path(self, version="WORK", in_repo=True)

        super(TexturesFolder, self).create_new_version(version, also_validate, in_repo, inherit_previous_version, message)

        vs_system.publish(self, message or "New Version", also_validate)

        if not inherit_previous_version:
            head_version_path = vs_system.get_path(self, version="WORK", in_repo=True)

            if os.path.isdir(current_version_path):
                # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
                copy_folder(current_version_path, head_version_path,
                            logger=logging.getLogger("kabaret.smks_studio.files").info,
                            if_exists_behavior=REPLACE_IF_EXISTS)
                logging.getLogger("kabaret.smks_studio.dev"). \
                    debug('Copied folder : {} to {}'.format(current_version_path, head_version_path))

    def do_publish(self, publish_message, also_validate=False):
        from smks_studio.utils.file import copy_folder, REPLACE_IF_EXISTS, UPDATE_IF_EXISTS

        vs_system = self.root().project().versioning_system()
        work_rev = vs_system.get_version_revision(self, "WORK")

        current_version_path = vs_system.get_revision_path(self, work_rev, in_repo=True)

        if not vs_system.is_versioned(self):
            vs_system.add_to_versioning(self)
        else:
            vs_system.publish(self, publish_message, also_validate)

        work_rev = vs_system.get_version_revision(self, "WORK")
        new_version_path = vs_system.get_revision_path(self, work_rev, in_repo=True)

        if os.path.isdir(current_version_path):
            # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
            copy_folder(current_version_path, new_version_path,
                        logger=logging.getLogger("kabaret.smks_studio.files").info,
                        if_exists_behavior=REPLACE_IF_EXISTS)
            logging.getLogger("kabaret.smks_studio.dev"). \
                debug('Copied folder : {} to {}'.format(current_version_path, new_version_path))

        if also_validate:
            return self.trigger_on_validate()
        return dict()


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Textures'

    LOW_DIR = "lo"
    MIDDLE_DIR = "md"
    HIGH_DIR = "hi"

    update_action = flow.Child(flow.Action).ui(hidden=True)
    generate_multi_resolutions_action = flow.Child(GenerateMultiResolutions).ui(label="Generate Multi Resolutions...")
    files_list = flow.HashParam().ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return TexturesFolder
        return super(FolderProduct, self)._injection_provider(slot_name, default_type)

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

    def update_from_source(self, source, wait_timeout=0):
        return

    def on_validate(self, file):
        import time
        super(TexturesFolderProduct, self).on_validate(file)
        if os.path.isdir(self.folder.get_direct_read_path()):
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
        import shutil
        from smks_studio.utils.file import is_image

        if asynchrone:
            threading.Thread(target=self.generate_multi_resolutions, args=[]).start()
            return

        from smks_studio.utils.image import reduce_images_from_folder
        src_path = self.folder.get_version_path("VALID")
        if not src_path or not os.path.isdir(src_path):
            return
        logger = logging.getLogger("kabaret.smks_studio.image")

        sources_path = os.path.join(src_path, self.HIGH_DIR)
        if not os.path.exists(sources_path):
            os.makedirs(sources_path)
            for image in os.listdir(src_path):
                if is_image(image):
                    shutil.move(os.path.join(src_path, image), os.path.join(sources_path, image))

        reduce_images_from_folder(sources_path, os.path.join(src_path, self.MIDDLE_DIR),
                                  2048, lambda msg, progress: logger.info("%s\nprogress:%s" % (msg, progress * 50)))
        reduce_images_from_folder(sources_path, os.path.join(src_path, self.LOW_DIR),
                                  512, lambda msg, progress: logger.info("%s\nprogress:%s" % (msg, 50+progress * 50)))
        logger.info("Multi resolution textures created\nprogress:100")


class SendToProdTracker(ProdTrackerAction):

    _product = flow.Parent()
    _task = flow.Parent(3)
    _tasks = flow.Parent(4)

    conversion_preset = flow.Param("", ConversionPreset).watched()
    force = flow.BoolParam()
    task_status = flow.SessionParam(None)

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def send_to_prod_tracker(self, project, prod_tracker_id, force=False, preset=None):
        import glob
        import json
        import shutil
        import tempfile

        from smks_studio.utils.file import file_modification_date

        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()
        source_path = self._product.get_direct_read_path()
        movie_path = ''

        if not force:
            try:
                movie = self._product.movie
            except AttributeError:
                pass
            else:
                movie_path = movie.get_direct_read_path()
                if os.path.isdir(source_path):
                    last_conversion = file_modification_date(movie_path)
                    files = os.listdir(source_path)
                    for file in files:
                        if file_modification_date(os.path.join(file)) + 50 > last_conversion:
                            movie_path = ''
                            break

        if not movie_path or not os.path.isfile(movie_path):

            source_path, start, duration = self.get_product_images_info()
            directory = os.path.dirname(source_path)
            meta_files = glob.glob1(directory, "*.meta")
            meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

            data = {}
            logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
            if os.path.exists(meta_file):
                with open(meta_file) as fp:
                    data = json.load(fp)
                fps = data.get("frame_rate", fps)

            if data:
                duration = min(data.get('frame_count'), duration)

            format = 'mp4'
            if preset:
                parameters = preset.get_parameters()
                if parameters.get('output_video_format'):
                    format = parameters['output_video_format']
                    del parameters['output_video_format']
                if parameters.get('frame_rate'):
                    del parameters['frame_rate']
            else:
                parameters = dict()
                if movie_path.endswith('.mov'):
                    parameters["output_video_format"] = "mov"
                    parameters["output_pixel_format"] = "yuv422p"
                    parameters["output_video_codec"] = "prores"
                    parameters["output_encode_mode"] = "veryslow"
                else:
                    parameters["output_pixel_format"] = "yuv420p"
                    parameters["output_video_codec"] = "libx264"

            ext = source_path.split(".")[-1]
            if ext == "exr":
                parameters["layer"] = self._product.get_main_exr_layer()
                parameters["gamma"] = 2.2

            movie_path = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            sounds = self.get_sounds()
            ConvertVideo.convert_sequence(source_path, start, duration, fps, movie_path, format,
                                          sounds=sounds, **parameters)
            try:
                shutil.copyfile(movie_path, self._product.movie.path())
            except AttributeError:
                pass
            else:
                self._product.movie.do_publish("Create Movie for sending to Kitsu", also_validate=True)
                movie_path = self._product.movie.path()

        if prod_tracker_id:
            prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=self.task_status.get())
        else:
            logging.getLogger("kabaret.smks_studio.images").warning("Cannot send to Prod Tracker: "
                                                                    "there is no corresponding task")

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
                ext = os.path.splitext(file)[-1]
                supa_logo = os.path.splitext(SUPA_LOGO)[0]+ext
                if supa_logo:
                    while frame > current_frame + 1:
                        basename = file.split('.')[0]
                        shutil.copyfile(supa_logo,
                                        os.path.join(directory, "%s.%s%s" % (basename, current_frame+1, ext)))
                        current_frame += 1
                current_frame = frame
        return source_path, start, duration

    def get_sounds(self):
        import glob
        import json

        sounds = []

        source_path, start, duration = self.get_product_images_info()
        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            sounds = data.get("sounds", [])
            if data.get("sound"):
                sounds.append(data.get("sound"))
            for i in range(len(sounds)):
                sounds[i]["path"] = os.path.join(directory, sounds[i]["filename"])
        return sounds

    def _get_prod_tracker_id(self):
        return self._task._prod_tracker_id.get()

    def _process(self):
        id = self._get_prod_tracker_id()
        project = self.root().project()
        preset = self.conversion_preset.get_preset()
        prod_tracker = project.production_tracker_client()

        try:
            self.send_to_prod_tracker(project, id, force=self.force.get(), preset=preset)
            logging.getLogger("kabaret.smks_studio.image").info("%s:%s has been sended to prod tracker !" %
                                                               (self._product.name(), self._product.get_valid_versions()))
        except Exception as e:
            logging.getLogger("kabaret.smks_studio.image").error(str(e))

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()
