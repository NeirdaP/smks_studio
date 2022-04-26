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
from smks_studio.flow.common.task import SmksTaskStatusChoice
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
        self._product.generate_multi_resolutions(asynchrone=True)
        time.sleep(3)


class TexturesFolder(ReviewableFolder):
    """
    This ReviewableFolder duplicates textures when publishing to get a Work version which keeps
    current textures
    """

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


class TexturesFolderProduct(FolderProduct):
    FAMILY = 'Textures'

    LOW_DIR = "lo"
    MIDDLE_DIR = "md"
    HIGH_DIR = "hi"

    update_action = flow.Child(flow.Action).ui(hidden=True)
    generate_multi_resolutions_action = flow.Child(GenerateMultiResolutions).ui(label="Generate Multi Resolutions...")
    files_list = flow.HashParam().ui(hidden=True)

    def _injection_provider(self, slot_name, default_type):
        """
        method used by kabaret to override a child type
        """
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

    _product = flow.Parent()
    _task = flow.Parent(3)
    _tasks = flow.Parent(4)

    _shot = flow.Parent(5)
    _sequence = flow.Parent(7)
    _film = flow.Parent(9)
    publish_message = SmksRelative().ui(icon="message")
    conversion_preset = flow.Param(ConversionPreset.DEFAULT, ConversionPreset)

    task_status = SmksRelative()

    DEFAULT_MESSAGE = "Do you want to send a preview to the production tracker ?"

    def get_child_relative_oid(self, relation):
        if relation is SendToProdTracker.task_status:
            return self._task.get_default_work().publish.status.oid()
        if relation is SendToProdTracker.publish_message:
            return self._task.get_default_work().publish.publish_message.oid()

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def send_to_prod_tracker(self, project,
                             prod_tracker_task_id,
                             preset=None,
                             status=None,
                             comment=""):
        """
        Main function called by the main _process method of this class
        This will create a preview movie and send it to prod tracker with the given status and comment
        :param SmksProject project: Smks_studio project object
        :param str prod_tracker_task_id: prod tracker task id to send the preview to
        :param ConversionPreset preset: Presets of the created video
        :param str status: Status to set on prod tracker when sending the preview
        :param str comment: Comment to add on prod tracker when sending the preview
        """
        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()
        movie_path = self.create_preview_movie(preset, fps)

        if status:
            task_status = status
        else:
            # Get the current smks task status if no status is given
            task_status = self.task_status.get_status()

        prod_tracker.add_preview(prod_tracker_task_id, movie_path,
                                 task_status=task_status, comment=comment)

    def create_preview_movie(self, preset, fps):
        """
        Creates a preview movie with the images contained in the product folder
        :param preset: preset to convert the movie to
        :param int fps: fps of the created movie
        :return: path of the created movie
        :rtype: str
        """
        import glob
        import json
        import shutil
        import tempfile

        source_path = self._product.get_direct_read_path()
        directory = os.path.dirname(source_path)

        source_path, start, duration = self.get_product_images_info()
        meta_files = glob.glob1(directory, "*.meta")
        meta_file = os.path.join(directory, meta_files[0]) if meta_files else ''

        data = {}
        logger = logging.getLogger("kabaret.smks_studio.images")
        logger.debug("Loading meta: %r" % meta_file)
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            fps = data.get("frame_rate", fps)

        if data:
            duration = min(data.get("frame_count"), duration)

        movie_format = "mp4"
        if preset:
            parameters = preset.get_parameters()
            if parameters.get("output_video_format"):
                movie_format = parameters["output_video_format"]
                del parameters["output_video_format"]
            if parameters.get("frame_rate"):
                del parameters["frame_rate"]
        else:
            parameters = dict()
            parameters["output_video_format"] = "mov"
            parameters["output_pixel_format"] = "yuv422p"
            parameters["output_video_codec"] = "prores"
            parameters["output_encode_mode"] = "veryslow"

        ext = os.path.splitext(source_path)[-1]
        if ext == "exr":
            parameters["layer"] = self._product.get_main_exr_layer()
            parameters["gamma"] = 2.2

        movie_path = tempfile.NamedTemporaryFile(suffix=".{}".format(movie_format, delete=False)).name
        sounds = self.get_sounds()
        ConvertVideo.convert_sequence(source_path, start, duration, fps, movie_path, movie_format,
                                      sounds=sounds, **parameters)
        try:
            shutil.copyfile(movie_path, self._product.movie.path())
        except AttributeError as e:
            logger.error(e)
        else:
            self._product.movie.do_publish("Created preview movie to send to production tracker", also_validate=True)
            movie_path = self._product.movie.path()

        return movie_path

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

    def get_prod_tracker_task_id(self):
        """
        You can overwrite this method by returning the prod tracker task id you want to send the images to

        :return: production tracker task id or 0 if no id is found in the task
        :rtype: str or int (0)
        """
        prod_tracker_task_id = self._task.get_prod_tracker_id()
        if prod_tracker_task_id == 0:
            prod_tracker = self.root().project().production_tracker_client()
            shot = self._task.get_shot()
            sequence = shot.get_sequence()
            film = sequence.get_film()

            prod_tracker_task_id = prod_tracker.get_task_by_episode_sequence_shot_name(self._task.name(),
                                                                                       film.name(),
                                                                                       sequence.name(),
                                                                                       shot.name())
            self._task.set_prod_tracker_id(prod_tracker_task_id)

        return prod_tracker_task_id

    def _process(self):

        project = self.root().project()
        preset = self.conversion_preset.get_preset()

        prod_tracker_id = self.get_prod_tracker_task_id()

        try:
            self.send_to_prod_tracker(project, prod_tracker_id,
                                      preset=preset, comment=self.publish_message.get())
        except Exception as e:
            logging.getLogger("kabaret.smks_studio.image").error(str(e))
        else:
            source_path = self._product.get_direct_read_path()
            directory = os.path.dirname(source_path)
            logging.getLogger("kabaret.smks_studio.image").info("{}:{} has been sent to prod tracker !".format
                                                                (self._task.name(),
                                                                 directory))

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()
