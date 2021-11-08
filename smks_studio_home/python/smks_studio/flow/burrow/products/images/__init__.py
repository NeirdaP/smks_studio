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
from smks_studio.flow.burrow.project.admin import ProdTrackerStatusChoiceOption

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

    def update_from_source(self, source):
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
    BLOCKING, SPLINE, POLISH, NORMAL_ANIM = 'Blocking', 'Spline', 'Polish anim', 'Normal'
    CHOICES = [BLOCKING, SPLINE, POLISH]
    DEFAULT = NORMAL_ANIM

    _task = flow.Parent(3)

    def _fill_ui(self, ui):
        # Display the context only if it is a anim
        if self._task.name() == "anim":
            ui["hidden"] = False
        else:
            ui["hidden"] = True

class LayoutChoiceOption(flow.values.ChoiceValue):
    """
    Layout option for sending blast or files to prod tracker
    """
    SPLITTED_SHOT, NORMAL_LAYOUT = 'Divide and send to shots task', 'Send to sequence'
    CHOICES = [SPLITTED_SHOT, NORMAL_LAYOUT]
    DEFAULT = NORMAL_LAYOUT

    _task = flow.Parent(3)

    def _fill_ui(self, ui):
        # Display the context only if it is a layout
        if self._task.name() == "layout":
            ui["hidden"] = False
        else:
            ui["hidden"] = True

class RenderFolderOption(flow.values.ChoiceValue):
    """
    Get all the render folder that are available
    """

    _task = flow.Parent(3)
    _comp_folders = flow.Parent(2)

    def choices(self):
        from smks_studio.flow.organ.project.film.render import RenderFolders

        rows = []
        # We can fill the ui only if the parent are RenderFolders
        if isinstance(self._comp_folders, RenderFolders):
            # Here we clean the name to get only the suffix of the folders
            prefix = self._comp_folders.mapped_type().get_layer_folder_prefix_for_layers(self._comp_folders)
            prefix_len = len(prefix)
            for item in self._comp_folders.mapped_items():
                row = item.path_basename()[prefix_len:]  # Firegreen style
                rows.append(row)
            if not self.get():
                self.set_default_value(rows[0])
        return rows

    def _fill_ui(self, ui):
        # Display the context only if it is a render layer task
        if self._task.name() == "comp" or self._task.name() == "lighting":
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

    conversion_preset = flow.Param("", ConversionPreset).watched()

    # Param useful if the movie has been already made but comport some bug in the conversion process
    force_conversion = flow.BoolParam()
    task_status = flow.Param("", ProdTrackerStatusChoiceOption)

    # Hidden by default
    anim_type = flow.Param(AnimChoiceOption.DEFAULT, AnimChoiceOption)
    layout_option = flow.Param(LayoutChoiceOption.DEFAULT, LayoutChoiceOption)
    render_folder = flow.Param("", RenderFolderOption)

    OK = "Launch the rabbid !"
    DEFAULT_MESSAGE = "Want you send a preview to the production tracker ?"

    def _fill_ui(self, ui):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        ui["icon"] = prod_tracker.ICON

    def send_sequence_to_split_to_prod_tracker(self, task_name, film_name, sequence_name, force_conversion=False, preset=None):

        from smks_studio.utils.file import file_modification_date

        import glob
        import json
        import shutil
        import tempfile
        import os
        import logging
        # Get all relative shots name and start/end frame and loop over it

        for shot in self._shot.shots.mapped_items():

            shot_name = shot.name()
            last = shot.montage.last.get()
            start = shot.montage.first.get()
            duration = (last - start) + 1  # Take in count the first frame

            prod_tracker_id = self._get_prod_tracker_task_id_by_name(task_name, film_name, sequence_name, shot_name)
            if not prod_tracker_id:
                logging.getLogger('kabaret.smks_studio.settings').warning(
                    "Any {} has been found for {}_{}_{}".format(task_name, film_name, sequence_name, shot_name))

            project = self.root().project()
            prod_tracker = project.production_tracker_client()
            preset = self.conversion_preset.get_preset()

            movie_path = ''

            fps = project.get_settings().image.frame_rate.get()

            source_path = self._product.get_direct_read_path()
            directory = os.path.dirname(source_path)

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
                            if file_modification_date(os.path.join(file)) + 50 > last_conversion:
                                movie_path = ''
                                break

            if not movie_path or not os.path.isfile(movie_path):

                source_path = self.get_product_images_info()[0]  # We don't get the start frame and end frame from here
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
                    parameters["layer"] = ""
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

            status_name = prod_tracker._status_by_short_name[self.task_status.get()]['name']

            prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=status_name, sequence_image_folder=directory)

    def send_to_prod_tracker(self, project, prod_tracker_id, force_conversion=False, preset=None, status=None):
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
            task_status = self.task_status.get()
        prod_tracker.add_preview(prod_tracker_id, movie_path,
                                 task_status=task_status,
                                 sequence_image_folder=directory)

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
                if supa_logo: # Todo: Inspect here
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

    def _get_prod_tracker_task_id_by_name(self, task_name, film_name, sequence_name, shot_name):
        """ Get the task ID with the given task name, film name, sequence name, and shot name
        :param task_name: Name of the task to find
        :param film_name: Name of the film name (or episode)
        :param sequence_name: Name of the sequence
        :param shot_name: Name of the shot
        :return: Return the production tracker id of the task, return False if it didn't found it
        """
        prod_tracker = self.root().project().production_tracker_client()
        id = prod_tracker.get_task_by_episode_sequence_shot_name(task_name, film_name, sequence_name, shot_name)["id"]
        return id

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

        prod_tracker = project.production_tracker_client()

        # Get the production tracker settings with all the correct tasks name
        prod_settings = project.admin.production_tracker
        id = 0
        task_name = ""

        # Here we get the proper task taking care of the different options
        # The film, sequence, and shot name will be different if it's a sequences

        if isinstance(self._shot, Sequence):
            film_name = self._sequence.name()
            sequence_name = self._shot.name()
            shot_name = "_SEQ"  # Todo: Can be a production param
            task_name = prod_settings.layout_task_name.get()
        else:
            film_name = self._film.name()
            sequence_name = self._sequence.name()
            shot_name = self._shot.name()

            # Here we get the task name
            if isinstance(self._task, AnimTask):
                if self.anim_type.get() == self.SPLINE:
                    task_name = prod_settings.anim_spline_task_name.get()
                elif self.anim_type.get() == self.POLISH:
                    task_name = prod_settings.anim_polish_task_name.get()
                elif self.anim_type.get() == self.BLOCKING:
                    task_name = prod_settings.anim_blocking_task_name.get()
                elif self.anim_type.get() == self.NORMAL_ANIM:
                    task_name = prod_settings.anim_task_name.get()
            elif isinstance(self._task, CompTask):
                task_name = prod_settings.compositing_task_name.get()
            elif isinstance(self._task, LightingTask):
                task_name = prod_settings.lighting_task_name.get()
            elif isinstance(self._task, ConfoAnimTask):
                task_name = prod_settings.confo_anim_task_name.get()

        if not (isinstance(self._task, LayoutTask) and self.layout_option.get() == self.SPLITTED_SHOT):

            id = self._task._prod_tracker_id.get()
            # Make sure that the current task is on Kitsu
            if id == 0 or isinstance(self._task, AnimTask):  # The task's id has to be change when it change the task type
                if task_name == '':
                    logging.getLogger('kabaret.smks_studio.settings').warning(
                        "Any production tracker name has been set for this type of task")
                else:
                    id = self._get_prod_tracker_task_id_by_name(task_name, film_name, sequence_name,
                                                                shot_name)
                    self._task._prod_tracker_id.set(id)
            if not id:
                logging.getLogger('kabaret.smks_studio.settings').warning(
                    "Any task has been found with this name")

            project = self.root().project()
            preset = self.conversion_preset.get_preset()

            source_path = self._product.get_direct_read_path()
            directory = os.path.dirname(source_path)
            # Then upload it with right status and check if it works with layer maybe add a parameter for it
            try:
                self.send_to_prod_tracker(project, id, force_conversion=self.force_conversion.get(), preset=preset)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio.image").error(str(e))
            else:
                logging.getLogger("kabaret.smks_studio.image").info("%s:%s has been sended to prod tracker !" %
                                                                    (self._task.name(),
                                                                     directory))
        else:
            self.send_sequence_to_split_to_prod_tracker(task_name, film_name, sequence_name, shot_name)

    def run(self, button):
        if button is self.CANCEL:
            return
        import threading
        threading.Thread(target=self._process).start()
