# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import shutil
import threading
import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.versioning import Versionable, PublishWorkAction, ValidateLastVersionAction
from smks_studio.flow.common.file.reviewable import ReviewableFolder

from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
from smks_studio.flow.common.prod_trackers import InvalidIDError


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
        self._product.generate_multi_resolutions(asynchronous=True)
        time.sleep(3)


class PublishTextureWorkAction(PublishWorkAction):

    versionable_texture = flow.Parent()  # type: TexturesFolder

    optimize_validate_images = flow.BoolParam(False).ui(tooltip="This option will optimize images during the "
                                                                "validation\n"
                                                                "of the folder. It will replace solid color image "
                                                                "by an\n image with 1 pixels of the color and remove "
                                                                "useless \n channels for grayscaled images.")


class ValidateTextureLastVersionAction(ValidateLastVersionAction):

    _versionable_texture = flow.Parent()  # type: TexturesFolder
    optimize_validate_images = SmksRelative()

    def get_child_relative_oid(self, relation):
        if relation is ValidateTextureLastVersionAction.optimize_validate_images:
            return self._versionable_texture.publish.optimize_validate_images.oid()


class TexturesFolder(ReviewableFolder):
    """
    This ReviewableFolder duplicates textures when publishing to get a Work version which keeps
    current textures
    """

    LOW_DIR = "512"
    MIDDLE_LOW_DIR = "1024"
    MIDDLE_DIR = "2048"
    MIDDLE_HIGH_DIR = "3072"
    HIGH_DIR = "4096"

    is_validated_images_optimized = flow.BoolParam(False).ui(editable=False)
    optimize_validate_images = SmksRelative().ui(hidden=True)
    publish = flow.Child(PublishTextureWorkAction).ui(hidden=True)  # type: PublishTextureWorkAction
    validate_last_version = flow.Child(ValidateTextureLastVersionAction)

    def get_child_relative_oid(self, relation):
        if relation is TexturesFolder.optimize_validate_images:
            return self.publish.optimize_validate_images.oid()

    def create_new_version(self, version, also_validate, in_repo=False, inherit_previous_version=False, message=''):
        """
        Create new version and copy previous textures in the new version
        """
        from smks_studio.utils.file import copy_folder, REPLACE_IF_EXISTS

        vs_system = self.root().project().versioning_system()
        logger = logging.getLogger("kabaret.smks_studio.dev")
        old_work_version = ''

        # if inherit_previous_version is True, super().create_new_version will already copy previous valid textures,
        # skip copy if this parameters is set to True
        if not inherit_previous_version:
            old_work_version = vs_system.get_path(self, version="WORK", in_repo=True)
            old_work_version = old_work_version if os.path.isdir(old_work_version) else ""

        # make a new work
        super(TexturesFolder, self).create_new_version(version, also_validate,
                                                       in_repo, inherit_previous_version, message)
        # publish it, is it necessary ?
        vs_system.publish(self, message or "New Version", also_validate)

        # otherwise force copy to keep textures
        if old_work_version:
            new_work_path = vs_system.get_path(self, version="WORK", in_repo=True)

            # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
            copy_folder(old_work_version, new_work_path,
                        logger=logging.getLogger("kabaret.smks_studio.files").info,
                        if_exists_behavior=REPLACE_IF_EXISTS)
            logger.debug('Copied folder : {} to {}'.format(old_work_version, new_work_path))

    def do_publish(self, publish_message, also_validate=False):
        """
        Publish and get the current textures into the new work folder
        :return: an action result which define what to do after publishing
        :rtype: dict
        """
        from smks_studio.utils.file import copy_folder, REPLACE_IF_EXISTS
        vs_system = self.root().project().versioning_system()
        work_rev = vs_system.get_version_revision(self, "WORK")
        logger = logging.getLogger("kabaret.smks_studio.files")

        old_work_path = vs_system.get_revision_path(self, work_rev, in_repo=True)

        if not vs_system.is_versioned(self):
            vs_system.add_to_versioning(self)
        else:
            vs_system.publish(self, publish_message, also_validate)

        if os.path.isdir(old_work_path):
            work_rev = vs_system.get_version_revision(self, "WORK")
            new_work_path = vs_system.get_revision_path(self, work_rev, in_repo=True)

            # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
            copy_folder(old_work_path, new_work_path, logger=logger.info, if_exists_behavior=REPLACE_IF_EXISTS,
                        skip_pattern='.*')
            logger.debug('Copied folder : {} to {}'.format(old_work_path, new_work_path))

        if also_validate:
            return self.trigger_on_validate()
        return dict()

    def generate_multi_resolutions(self, asynchronous=False, optimize_images=False):
        """
        Generates multi resolutions by using all TextureFolders resolution.
        :param asynchronous: If True then runs the function as a thread
        """
        from smks_studio.utils.image import resize_images_from_folder

        if asynchronous:
            threading.Thread(target=self.generate_multi_resolutions, args=[False, optimize_images]).start()
            return

        if optimize_images:
            self.optimize_images()

        logger = logging.getLogger("kabaret.smks_studio.image")
        src_path = self.get_version_path("VALID")
        if not src_path or not os.path.isdir(src_path):
            logger.warning("There are no source path for generate resolutions")
            return

        sources_path = os.path.join(self.get_version_path("WORK"), self.HIGH_DIR)  # Todo: Change it later

        resize_images_from_folder(sources_path,
                                  destination_folder_path=os.path.join(src_path, self.MIDDLE_LOW_DIR),
                                  new_resolution=int(self.MIDDLE_LOW_DIR),
                                  progress_vistor=lambda msg, progress: logger.info("{}\nprogress:{}".
                                                                                    format(msg, progress * 25)))
        resize_images_from_folder(sources_path,
                                  destination_folder_path=os.path.join(src_path, self.MIDDLE_HIGH_DIR),
                                  new_resolution=int(self.MIDDLE_HIGH_DIR),
                                  progress_vistor=lambda msg, progress: logger.info("{}\nprogress:{}".
                                                                                    format(msg, progress * 25)))
        resize_images_from_folder(sources_path,
                                  destination_folder_path=os.path.join(src_path, self.MIDDLE_DIR),
                                  new_resolution=int(self.MIDDLE_DIR),
                                  progress_vistor=lambda msg, progress: logger.info("{}\nprogress:{}".
                                                                                    format(msg, progress * 25)))
        resize_images_from_folder(sources_path,
                                  destination_folder_path=os.path.join(src_path, self.LOW_DIR),
                                  new_resolution=int(self.LOW_DIR),
                                  progress_vistor=lambda msg, progress: logger.info("{}\nprogress:{}".
                                                                                    format(msg, progress * 25)))
        logger.info("Multi resolution textures created\nprogress:100")

    def ensure_hi_resolution_folder(self):
        """
        Ensure the folder HIGH DIR (the original one) have all the image, if not, it will move
        all images of the source root into it
        """
        import shutil
        from smks_studio.utils.file import is_image

        src_path = self.get_version_path("VALID")
        sources_path = os.path.join(src_path, TexturesFolder.HIGH_DIR)
        if not os.path.exists(sources_path):
            os.makedirs(sources_path)
            for image in os.listdir(src_path):
                if is_image(image):
                    shutil.move(os.path.join(src_path, image), os.path.join(sources_path, image))

    @staticmethod
    def is_image_solid_color(image_path):
        """
        Check all pixels of an image by using OpenImageIO and
        check if they all have the same info .
        :param image_path: Path of the image
        :return: True if the image is a solid color
        """
        import OpenImageIO as oiio
        img = oiio.ImageBuf(image_path)

        reference_pixel = img.getpixel(0, 0)
        pixels = img.get_pixels()
        is_solid_color = True
        for pixel_line in pixels:
            for pixel in pixel_line:
                if not (pixel == reference_pixel).all():
                    is_solid_color = False
                if not is_solid_color:
                    break
            if not is_solid_color:
                break
        return is_solid_color

    @staticmethod
    def is_image_grayscaled(image_path):
        """
        Check all pixels of an image by using OpenImageIO and
        check if the first 3 channels have the same value.
        :param image_path: Path of the image
        :return: True if the image is gray
        """
        import OpenImageIO as oiio
        img = oiio.ImageBuf(image_path)

        if img.spec().nchannels < 3:
            return True

        pixels = img.get_pixels()
        is_gray = True
        for pixel_line in pixels:
            for pixel in pixel_line:
                if not (pixel[0] == pixel[1] == pixel[2]):
                    is_gray = False
                if not is_gray:
                    break
            if not is_gray:
                break
        return is_gray


    @staticmethod
    def keep_only_first_channel(image_path, channel_name='Gray'):
        """
        Modify the image by removing all channels and keep only the first channel by using OpenImageIO.
        The function take all info of the original ImageInput, and copy it into an ImageBuf that
        have only 1 channel.
        :param image_path: Path of the image
        :param channel_name: Optional param to set a new name for the first channel
        :return: True if the image as been write correctly
        """
        import OpenImageIO as oiio

        image_input = oiio.ImageInput.open(image_path)  # Needed to get channels infos
        image_buf = oiio.ImageBuf(image_path)  # Needed to use ImageBufAlgo function

        original_spec = image_input.spec()
        mono_channel_spec = oiio.ImageSpec(original_spec.width,
                                           original_spec.height,
                                           1,
                                           oiio.UNKNOWN)
        mono_channel_spec.channelformats = original_spec.channelformats
        mono_channel_spec.format = original_spec.format
        mono_channel_spec.channelnames = [channel_name]
        mono_channel_img = oiio.ImageBuf(mono_channel_spec)
        oiio.ImageBufAlgo.copy(mono_channel_img, image_buf)
        oiio.ImageInput.close(image_input)
        return mono_channel_img.write(image_path)

    @staticmethod
    def transform_image_into_one_pixel(image_path):
        """
        Transform the image into a resolution of 1 by 1 using OpenImageIO.
        It will erase the original image for the pixel image.
        :param image_path: Path of the image
        :return: True if the image as been write correctly
        """
        import OpenImageIO as oiio

        image_input = oiio.ImageInput.open(image_path)  # Needed to get channels infos
        image_buf = oiio.ImageBuf(image_path)  # Needed to use ImageBufAlgo function

        original_spec = image_input.spec()
        mono_channel_spec = oiio.ImageSpec(1, 1, original_spec.nchannels, oiio.UNKNOWN)
        mono_channel_spec.channelformats = original_spec.channelformats
        mono_channel_spec.format = original_spec.format
        mono_channel_spec.channelnames = original_spec.channelnames
        mono_channel_img = oiio.ImageBuf(mono_channel_spec)
        oiio.ImageBufAlgo.resize(mono_channel_img, image_buf)
        oiio.ImageInput.close(image_input)
        return mono_channel_img.write(image_path)

    def optimize_images(self):
        """
        Remove useless channel for grayscale images
        And resize image to 1 pixel if images are solid color
        """
        logger = logging.getLogger("kabaret.smks_studio.image")

        src_path = self.get_version_path("VALID")
        if not src_path or not os.path.isdir(src_path):
            logger.warning("There are no source path for generate resolutions")
            return
        from smks_studio.utils.file import is_image
        logger = logging.getLogger("kabaret.smks_studio.image")
        source_path = os.path.join(src_path, self.HIGH_DIR)
        images = os.listdir(source_path)
        file_number = len(images)
        for i, src_file in enumerate(images):
            image_path = os.path.join(source_path, src_file)
            if os.path.isfile(image_path) and is_image(image_path):
                logger.info("Analysing {} for optimization"
                            " \nprogress:{}".format(image_path, 100*(float(i)/file_number)))
                if self.is_image_solid_color(image_path):
                    self.transform_image_into_one_pixel(image_path)
                elif self.is_image_grayscaled(image_path):
                    self.keep_only_first_channel(image_path)


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Textures'

    update_action = flow.Child(flow.Action).ui(hidden=True)
    generate_multi_resolutions_action = flow.Child(GenerateMultiResolutions).ui(label="Generate Multi Resolutions...")
    files_list = flow.HashParam().ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):
        """
        Method used by kabaret to override a child type
        """
        if default_type == Versionable:
            return TexturesFolder
        return super(FolderProduct, self)._injection_provider(slot_name, default_type)

    def get_direct_read_path(self, folder=TexturesFolder.HIGH_DIR):
        if not folder:
            return super(TexturesFolderProduct, self).get_direct_read_path()
        return os.path.join(super(TexturesFolderProduct, self).get_direct_read_path(), folder)

    def get_direct_write_path(self, folder=TexturesFolder.HIGH_DIR):
        if not folder:
            return self.file.get_direct_write_path()
        return os.path.join(self.file.get_direct_write_path(), folder)

    def add_texture(self, texture_basename, quality_dir=TexturesFolder.HIGH_DIR):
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
        super(TexturesFolderProduct, self).on_validate(file)

        # Fix old texture folder name "hi" Todo: Remove this temporary stuff
        if "hi" in os.listdir(file.working_path()):
            old_folder_name = os.path.join(file.working_path(), "hi")
            new_folder_name = os.path.join(file.working_path(), "4096")
            os.rename(old_folder_name, new_folder_name)
        if "hi" in os.listdir(file.get_direct_read_path()):
            old_folder_name = os.path.join(file.get_direct_read_path(), "hi")
            new_folder_name = os.path.join(file.get_direct_read_path(), "4096")
            if os.path.exists(new_folder_name):
                os.rmdir(new_folder_name)
            os.rename(old_folder_name, new_folder_name)


        if os.path.isdir(self.folder.get_direct_read_path()):
            file.ensure_hi_resolution_folder()
            file.generate_multi_resolutions(asynchronous=True, optimize_images=file.optimize_validate_images.get())
            file.is_validated_images_optimized.set(file.optimize_validate_images.get())


class AnimChoiceOption(flow.values.ChoiceValue):
    """
    Anim option for sending blast or files to prod tracker
    """
    BLOCKING, SPLINE, POLISH, NORMAL_ANIM = 'Blocking', 'Spline', 'Polish anim', 'Animation'
    CHOICES = [NORMAL_ANIM, BLOCKING, SPLINE, POLISH]
    DEFAULT = BLOCKING

    _task = flow.Parent(4)

    def _fill_ui(self, ui):
        # Display the context only if it is a anim
        from smks_studio.flow.burrow.project.shot import AnimTask

        if isinstance(self._task, AnimTask):
            ui["hidden"] = False
        else:
            ui["hidden"] = True


class LayoutChoiceOption(flow.values.ChoiceValue):
    """
    Layout option for sending blast or files to prod tracker
    """
    SPLITTED_SHOT, NORMAL_LAYOUT = 'Divide and send to shots task', 'Send to sequence'
    CHOICES = [NORMAL_LAYOUT, SPLITTED_SHOT]
    DEFAULT = NORMAL_LAYOUT

    _task = flow.Parent(4)

    def _fill_ui(self, ui):
        from smks_studio.flow.burrow.project.shot import LayoutTask
        from smks_studio.flow.burrow.project.shot.sequence import Sequence

        if isinstance(self._task, LayoutTask) and isinstance(self._task._mng.parent._mng.parent, Sequence):
            ui["hidden"] = False
        else:
            ui["hidden"] = True


class SendToProdTracker(ProdTrackerAction):

    SPLITTED_SHOT, NORMAL_LAYOUT = LayoutChoiceOption.SPLITTED_SHOT, \
                                   LayoutChoiceOption.NORMAL_LAYOUT
    BLOCKING, SPLINE, POLISH, NORMAL_ANIM = AnimChoiceOption.BLOCKING, \
                                            AnimChoiceOption.SPLINE, \
                                            AnimChoiceOption.POLISH, \
                                            AnimChoiceOption.NORMAL_ANIM

    _product = flow.Parent()
    _task = flow.Parent(3)
    _tasks = flow.Parent(4)

    _shot = flow.Parent(5)
    _sequence = flow.Parent(7)
    _film = flow.Parent(9)
    publish_message = SmksRelative().ui(icon="message")
    conversion_preset = flow.Param(ConversionPreset.DEFAULT, ConversionPreset)

    force_conversion = flow.BoolParam(False).ui(tooltip="Param useful if the movie has been already made but "
                                                        "comport some bug in the conversion process")
    task_status = SmksRelative()

    # Hidden by default
    anim_type = SmksRelative()
    layout_option = flow.Param(LayoutChoiceOption.DEFAULT, LayoutChoiceOption)

    DEFAULT_MESSAGE = "Do you want to send a preview to the production tracker ?"

    def get_child_relative_oid(self, relation):
        if relation is SendToProdTracker.task_status:
            return self._task.get_default_work().publish.status.oid()
        if relation is SendToProdTracker.anim_type:
            return self._task.get_default_work().publish.task.oid()
        if relation is SendToProdTracker.publish_message:
            return self._task.get_default_work().publish.publish_message.oid()

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def send_sequence_to_split_to_prod_tracker(self, task_name, film_name, sequence_name, preset=None):

        from smks_studio.utils.file import file_modification_date

        import glob
        import json
        import shutil
        import tempfile
        import os
        import logging
        # Get all relative shots name and start/end frame and loop over it

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        preset = self.conversion_preset.get_preset()
        fps = project.get_settings().image.frame_rate.get()
        source_path = self.get_product_images_info()[0]
        start_sequence = self.get_product_images_info()[1]  # Or get it from shots_start_frame from film settings

        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        for shot in self._shot.shots.mapped_items():

            shot_name = shot.name()
            start = shot.montage.first.get() + start_sequence - 1  # Ex: 1 + 1001 - 1 = 1001
            last = shot.montage.last.get() + start_sequence - 1
            duration = (last - start) + 1  # Take in count the first frame

            prod_tracker_id = self._get_prod_tracker_shot_task_id_by_name(task_name, film_name, sequence_name, shot_name)
            if not prod_tracker_id:
                logging.getLogger('kabaret.smks_studio.settings').warning(
                    "Any {} has been found for {}_{}_{}".format(task_name, film_name, sequence_name, shot_name))

            movie_path = ''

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
                parameters["layer"] = ""
                parameters["gamma"] = 2.2

            movie_path = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            sounds = self.get_sounds()
            ConvertVideo.convert_sequence(source_path, start, duration, fps, movie_path, format,
                                          sounds=sounds, **parameters)

            status_name = self.task_status.get()

            prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=status_name)

    def send_to_prod_tracker(self, project,
                             prod_tracker_id,
                             force_conversion=False,
                             preset=None,
                             status=None,
                             comment=""):
        import glob
        import json
        import shutil
        import tempfile

        from smks_studio.utils.file import file_modification_date

        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()
        source_path = self._product.get_direct_read_path()
        directory = os.path.dirname(source_path)
        movie_path = ''

        if not force_conversion:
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
                        # Check if the last conversion is more recent than any source files
                        if file_modification_date(os.path.join(file)) + 50 > last_conversion:
                            movie_path = ''
                            break

        if not movie_path or not os.path.isfile(movie_path):

            source_path, start, duration = self.get_product_images_info()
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

        if status:  # Case if the function is directly trigger by the pipeline
            task_status = status
        else:
            task_status = self.task_status.get_status()

            prod_tracker.add_preview(prod_tracker_id, movie_path,
                                     task_status=task_status, comment=comment)

    def get_product_images_info(self):
        """
        :return: tuple (sequence directory, start frame, duration)
        """
        import shutil
        from smks_studio.utils.file import is_image, get_sequence_pattern, get_frame_id
        folder = self._product.folder

        product = folder.default_product(force_update=True)
        if not product: 
            product = folder.products(True, True)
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
                if is_image(file):  # Avoid audio pattern that can match inside get_frame_id
                    ext = os.path.splitext(file)[-1]
                    supa_logo = os.path.splitext(SUPA_LOGO)[0]+ext
                    if supa_logo:
                        while frame > current_frame + 1:
                            basename = file.split('.')[0]
                            shutil.copyfile(supa_logo, os.path.join(directory, "%s.%s%s" %
                                                         (basename, current_frame+1, ext))
                                            )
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

    def _get_prod_tracker_asset_task_id_by_name(self, task_name, asset_name):
        """ Get the asset's task ID with the given task name and asset name
        :param task_name:  Name of the task to find
        :param asset_name: Name of the asset
        :return: Return the production tracker id of the task, return False if it didn't found it
        """
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        prod_tracker = self.root().project().production_tracker_client()
        try:
            asset = prod_tracker.get_task_of_asset_by_name(task_name, asset_name)

        except InvalidIDError as e:
            logger.debug(e)
            return

        return asset["id"]

    def _get_prod_tracker_shot_task_id_by_name(self, task_name, film_name, sequence_name, shot_name):
        """ Get the task ID with the given task name, film name, sequence name, and shot name
        :param task_name: Name of the task to find
        :param film_name: Name of the film name (or episode)
        :param sequence_name: Name of the sequence
        :param shot_name: Name of the shot
        :return: Return the production tracker id of the task, return False if it didn't found it
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        try:
            shot = prod_tracker.get_task_by_episode_sequence_shot_name(task_name, film_name, sequence_name, shot_name)
        except InvalidIDError as e:
            logger.debug(e)
            return

        return shot["id"]

    def _get_prod_tracker_id(self):
        return self._task._prod_tracker_id.get()

    def _process(self):

        project = self.root().project()
        preset = self.conversion_preset.get_preset()
        prod_tracker = project.production_tracker_client()

        from smks_studio.flow.burrow.project.shot import AnimTask
        from smks_studio.flow.burrow.project.shot import LayoutTask
        from smks_studio.flow.burrow.project.shot.sequence import Sequence
        from smks_studio.flow.burrow.project.shot import CompTask
        from smks_studio.flow.burrow.project.shot import LightingTask
        from smks_studio.flow.burrow.project.shot import ConfoAnimTask
        from smks_studio.flow.burrow.project.asset import LookdevTask

        from smks_studio.flow.burrow.project.asset import Asset

        prod_tracker = project.production_tracker_client()

        # Get the production tracker settings with all the correct tasks name
        prod_settings = project.admin.production_tracker
        id = 0
        task_name = ""

        # Here we get the proper task name, shot name, sequence name, taking care of the different options
        # The film, sequence, and shot name will be different if it's a sequences
        # And it will also be different for the Asset
        if isinstance(self._shot, Sequence):
            film_name = self._sequence.name()
            sequence_name = self._shot.name()
            shot_name = self.root().sequence().admin.production_tracker.sequence_name.get()
            task_name = prod_settings.layout_task_name.get()
        elif isinstance(self._shot, Asset):
            asset_name = self._shot.name()
            if isinstance(self._task, LookdevTask):
                task_name = prod_settings.lookdev_task_name.get()
        else:
            film_name = self._film.name()
            sequence_name = self._sequence.name()
            shot_name = self._shot.name()

            tasks = dict({
                AnimTask: lambda: self.anim_type.get(),
                CompTask: lambda: prod_settings.compositing_task_name.get(),
                LightingTask: lambda: prod_settings.lighting_task_name.get(),
                ConfoAnimTask: lambda: prod_settings.confo_anim_task_name.get(),
                LayoutTask: lambda: prod_settings.confo_layout_task_name.get()
            })

            task_name = ''
            for task_type, name_getter in tasks.items():
                if isinstance(self._task, task_type):
                    task_name = name_getter()
                    break

        # Not a Layout with split option and not an Asset

        if not (isinstance(self._task, LayoutTask) and self.layout_option.get() == self.SPLITTED_SHOT) and\
                not isinstance(self._task._mng.parent._mng.parent, Sequence):
            id = self._task._prod_tracker_id.get()
            # Make sure that the current task is on Kitsu
            if id == 0 or isinstance(self._task, AnimTask):  # The task's id has to be change when it change the task type
                if task_name == '':
                    logging.getLogger('kabaret.smks_studio.settings').warning(
                        "Any production tracker name has been set for this type of task")
                    return
                else:
                    if isinstance(self._shot, Asset):
                        id = self._get_prod_tracker_asset_task_id_by_name(task_name, asset_name)
                    else:
                        id = self._get_prod_tracker_shot_task_id_by_name(task_name, film_name, sequence_name,
                                                                         shot_name)
                    self._task._prod_tracker_id.set(id)
            if not id:
                logging.getLogger('kabaret.smks_studio.settings').warning(
                    "Any task has been found with this name")
                return

            project = self.root().project()
            preset = self.conversion_preset.get_preset()

            # Then upload it with right status and check if it works with layer maybe add a parameter for it
            try:
                self.send_to_prod_tracker(project, id,
                                          force_conversion=self.force_conversion.get(),
                                          preset=preset, comment=self.publish_message.get())
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").error(str(e))
            else:
                source_path = self._product.get_direct_read_path()
                directory = os.path.dirname(source_path)
                logging.getLogger("kabaret.smks_studio.image").info("%s:%s has been sent to prod tracker !" %
                                                                    (self._task.name(),
                                                                     directory))
        else:  # It's a sequence layout with split option
            self.send_sequence_to_split_to_prod_tracker(task_name, film_name, sequence_name)

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()
