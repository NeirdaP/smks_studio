import tempfile
import logging
import glob
import json
from time import strftime, gmtime
from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.file.blast import PlayBlastGroup

from smks_studio.flow.organ.project.admin import ProdTrackerStatusChoiceOption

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


class SendToProdTrackerAction(SmksAction):
    """
    This action will send the blast or the layer inside the production tracker (available only for Kitsu now) to the
    corresponding task that as been filled up in the Production Tracking Admin Settings of the Organ Project.
    Have a good day :)
    """

    icon = 'prod'
    SPLITTED_SHOT, NORMAL_LAYOUT = LayoutChoiceOption.SPLITTED_SHOT, \
                                   LayoutChoiceOption.NORMAL_LAYOUT
    BLOCKING, SPLINE, POLISH, NORMAL_ANIM = AnimChoiceOption.BLOCKING, \
                                            AnimChoiceOption.SPLINE, \
                                            AnimChoiceOption.POLISH, \
                                            AnimChoiceOption.NORMAL_ANIM
    _task = flow.Parent(2)
    _tasks = flow.Parent(3)
    _product = flow.Parent()
    _film = flow.Parent(5)
    _sequence = flow.Parent(3)
    _film_for_shot = flow.Parent(7)

    conversion_preset = flow.Param("", ConversionPreset).watched()
    force = flow.BoolParam().ui(hidden=True)
    task_status = flow.Param("", ProdTrackerStatusChoiceOption)

    DEFAULT_MESSAGE = "You're about to send it to the production tracker"

    # Hidden by default
    anim_type = flow.Param(AnimChoiceOption.DEFAULT, AnimChoiceOption)
    layout_option = flow.Param(LayoutChoiceOption.DEFAULT, LayoutChoiceOption)
    render_folder = flow.Param("", RenderFolderOption)

    OK, CANCEL = "Upload it !", "Cancel"

    def __init__(self, parent, name):
        super(SendToProdTrackerAction, self).__init__(parent, name)

    def allow_context(self, context):
        """ Display the context windows
        :param context:
        :return:
        """
        return self.root().project().production_tracker_client().is_connected()

    def get_buttons(self):
        if self.DEFAULT_MESSAGE:
            self.message.set(self.DEFAULT_MESSAGE)
        return [self.CANCEL, self.OK]

    def needs_dialog(self):
        return True

    def _fill_ui(self, ui):
        """ Display the Action button if the production tracker is connected
        :param ui:
        :return:
        """
        super(SendToProdTrackerAction, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON

    def _get_prod_tracker_task_id_by_name(self, task_name, film_name, sequence_name, shot_name):
        """ Get the task kitsu ID with the given task name, film name, sequence name, and shot name
        :param task_name: Name of the task to find
        :param film_name: Name of the film name (or episode)
        :param sequence_name: Name of the sequence
        :param shot_name: Name of the shot
        :return: Return the production tracker id of the task
        """
        prod_tracker = self.root().project().production_tracker_client()
        id = prod_tracker.get_task_by_episode_sequence_shot_name(task_name, film_name, sequence_name, shot_name)["id"]
        return id

    def _get_task_prod_tracker_id(self):  # Use this function at first but if it's null => search with the function by_name
        return self._task._prod_tracker_id.get()  # TO CHECK IF IT'S A LAYER OR NOT BEFORE

    def send_to_prod_tracker(self, project, prod_tracker_id, force=False, preset=None):
        """
        :param project: project kabaret object
        :param prod_tracker_id: id where to send the blast
        :param force:
        :param preset:
        :return: The preview file path (tmp folder)
        """
        from smks_studio.flow.common.file.blast import PlayBlastGroup

        import glob
        import json
        import shutil
        import tempfile
        import os
        import logging

        from smks_studio.utils.file import file_modification_date

        prod_tracker = project.production_tracker_client()
        fps = project.get_settings().image.frame_rate.get()

        if isinstance(self._product, PlayBlastGroup):
            source_path = self._product.folder.get_direct_read_path()
        else:  # It is a RenderFolder

            folders = self._product.mapped_items()
            for folder in folders:
                if folder.name().endswith(self.render_folder.get()):
                    source_path = folder.get_first_frame_full_path()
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
            montage = self._task.get_montage()
            source_path = self.get_product_images_info(product_name=self.render_folder.get())[0]
            start, end = montage.get_scene_range()
            duration = end - start + 1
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

            versions = list(filter(
                lambda version: version != "HEAD",
                self._task.scene.get_valid_versions()
            ))
            if not versions:
                version = "V00?"
            else:
                version = versions[-1]

            parameters["supa_burnin"] = self.generate_supa_burnin_command(
                date=strftime("%Y-%m-%d %H\\:%M\\:%S", gmtime()),
                version=version,
                user=self.root().session().cmds.Flow.current_user()['full_name'],
                fps=fps, start_frame=start, end_frame=start+duration-1
            )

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

        return prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=status_name, sequence_image_folder=directory)

    def send_sequence_to_split_to_prod_tracker(self, task_name, film_name, sequence_name, force=False, preset=None):

        from smks_studio.utils.file import file_modification_date

        import glob
        import json
        import shutil
        import tempfile
        import os
        import logging
        # Get all relative shots name and start/end frame and loop over it

        for shot in self._sequence.shots.mapped_items():

            shot_name = shot.name()
            last = shot.montage.last.get()
            start = shot.montage.first.get()
            duration = (last - start) + 1  # Take in count the first frame
            prod_tracker_id = self._get_prod_tracker_task_id_by_name(task_name, film_name, sequence_name, shot_name)

            project = self.root().project()
            prod_tracker = project.production_tracker_client()
            preset = self.conversion_preset.get_preset()

            movie_path = ''

            fps = project.get_settings().image.frame_rate.get()

            source_path = self._product.folder.get_direct_read_path()  # It is a PlayBlastGroup because it is a sequence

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

    def get_product_images_info(self, product_name=None):
        """
        :param product_name: Optional argument to get a specific folder
        :return: tuple (sequence directory, start frame, duration)
        """
        from smks_studio.utils.file import get_sequence_pattern, get_frame_id, is_image
        from smks_studio.flow.organ.project.film.render import RenderFolders
        from smks_studio.utils.image import burn_text
        import shutil
        import os

        product = None

        if not isinstance(self._product, RenderFolders):
            folder = self._product.folder  # Change folder
        else:
            folder = self._product
        if not product_name:
            product = folder.default_product()
        else:  # Get the correct folder if it's specified
            folders = folder.mapped_items()
            for folder in folders:
                if folder.name().endswith(product_name):
                    product = folder.default_product()

        if not product:
            product = self._product.folder.products(True, True)
            if not product:
                raise RuntimeError("Cannot find images !")
            product = product[0]

        source_path = get_sequence_pattern(product[1])
        source_dir, source_pattern = os.path.split(source_path)
        start = product[2]
        duration = product[3] - product[2] + 1
        meta_files = glob.glob1(source_dir, "*.meta")
        meta_file = os.path.join(source_dir, meta_files[0]) if meta_files else ''

        logging.getLogger('kabaret.organ.file').debug("Loading meta: %r" % meta_file)
        camera = 'unknown'
        lens = 'unknown'
        user = 'unknown'

        data = dict()
        if os.path.exists(meta_file):
            with open(meta_file) as fp:
                data = json.load(fp)
            camera = data.get("camera", camera)
            lens = data.get("camera_focal", lens)
            user = data.get("user", user)

        frames_info = data.get('frame_data', dict())

        burned_path = tempfile.mkdtemp(suffix="BURNED")
        logger = logging.getLogger("kabaret.smks_studio.images")
        logger.info("Burning metadata\nprogress:0")
        max = len(os.listdir(source_dir))

        for i, file in enumerate(sorted(os.listdir(source_dir))):
            logger.info("Burning metadata\nprogress:%s" % (100 * i / max))
            dst = os.path.join(burned_path, file)
            src = os.path.join(source_dir, file)
            shutil.copyfile(src, dst)
            if is_image(file):
                try:
                    frame = get_frame_id(file)
                except ValueError:
                    continue
                frame_info = frames_info.get(str(frame)) or frames_info.get(frame, dict())

                info = [
                    "Shot:%s" % self._task.get_shot().name(), "Start:%s" % start,
                    "Frame:%s" % frame, "End:%s" % (start+duration-1),
                    "Camera:%s" % frame_info.get('camera', camera),
                    "Lens:%s" % frame_info.get('camera_focal', lens), 'User:%s' % user
                ]
                burn_text(dst, '\n'.join(info), dst, align_x='right', size_font=18)
        logger.info("Burning metadata\nprogress:100")

        return os.path.join(burned_path, source_pattern), start, duration

    def get_sounds(self):
        import glob
        import json
        import os
        import logging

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

    def process(self):
        from smks_studio.flow.organ.project.film.layout import Layout
        from smks_studio.flow.organ.project.film.lighting import Lighting
        from smks_studio.flow.organ.project.film.comp import Comp
        from smks_studio.flow.organ.project.film.anim import Anim
        from smks_studio.flow.common.file.blast import PlayBlastGroup

        import logging
        #  Check if the button is for a blast or a layer
        if isinstance(self._product, PlayBlastGroup):
            image_folder = self._product.folder.get_direct_read_path()
        else:  # It is a RenderFolder
            image_folder = self._product.mapped_items()[0].get_first_frame_full_path()

        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        # Get the production tracker settings with all the correct tasks name
        prod_settings = project.admin.production_tracker
        id = 0
        task_name = ""

        # Here we get the proper task taking care of the different options
        # The film, sequence, and shot name will be different if it's a sequences
        if isinstance(self._task, Layout):
            film_name = self._film.name()
            sequence_name = self._sequence.name()
            shot_name = "_SEQ"  # Todo: Here change with the feedback
            task_name = prod_settings.layout_task_name.get()
        else:

            film_name = self._film_for_shot.name()
            sequence_name = self._film.name()
            shot_name = self._sequence.name()

            if isinstance(self._task, Anim):
                if self.anim_type.get() == self.SPLINE:
                    task_name = prod_settings.anim_spline_task_name.get()
                elif self.anim_type.get() == self.POLISH:
                    task_name = prod_settings.anim_polish_task_name.get()
                elif self.anim_type.get() == self.BLOCKING:
                    task_name = prod_settings.anim_blocking_task_name.get()
                elif self.anim_type.get() == self.NORMAL_ANIM:
                    task_name = prod_settings.anim_task_name.get()
            elif isinstance(self._task, Comp):
                task_name = prod_settings.compositing_task_name.get()
            elif isinstance(self._task, Lighting):
                task_name = prod_settings.lighting_task_name.get()

        if not (isinstance(self._task, Layout) and self.layout_option.get() == self.SPLITTED_SHOT):

            id = self._task._prod_tracker_id.get()
            # Make sure that the current task is on Kitsu
            if id == 0 or isinstance(self._task, Anim):  # The task's id has to be change when it change the task type
                if not task_name == '':
                    id = self._get_prod_tracker_task_id_by_name(task_name, film_name, sequence_name,
                                                                shot_name)  # Local function that will search the id
                    self._task._prod_tracker_id.set(id)
                else:
                    logging.getLogger('kabaret.smks_studio.settings').warning(
                        "Any production tracker name has been set for this tasks")

            if id != 0:
                project = self.root().project()
                preset = self.conversion_preset.get_preset()
                # Then upload it with right status and check if it works with layer maybe add a parameter for it
                try:
                    self.send_to_prod_tracker(project, id, force=self.force.get(), preset=preset)
                    logging.getLogger("kabaret.smks_studio.image").info("%s:%s has been sended to prod tracker !" %
                                                                        (self._task.name(),
                                                                         image_folder))
                except Exception as e:
                    logging.getLogger("kabaret.smks_studio.image").error(
                        "Cannot send to prod tracker !\n{}".format(str(e))
                    )

        else:
            self.send_sequence_to_split_to_prod_tracker(task_name, film_name, sequence_name, shot_name)

    def run(self, button):

        if button == self.CANCEL:
            return
        import threading
        threading.Thread(target=self.process).start()


class OrganPlayBlastGroup(PlayBlastGroup):

    send_to_prod_tracker = flow.Child(SendToProdTrackerAction)

    def __init__(self, parent, name):
        super(OrganPlayBlastGroup, self).__init__(parent, name)
