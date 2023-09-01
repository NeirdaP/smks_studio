# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import shutil
import threading
import time
from datetime import datetime

from kabaret import flow
from kabaret.app import resources

from smks_studio.flow.common.task.product_task import ProductTask
from smks_kabaret.flow import SmksAction
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.versioning import Versionable, PublishWorkAction, ValidateLastVersionAction, \
    VersionChoice
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct, BaseProduct
from smks_studio.utils.file import ffmpeg_sequence_pattern_to_regex, file_modification_date, compute_frame_path

from smks_studio.resources import font as _  # Do not remove this, mandatory
from smks_studio.resources import flow as _  # for bash processes to work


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
        if inherit_previous_version:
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

    def do_publish(self, publish_message, also_validate=False, trigger_on_validate=True):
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
            if also_validate:
                revision_name = vs_system.get_head_revision(self)
                vs_system.validate_revision(self, revision_name)
        else:
            vs_system.publish(self, publish_message, also_validate)

        if os.path.isdir(old_work_path):
            work_rev = vs_system.get_version_revision(self, "WORK")
            new_work_path = vs_system.get_revision_path(self, work_rev, in_repo=True)

            # Here we put a filter pattern ".*" to not copy hidden files because Samba didn't allow it
            copy_folder(old_work_path, new_work_path, logger=logger.info, if_exists_behavior=REPLACE_IF_EXISTS,
                        skip_pattern='.*')
            logger.debug('Copied folder : {} to {}'.format(old_work_path, new_work_path))

        if also_validate and trigger_on_validate:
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
                            " \nprogress:{}".format(image_path, 100 * (float(i) / file_number)))
                if self.is_image_solid_color(image_path):
                    self.transform_image_into_one_pixel(image_path)
                elif self.is_image_grayscaled(image_path):
                    self.keep_only_first_channel(image_path)


class TexturesFolderProduct(FolderProduct):
    TYPENAME = 'Textures'

    generate_action = flow.Child(flow.Action).ui(hidden=True)
    generate_multi_resolutions_action = flow.Child(GenerateMultiResolutions).ui(label="Generate Multi Resolutions...")
    files_list = flow.HashParam().ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):
        """
        Method used by kabaret to override a child type
        """
        if default_type == Versionable:
            return TexturesFolder
        return super(FolderProduct, self)._injection_provider(slot_name, default_type)

    def get_direct_read_path(
            self, revision_path=False, in_repo=False, ensure_version=False,
            folder=TexturesFolder.HIGH_DIR, version=""
    ):
        """
        return path to use when using the product for reading (usage only and no writing).
        It returns the "VALID" version

        it asks an additional parameter to get a specific folder within the product,
        especially used to get a specific resolution of the textures

        :param revision_path: return the actual physical path rather than a named alias
        :param in_repo: this parameter is actually relevant only for Reversion system which
        has a mirrored folder which is connected to the actual repo (it is faster to read from the
        actual repo)
        :param ensure_version: In current supa systems, read version is named "VALID", if ensure_version
        is True, ensure to get "VALID" version and if not exists it raise an error, otherwise it
        returns the last available version

        :rtype: str
        """
        if not folder:
            return super(TexturesFolderProduct, self).get_direct_read_path(revision_path, in_repo, version=version)
        return os.path.join(
            super(TexturesFolderProduct, self).get_direct_read_path(revision_path, in_repo, version=version), folder
        )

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


class RenderVersionChoice(VersionChoice):
    ALLOW_NEW_VERSION = False

    _send_to_prod_tracker = flow.Parent()  # type: SendToProdTracker

    def get_versionable(self):
        return self._send_to_prod_tracker.get_render_folder()


class SendToProdTracker(ProdTrackerAction):
    """Set this to False if you don't want to fill missing frames with placeholders"""
    FILL_MISSING_FRAMES = True
    DEFAULT_MESSAGE = "Do you want to send a preview to the production tracker ?"

    _product = flow.Parent()  # type: 'RenderProduct'
    _task = flow.Parent(3)  # type: ProductTask
    _tasks = flow.Parent(4)

    publish_message = SmksRelative().ui(icon="message")
    version = flow.Param("", RenderVersionChoice)  # type: RenderVersionChoice
    conversion_preset = flow.Param(ConversionPreset.DEFAULT, ConversionPreset)
    task_status = SmksRelative()

    def get_child_relative_oid(self, relation):
        if relation is SendToProdTracker.task_status:
            return self._task.get_default_work().publish.status.oid()
        if relation is SendToProdTracker.publish_message:
            return self._task.get_default_work().publish.publish_message.oid()

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON
        ui["hidden"] = True

    def get_render_folder(self):
        return self._product.folder

    def get_render_movie(self):
        return self._product.movie

    def allow_context(self, context):
        return self._task.get_prod_tracker_id() != 0

    def get_duration(self):
        task = self._product.get_task()
        try:
            return task.get_montage().nb_frames.get()
        except (AttributeError, NotImplementedError) as e:
            self.logger.debug(str(e))
            return None

    def get_resolution(self):
        task = self._product.get_task()
        try:
            return task.get_settings().image.get_resolution()
        except (AttributeError, NotImplementedError) as e:
            self.logger.debug(str(e))
            return 0, 0

    def send_to_prod_tracker(
            self, prod_tracker_task_id, preset=None,
            status=None, comment="", render_version="VALID"
    ):
        """
        Main function called by the main _process method of this class
        This will create a preview movie and send it to prod tracker with the given status and comment
        :param str prod_tracker_task_id: prod tracker task id to send the preview to
        :param ConversionPreset preset: Presets of the created video
        :param str status: Status to set on prod tracker when sending the preview
        :param str comment: Comment to add on prod tracker when sending the preview
        :param str render_version: version of render to send to prod tracker
        """
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()
        duration = self.get_duration()
        movie_path = self.create_preview_movie(
            preset, fps, supa_burnin=True, render_version=render_version, duration=duration
        )

        if status:
            task_status = status
        else:
            # Get the current smks task status if no status is given
            task_status = self.task_status.get_status()

        prod_tracker.add_preview(prod_tracker_task_id, movie_path,
                                 task_status=task_status, comment=comment)

    @classmethod
    def generate_supa_burnin_command(
        self, date, version, user, fps,
        start_frame, end_frame, camera_name=None,
        camera_lens=None, timecode=False, input_color="", output_color=""
    ):
        """
        :return: burnin options, extra width, extra height
        """
        raise NotImplementedError()

    def create_preview_movie(
        self, preset, fps, supa_burnin=False, render_version="VALID", duration=None
    ):
        """
        Creates a preview movie with the images contained in the product folder
        :param supa_burnin: Option to add supa burnin to the preview (burn into image)
        :param preset: preset to convert the movie to
        :param int fps: fps of the created movie
        :param render_version: version from which we create the movie
        :param duration: if not None, make a video with this duration in frames count
        :return: path of the created movie
        :rtype: str
        """
        import glob
        import json
        import tempfile
        from smks_studio.utils.file import copy_file
        from smks_studio.flow.common.file.image import ImageConverter

        render_folder = self.get_render_folder()
        logger = logging.getLogger("kabaret.smks_studio.images")
        logger.info("Sending movie from {}.{} to Kitsu\nprogress:0".format(
            render_folder.path(), render_version
        ))

        source_pattern, start, images_count = self.get_product_images_info(render_version)
        if not duration:
            duration = images_count
        directory = os.path.dirname(source_pattern)
        sources_info = self.get_image_sequences_from_source_info(source_pattern, fps, start, duration)

        logger.info("Analyse images\nprogress:10")
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        data = {}
        logger.debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            fps = data.get("frame_rate", fps)

        if data:
            duration = min(data.get("frame_count"), duration)

        movie_format = "mov"
        if preset:
            parameters = preset.get_parameters()
            if parameters.get("output_video_format"):
                movie_format = parameters["output_video_format"]
                del parameters["output_video_format"]
            if parameters.get("frame_rate"):
                del parameters["frame_rate"]
        else:
            parameters = dict()
            parameters["output_pixel_format"] = "yuv422p"
            parameters["output_video_codec"] = "prores"
            parameters["output_encode_mode"] = "veryslow"

        ext = os.path.splitext(source_pattern)[-1]
        if ext == ".exr":
            try:
                parameters["layer"] = self._product.get_main_exr_layer()
            except AttributeError:
                pass
            parameters["gamma"] = 2.2

        movie_path = tempfile.NamedTemporaryFile(suffix=".{}".format(movie_format, delete=False)).name
        sounds = self.get_sounds(source_pattern, start, images_count)
        folder = os.path.dirname(source_pattern)
        first_frame = compute_frame_path(source_pattern, start)

        parameters["verbose"] = True
        if not parameters.get("resolution", (0, 0))[0]:
            parameters["resolution"] = self.get_resolution()

        try:
            input_color = self._product.get_color_space()
        except (AttributeError, NotImplementedError):
            input_color = ""

        if not input_color:
            try:
                input_color = ImageConverter.get_color_space(first_frame)
            except Exception as e:
                self.logger.debug(e)
                input_color = "sRGB"

        if supa_burnin:
            logger.info("Generating Burn'in\nprogress:15")

            try:
                render_folder.get_version_path(version=render_version)[0]
            except IndexError:
                versions = render_folder.get_valid_versions()
                version = versions[0] if versions else "?"
            else:
                version = render_version

            version_entry = render_folder.get_version_entry(version)
            try:
                user = self.root().session().cmds.Flow.find_user(login=version_entry[2])
            except Exception:
                user_name = version_entry[2]
            else:
                user_name = user["full_name"]

            try:
                version = version_entry[3].lower().split("render of ", 1)[1]
            except IndexError:
                pass
            else:
                version = version.replace('\n', ' ').split(' ', 1)[0].rsplit('.', 1)[-1]

            render = render_folder.path_basename().replace("Rendered_", "Render_").rsplit("Render_", 1)
            if len(render) > 1:
                render = "\tRender: {}".format(render[-1])
            else:
                render = ""

            output_color = " Output Color: sRGB"  # for now, it is hardcoded

            date = time.strftime(
                "%a, %d %b %Y %H:%M:%S", time.localtime(file_modification_date(folder))
            )
            burnin, extra_w, extra_h = self.generate_supa_burnin_command(
                date=date,
                version=version + render,
                user=user_name,
                fps=fps,
                start_frame=start,
                end_frame=start + duration - 1,
                input_color="\tInput Color: {}".format(input_color),
                output_color=output_color
            )
            parameters["supa_burnin"] = burnin
            resolution = parameters["resolution"]
            parameters["resolution"] = (resolution[0]+extra_w, resolution[1]+extra_h)

        parameters["duration"] = duration
        parameters["input_color"] = input_color

        logger.info("Make Video from image...\nprogress:45")
        try:
            ConvertVideo.convert_multi_sequences(
                sources_info, movie_path, movie_format,
                sounds=sounds, **parameters
            )
        except Exception as e:
            import traceback
            traceback.print_exc()
            logger.info("Converting Video failed !\nprogress:100")
            raise e

        logger.info("Copy to Server\nprogress:75")
        try:
            copy_file(movie_path, self.get_render_movie().path())
        except AttributeError as e:
            # import traceback
            # traceback.print_exc()
            logger.debug("{} has no movie attribute: {}".format(self._product, e))
        else:
            logger.debug("Removing {}".format(movie_path))
            try:
                os.remove(movie_path)
            except OSError as e:
                logger.warning(e)
            logger.info("Sending to Prod Tracker\nprogress:90")
            self.get_render_movie().do_publish("Created preview movie to send to production tracker", also_validate=True)
            movie_path = self.get_render_movie().path()

        logger.info("Movie sent !\nprogress:100")
        return movie_path

    @staticmethod
    def fill_missing_frames(start, source_path):
        """
        Fill missing frames in a sequence with Supamonks placeholder
        """

        import re
        from smks_studio.utils.file import (
            get_frame_id_and_padding
        )

        supa_logo_original = resources.get("icons.flow", "SUPAMONKS-LOGO_white-BGBlack")
        current_frame = start
        directory = os.path.dirname(source_path)
        frame_pattern_regex = ffmpeg_sequence_pattern_to_regex(os.path.basename(source_path))

        frame_ext = os.path.splitext(source_path)[-1]
        supa_logo = os.path.splitext(supa_logo_original)[0] + frame_ext

        if not os.path.isfile(supa_logo):
            raise RuntimeError("Cannot fill with placeholder frames\n"
                               "Placeholder {} does not exist".format(supa_logo))

        for file in sorted(os.listdir(directory)):
            # Test if the file is a frame like filename.0001.ext
            if not re.match(frame_pattern_regex, file):
                continue

            try:
                frame = get_frame_id(file)
            except ValueError:
                continue

            ext = os.path.splitext(file)[-1]
            supa_logo = os.path.splitext(supa_logo_original)[0] + ext

            if not supa_logo:
                continue

            while frame > current_frame + 1:
                basename = file.split('.')[0]

            ext = os.path.splitext(file)[-1]
            supa_logo = os.path.splitext(SUPA_LOGO)[0] + ext

            if not supa_logo:
                continue

            while frame > current_frame + 1:
                basename = file.split('.')[0]
                placeholder_path = os.path.join(
                    directory, "%s.%04d%s" % (basename, current_frame + 1, ext)
                )
                shutil.copyfile(supa_logo, placeholder_path)
                current_frame += 1
            current_frame = frame

    @staticmethod
    def get_image_sequences_from_source_info(source_pattern, fps, start, duration):
        """
        Fill missing frames in a sequence with Supamonks placeholder
        """

        import re
        from smks_studio.utils.file import (
            get_frame_id_and_padding
        )
        results = []

        supa_logo_original = resources.get("icons.flow", "SUPAMONKS-LOGO_white-BGBlack")
        # there is many extension of this logo, let's take png
        supa_logo_original = supa_logo_original.rsplit(".", 1)[0] + ".png"
        directory = os.path.dirname(source_pattern)
        frame_pattern_regex = ffmpeg_sequence_pattern_to_regex(os.path.basename(source_pattern))

        current_start = start
        current_frame = start
        for file in sorted(os.listdir(directory)):
            # Test if the file is a frame like filename.0001.ext
            if not re.match(frame_pattern_regex, file):
                continue

            try:
                frame, padding = get_frame_id_and_padding(file)
            except ValueError:
                continue

            if frame > current_frame + 1:
                current_end = current_frame
                current_sequence = dict(
                    path=source_pattern,
                    frame_rate=fps,
                    edit_start=current_start-start,
                    sequence_start=current_start,
                    duration=current_end-current_start+1
                )
                results.append(current_sequence)
                current_start = frame

            current_frame = frame

        current_end = start + duration
        if current_frame < current_end:
            current_sequence = dict(
                path=source_pattern,
                frame_rate=fps,
                edit_start=current_start - start,
                sequence_start=current_start,
                duration=current_end - current_start
            )
            results.append(current_sequence)
        return results

    @staticmethod
    def rename_file_sequence(source_path_template):
        """
        Rename a file sequence to get consecutive frames
        Useful since ffmpeg doesn't handle non-consecutive frames with the %0Xd syntax

        Ex: frame.0001.exr      frame.0001.exr
            frame.0006.exr  ->  frame.0002.exr
            frame.0011.exr      frame.0003.exr
        """
        import re

        source_basename = os.path.basename(source_path_template)
        source_folder = os.path.dirname(source_path_template)

        percent_digit_re = r"%0(\d)d"
        n_digits = int(re.search(percent_digit_re, source_basename).group(1))
        frame_pattern_regex = ffmpeg_sequence_pattern_to_regex(source_basename)
        frame_expr = frame_pattern_regex.split(".")[1]

        files = [f for f in sorted(os.listdir(source_folder)) if re.match(frame_pattern_regex, f)]

        for i, file in enumerate(files):
            new_filename = re.sub(frame_expr, str(i + 1).zfill(n_digits), file)
            os.rename(os.path.join(source_folder, file), os.path.join(source_folder, new_filename))

    def get_product_images_info(self, render_version="VALID"):
        """
        :return: tuple (sequence directory, start frame, duration)
        """
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern

        folder = self.get_render_folder()
        product = folder.default_product(force_update=True, version=render_version)
        if not product:
            product = folder.products(True, True)
            try:
                product = product.values()
            except AttributeError:  # is a list
                pass

            try:
                product = next(iter(product))
            except StopIteration:
                raise RuntimeError("Cannot find images in {}.{}!".format(folder, render_version))

        # Copy images to a temp folder to not create placeholders in the render folder
        # in case there are missing frames

        vs_system = self.root().project().versioning_system()
        source_dir = vs_system.get_path(folder, version=render_version, in_repo=True)

        product_basename = os.path.basename(product[1])
        source = os.path.join(source_dir, product_basename)
        if not os.path.isfile(source):
            if os.path.isdir(os.path.join(source_dir, "beauty")):
                source = os.path.join(source_dir, "beauty", product_basename)
        source_pattern = get_ffmpeg_sequence_pattern(source)

        start = product[2]
        duration = product[3] - product[2] + 1

        if not self.FILL_MISSING_FRAMES:
            raise NotImplementedError()

        return source_pattern, start, duration

    def get_sounds(self, source_path="", start=1, duration=100):
        import glob
        import json

        if not source_path:
            return []

        sounds = []

        directory = os.path.dirname(source_path)
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        logging.getLogger('kabaret.smks_studio.file').debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            sounds = data.get("sounds", [])
            if data.get("sound"):
                sounds.append(data.get("sound"))
            for i in range(len(sounds)):
                sounds[i]["path"] = os.path.join(directory, sounds[i]["filename"])
        return sounds

    def get_prod_tracker_task_id(self):
        """
        You can overwrite this method by returning the prod tracker task id you want to send the images to

        :return: production tracker task id or 0 if no id is found in the task
        :rtype: str or int (0)
        """
        prod_tracker_id = self._task.task_tracker.get_tracked_tasks()[0].get_prod_tracker_id()

        return prod_tracker_id

    def _process(self):
        prod_tracker = self.root().project().production_tracker_client()
        preset = self.conversion_preset.get_preset()

        prod_tracker_id = self.get_prod_tracker_task_id()

        try:
            self.send_to_prod_tracker(
                prod_tracker_id, preset=preset, comment=self.publish_message.get(),
                render_version=self.version.get_version()
            )
        except Exception as e:
            import traceback
            traceback.print_exc()
            logging.getLogger("kabaret.smks_studio.image").error(
                "Error happened when sending to Kitsu: {}".format(e)
            )
        else:
            source_path = self.get_render_folder().get_direct_read_path(version=self.version.get_version())
            logging.getLogger("kabaret.smks_studio.image").info(
                "{}:{}\nhas been sent to prod tracker into !\nlink: {}".format(
                    self._task.name(), source_path, prod_tracker.get_task_link(prod_tracker_id)
                )
            )

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()


class SendAssetToProdTracker(SendToProdTracker):
    _asset = flow.Parent(5)

    def generate_supa_burnin_command(
        self, date, version, user, fps,
        start_frame, end_frame, camera_name=None,
        camera_lens=None, timecode=False, input_color="", output_color=""
    ):
        """
        WARNING: you need to define the output manually at the end of the command
        :param timecode:
        :param camera_lens:
        :param date:
        :param version:
        :param user:
        :param camera_name:
        :param fps:
        :param start_frame:
        :param end_frame:
        :return: burnin options, extra width, extra height
        """
        from kabaret.app import resources
        asset_name = self._asset.name()
        project_name = self.root().project().name()
        task_name = self._task.name()

        # Replace "\\" by "/" and ":" by "\:" for FFMPEG syntax
        font_bold = resources.get("font", "Montserrat-Bold.ttf").replace("\\", "/")
        font_extrabold = resources.get("font", "Montserrat-ExtraBold.ttf").replace("\\", "/")

        burnin_height = 140
        half_burnin_height = burnin_height/2

        # Padding
        # So there are y padding at the top and h-ih-y a the bottom
        filter = "[0:v]pad=w={H}*iw/ih+iw:h={H}+ih:x={halfH}*iw/ih:y={halfH}:color=black[vid]".format(
            H=burnin_height, halfH=half_burnin_height
        )

        # Date
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=date,
            font=font_bold,
            font_size=15,
            x="40+{}*w/h".format(half_burnin_height),
            y=11
        )
        # Version
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="Version\\: {}".format(version),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=28,
            font_size=15,
            font_color="white"
        )
        # Username
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="User\\: {}".format(user),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=47,
            font_size=15,
            font_color="white"
        )
        # Project name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=project_name,
            font=font_extrabold,
            x="(w/2)-(tw/2)",
            y=13,
            font_size=21,
            font_color="white"
        )
        # Task name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=task_name,
            font=font_bold,
            x="(w/2)-(tw/2)",
            y=39,
            font_size=18,
            font_color="white"
        )
        # Frame rate
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="FPS\\: {}".format(fps),
            font=font_bold,
            x="w-w/4",
            y="h-40",
            font_size=18,
            font_color="white"
        )
        if timecode:
            # Timecode
            filter += "," + ConvertVideo.generate_timecode_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="h-35",
                font_size=18,
                font_color="white",
            )
        # Current frame number
        filter += "," + ConvertVideo.generate_frame_drawtext_filter(
            start_number=start_frame,
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-56",
            font_size=24,
            font_color="white",
        )
        # Start-End frame
        filter += "," + ConvertVideo.generate_drawtext_filter(
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-35",
            font_size=18,
            font_color="white",
            text="{start_frame}-{end_frame}".format(start_frame=start_frame, end_frame=end_frame)
        )
        # Asset Name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y="h-45",
            font_size=30,
            font_color="white",
            text=asset_name
        )
        if camera_lens:
            # Camera lens
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="40",
                font_size=18,
                font_color="white",
                text="Lens\\: {}".format(camera_lens)
            )
        # Camera name
        if camera_name:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                text="Camera\\: {}".format(camera_name),
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="15",
                font_size=18,
                font_color="white"
            )
        # Colorspace
        if input_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="11",
                font_size=15,
                font_color="white",
                text=input_color
            )
        if output_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="28",
                font_size=15,
                font_color="white",
                text=output_color
            )
        # Scale and overlay of the logo : it must been set as the 2nd input
        # Here we intentionaly remove the ouput to permit to choose the name after
        filter += ",[logo]scale=-1:45[img],[vid][img]overlay=(W/2)-(w/2):H-57"
        return filter, 0, 0


class SendShotToProdTracker(SendToProdTracker):
    _shot = flow.Parent(5)
    _sequence = flow.Parent(7)
    _film = flow.Parent(9)

    def generate_supa_burnin_command(
        self, date, version, user, fps,
        start_frame, end_frame, camera_name=None,
        camera_lens=None, timecode=False, input_color="", output_color=""
    ):
        """
        WARNING: you need to define the output manually at the end of the command
        :param timecode:
        :param camera_lens:
        :param date:
        :param version:
        :param user:
        :param camera_name:
        :param fps:
        :param start_frame:
        :param end_frame:
        :param str input_color:
        :param str output_color:
        :return: burnin options, extra width, extra height
        """
        from kabaret.app import resources
        sequence_name = self._sequence.name()
        shot_name = self._shot.name()
        project_name = self._film.name()
        task_name = self._task.name()

        # Replace "\\" by "/" and ":" by "\:" for FFMPEG syntax
        font_bold = resources.get("font", "Montserrat-Bold.ttf").replace("\\", "/")
        font_extrabold = resources.get("font", "Montserrat-ExtraBold.ttf").replace("\\", "/")

        burnin_height = 140
        half_burnin_height = burnin_height/2

        # Padding
        # So there are y padding at the top and h-ih-y a the bottom
        filter = "[0:v]pad=w={H}*iw/ih+iw:h={H}+ih:x={halfH}*iw/ih:y={halfH}:color=black[vid]".format(
            H=burnin_height, halfH=half_burnin_height
        )
        # Date
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=date,
            font=font_bold,
            font_size=15,
            x="40+{}*w/h".format(half_burnin_height),
            y=11
        )
        # Version
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="Version\\: {}".format(version),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=28,
            font_size=15,
            font_color="white"
        )
        # Username
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="User\\: {}".format(user),
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y=47,
            font_size=15,
            font_color="white"
        )
        # Project name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=project_name,
            font=font_extrabold,
            x="(w/2)-(tw/2)",
            y=13,
            font_size=21,
            font_color="white"
        )
        # Task name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=task_name,
            font=font_bold,
            x="(w/2)-(tw/2)",
            y=39,
            font_size=18,
            font_color="white"
        )
        # Frame rate
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="FPS\\: {}".format(fps),
            font=font_bold,
            x="w-w/4",
            y="h-40",
            font_size=18,
            font_color="white"
        )
        if timecode:
            # Timecode
            filter += "," + ConvertVideo.generate_timecode_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="h-35",
                font_size=18,
                font_color="white",
            )
        # Current frame number
        filter += "," + ConvertVideo.generate_frame_drawtext_filter(
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-56",
            font_size=24,
            font_color="white",
            start_number=start_frame
        )
        # Start-End frame
        filter += "," + ConvertVideo.generate_drawtext_filter(
            font=font_bold,
            x="w-tw-40-{}*w/h".format(half_burnin_height),
            y="h-35",
            font_size=18,
            font_color="white",
            text="{start_frame}-{end_frame}".format(start_frame=start_frame, end_frame=end_frame)
        )
        # Sequence name, shot name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            font=font_bold,
            x="40+{}*w/h".format(half_burnin_height),
            y="h-45",
            font_size=30,
            font_color="white",
            text="{} {}".format(sequence_name, shot_name)
        )
        if camera_lens:
            # Camera lens
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="40",
                font_size=18,
                font_color="white",
                text="Lens\\: {}".format(camera_lens)
            )
        # Camera name
        if camera_name:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                text="Camera\\: {}".format(camera_name),
                font=font_bold,
                x="w-300-{}*w/h".format(half_burnin_height),
                y="15",
                font_size=18,
                font_color="white"
            )

        # Colorspace
        if input_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="11",
                font_size=15,
                font_color="white",
                text=input_color
            )
        if output_color:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                font=font_bold,
                x="w-tw-40-{}*w/h".format(half_burnin_height),
                y="28",
                font_size=15,
                font_color="white",
                text=output_color
            )
        # Scale and overlay of the logo : it must be set as the 2nd input
        # Here we intentionaly remove the ouput to permit to choose the name after
        filter += ",[logo]scale=-1:45[img],[vid][img]overlay=(W/2)-(w/2):H-57"
        return filter, 0, 0


from smks_studio.flow.burrow.products.images.render import RenderProduct
