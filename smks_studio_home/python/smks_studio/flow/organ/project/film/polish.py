# lib imports
import logging
import os
from time import strftime, gmtime

import kabaret.flow as flow
from smks_kabaret.flow import SmksAction

from smks_kabaret.values.choices import FilterChoices, ClearChoices, SelectAllChoices
# smks_studio.flow.organ imports
from smks_studio.flow.common.action.video import ConversionPreset, ConvertVideo
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.afterfx import AfterFXScript, InitializeScriptAction

from smks_studio.utils.flow_utils import ActionMirror, OnValidateOptions
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.file.render_folder import RenderFolder

from .shot_task import ShotTask
from smks_studio.flow.common.event_log import EventLog
from ..admin import ProdTrackerStatusChoiceOption


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    create_new_render_version = flow.Param(True).ui(editor='bool')


class PolishRenderedSequences(Browser):
    
    polish = flow.Parent()
    
    def get_root_path(self):
        return self.polish.render.get_version_path(version='VALID')


class ShowPathAction(flow.Action):
    
    _folder = flow.Parent()

    def allow_context(self, context):
        work_path = self._folder.polish.get_output_sequence()
        return os.path.isdir(os.path.dirname(os.path.dirname(work_path)))

    def get_buttons(self):
        path = self._folder.get_folder_path()
        self.message.set(path)
        return ['Ok']
        
    def run(self, button):
        pass


class RenderVersion(flow.values.ChoiceValue):
    DEFAULT = '<New Version>'

    _create_action = flow.Parent()

    def __init__(self, parent, name):
        super(RenderVersion, self).__init__(parent, name)
        self._versions = []

    def choices(self):
        script = self._create_action._polish.script
        self._versions = script.get_versions()
        return [self.DEFAULT] + self._versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(RenderVersion, self).get()
        choices = self.choices()
        if v not in choices:
            v = choices[0]
        return v

    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(RenderVersion, self).set(value)

    def resolve_version(self):
        if not self._versions:
            self.choices()
        value = self.get()

        if value not in self._versions:
            value = self._create_action._polish.script.compute_new_version()
            self._versions.insert(0, value)

        if '(' in value:
            return value.split('(', 1)[0].strip()
        return value


class CreateNewRenderVersionAction(flow.Action):

    _polish = flow.Parent(2)

    version_to_create = flow.Param(RenderVersion.DEFAULT, RenderVersion)

    CANCEL, OK, NEW_VERSION = 'Cancel', 'Ok', '_new_version_'

    def get_script_path_no_version(self):
        return self._polish.script.filename.get()

    def run(self, button):
        if button == self.NEW_VERSION:
            self.version_to_create.set_new_version()

        version = self.version_to_create.resolve_version()

        output_folder = self._polish.create_new_render_folder(version)
        # self._polish.script.create_render(output_folder)

        self._polish.render.touch()


class SendToProdTrackerAction(SmksAction):
    """
    This action will send the blast or the layer inside the production tracker (available only for Kitsu now) to the
    corresponding task that as been filled up in the Production Tracking Admin Settings of the Organ Project.
    Have a good day :)
    """

    icon = 'prod'
    POLISH_TASK_NAME = "Polish compo"

    _task = flow.Parent(2)
    _product = flow.Parent()  # type: RenderFolder
    _shot = flow.Parent(3)

    conversion_preset = flow.Param("", ConversionPreset).watched()
    force = flow.BoolParam().ui(hidden=True)
    task_status = flow.Param("", ProdTrackerStatusChoiceOption)

    DEFAULT_MESSAGE = "You're about to send it to the production tracker"
    OK, CANCEL = "Upload it !", "Cancel"

    def allow_context(self, context):
        """ Display the context windows
        :param context:
        :return:
        """
        return self.root().project().production_tracker_client().is_connected()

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

    # Use this function at first but if it's null => search with the function by_name
    def _get_task_prod_tracker_id(self):
        return self._task._prod_tracker_id.get()  # TO CHECK IF IT'S A LAYER OR NOT BEFORE

    def generate_supa_burnin_command(self, date, version, user, fps, start_frame,
                                     end_frame, camera_name=None, camera_lens=None,
                                     timecode=False):
        """
        WARNING: you need to define the output manually at the end of the command

        Generates a supa burnin according to parameters. It add two topdown black cartouche
        where we put some white text to describe rendered images.
        you can see an example here smks_studio_home/docs/source/images/supa_burnin_example.png

        It use drawtext filter of ffmpeg
        """
        from kabaret.app import resources
        from smks_studio.resources import font as _  # Do not remove this, mandatory for bash processes to work

        project_name = self.root().project().name()
        film_name = self._shot.sequence.film.name()
        sequence_name = self._shot.sequence.name()
        shot_name = self._shot.name()
        task_name = self.POLISH_TASK_NAME

        # Replace "\\" by "/" and ":" by "\:" for FFMPEG syntax
        font_bold = resources.get("font", "Montserrat-Bold.ttf").replace("\\", "/")
        font_extrabold = resources.get("font", "Montserrat-ExtraBold.ttf").replace("\\", "/")

        # Padding
        # So there are y padding at the top and h-ih-y a the bottom
        filter = "[0:v]pad=w=iw:h=140+ih:x=0:y=70:color=black[vid]"
        # Date
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text=date,
            font=font_bold,
            font_size=15,
            x=40,
            y=11
        )
        # Version
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="Version\\: {}".format(version),
            font=font_bold,
            x=40,
            y=28,
            font_size=15,
            font_color="white"
        )
        # Username
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="User\\: {}".format(user),
            font=font_bold,
            x=40,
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
                x="w-300",
                y="h-35",
                font_size=18,
                font_color="white",
            )
        # Current frame number
        filter += "," + ConvertVideo.generate_frame_drawtext_filter(
            start_number=start_frame,
            font=font_bold,
            x="w-tw-40",
            y="h-56",
            font_size=24,
            font_color="white",
        )
        # Start-End frame
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="{start_frame}-{end_frame}".format(start_frame=start_frame, end_frame=end_frame),
            font=font_bold,
            x="w-tw-40",
            y="h-35",
            font_size=18,
            font_color="white",
        )
        # Sequence name, shot name
        filter += "," + ConvertVideo.generate_drawtext_filter(
            text="{} {}".format(sequence_name, shot_name),
            font=font_bold,
            x="40",
            y="h-45",
            font_size=30,
            font_color="white",
        )
        if camera_lens:
            # Camera lens
            filter += "," + ConvertVideo.generate_drawtext_filter(
                text="Lens\\: {}".format(camera_lens),
                font=font_bold,
                x="w-300",
                y="40",
                font_size=18,
                font_color="white",
            )
        # Camera name
        if camera_name:
            filter += "," + ConvertVideo.generate_drawtext_filter(
                text="Camera\\: {}".format(camera_name),
                font=font_bold,
                x="w-300",
                y="15",
                font_size=18,
                font_color="white"
            )
        # Scale and overlay of the logo : it must been set as the 2nd input
        # Here we intentionaly remove the ouput to permit to choose the name after
        filter += ",[1:v]scale=-1:45[img],[vid][img]overlay=(W/2)-(w/2):H-57"
        return filter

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

        source_path = self._product.get_direct_read_path()
        movie_path = ''

        logger = logging.getLogger("kabaret.smks_studio.polish")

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
            logger.info("Searching images\nprogress:10")

            montage = self._task.get_montage()
            images_info = self.get_product_images_info()
            source_path = images_info[0]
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
                self._product.get_valid_versions()
            ))
            if not versions:
                version = "V00?"
            else:
                version = versions[-1]

            logger.info("Computing Burn'in\nprogress:20")
            parameters["supa_burnin"] = self.generate_supa_burnin_command(
                date=strftime("%Y-%m-%d %H\\:%M\\:%S", gmtime()),
                version=version,
                user=self.root().session().cmds.Flow.current_user()['full_name'],
                fps=fps, start_frame=start, end_frame=start+duration-1
            )

            movie_path = tempfile.NamedTemporaryFile(suffix='.%s' % format, delete=False).name
            sounds = self.get_sounds()
            logger.info("Convert Video\nprogress:50")
            ConvertVideo.convert_sequence(source_path, images_info[1], images_info[2], fps, movie_path, format,
                                          sounds=sounds, **parameters)

            logger.info("Copying Video to Server\nprogress:70")
            try:
                shutil.copyfile(movie_path, self._product.movie.path())
            except AttributeError:
                pass
            else:
                self._product.movie.do_publish("Create Movie for sending to Kitsu", also_validate=True)
                movie_path = self._product.movie.path()

        status_name = prod_tracker._status_by_short_name[self.task_status.get()]['name']
        logger.info("Sending Video to Prod Tracker\nprogress:80")
        return prod_tracker.add_preview(prod_tracker_id, movie_path, task_status=status_name)

    def get_product_images_info(self):
        """
        :param product_name: Optional argument to get a specific folder
        :return: tuple (sequence directory, start frame, duration)
        """
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern
        import os

        folder = self._product
        product = folder.default_product(direct_path=True, force_update=True)

        if not product:
            product = self._product.products(True, True)
            if not product:
                raise RuntimeError("Cannot find images !")
            product = product[0]

        source_path = get_ffmpeg_sequence_pattern(product[1])
        source_dir, source_pattern = os.path.split(source_path)
        start = product[2]
        duration = product[3] - product[2] + 1

        return os.path.join(source_dir, source_pattern), start, duration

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
        logger = logging.getLogger("kabaret.smks_studio.polish")
        logger.info("Send To Prod Tracker\nprogress:0")
        image_folder = self._product.get_direct_read_path()

        logger.info("Finding prod tracker task\nprogress:0")
        id = self._task._prod_tracker_id.get()
        # Make sure that the current task is on Kitsu
        if id == 0:  # The task's id has to be change when it change the task type
            task_name = self.POLISH_TASK_NAME
            sequence = self._shot.sequence
            film = sequence.film

            # Local function that will search the id
            id = self._get_prod_tracker_task_id_by_name(task_name, film.name(), sequence.name(),
                                                        self._shot.name())
            self._task._prod_tracker_id.set(id)


        project = self.root().project()
        preset = self.conversion_preset.get_preset()
        # Then upload it with right status and check if it works with layer maybe add a parameter for it
        try:
            self.send_to_prod_tracker(project, id, force=self.force.get(), preset=preset)
            logging.getLogger("kabaret.smks_studio.image").info("%s:%s has been sent to prod tracker !" %
                                                                (self._task.name(),
                                                                 image_folder))
        except Exception as e:
            import traceback
            traceback.print_exc()
            logging.getLogger("kabaret.smks_studio.image").error(
                "Cannot send to prod tracker !\n{}".format(str(e))
            )

    def run(self, button):

        if button == self.CANCEL:
            return
        import threading
        threading.Thread(target=self.process).start()


class PolishRenderFolder(RenderFolder):
    
    polish = flow.Parent()  # type: Polish
    create_new_version_action = flow.Child(CreateNewRenderVersionAction).ui(hidden=True)
    send_to_prod_tracker = flow.Child(SendToProdTrackerAction)

    show_path = flow.Child(ShowPathAction)

    def get_render_source(self):
        return self.polish.script

    def path_dirname(self):
        return os.path.join(super(PolishRenderFolder, self).path_dirname(), 'render')
    
    def path_basename(self):
        shot = self.polish.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish-Render'

    def get_folder_path(self):
        work_path = self.polish.get_output_sequence()
        sys_path = work_path.replace('\\WORK\\', '\\SYSTEM\\RVS\\REPO\\')
        return sys_path.rsplit('.', 2)[0] + '.####.png'


class PolishInputChoices(flow.values.MultiChoiceValue):

    _ae_script = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)
    select_all = flow.Child(SelectAllChoices)
    filter = flow.Child(FilterChoices).ui(label='Filter...')
    _filter = flow.SessionParam('')

    def __init__(self, parent, name):
        super(PolishInputChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self):
        if not self._choices:
            self._choices.update(self._ae_script.available_inputs())
        filter = str(self._filter.get())
        return sorted(key for key in self._choices.keys() if filter in key)

    def get_inputs(self):
        return [self._choices[key] for key in self.get()]


class InitializePolishAction(InitializeScriptAction):
    inputs = flow.Param([], PolishInputChoices)

    def get_buttons(self):
        return ['Initialize']

    def run(self, button):
        _inputs = self.inputs.get_inputs()
        inputs = []
        for name, path, i_start, i_end, oid in _inputs:
            inputs.append((name, path, i_start, i_end, 0))
        self._file.do_init(self.get_settings(), inputs)


class AddPolishInputsAction(InitializeScriptAction):
    inputs = flow.Param([], PolishInputChoices)

    def allow_context(self, context):
        return os.path.exists(self._file.path())

    def get_buttons(self):
        return ['Add']

    def run(self, button):
        _inputs = self.inputs.get_inputs()
        inputs = []
        for name, path, i_start, i_end, oid in _inputs:
            inputs.append((name, path, i_start, i_end, 0))
        self._file.do_init(self.get_settings(), inputs)


class PolishTaskScript(AfterFXScript):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/polish"

    initialize = flow.Child(InitializePolishAction)
    add_input = flow.Child(AddPolishInputsAction)

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''

        shot = self.task.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish'+ext

    def available_inputs(self):
        shot = self.task.shot

        products = dict()
        products.update(shot.lighting.layers.products(update=True))
        products.update(shot.comp.layers.products(update=True))
        return products


class OpenAEScriptAction(ActionMirror):

    ICON = "afterfx"
    SHOW_IN_PARENT_INLINE = True

    _polish_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenAEScriptAction, self).__init__(parent, name)
        self.set_mirrored_action(self._polish_parent.script.edit)


class OpenRenderShortcut(ActionMirror):

    ICON = 'pdplayer'

    _comp = flow.Parent()

    def __init__(self, parent, name):
        super(OpenRenderShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._comp.render.open)

    def run(self, button):
        return super(OpenRenderShortcut, self).run(button)


class Polish(ShotTask):

    ICON = "polish"
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/polish"

    open_polish = flow.Child(OpenAEScriptAction).ui(default="True", hidden=True)
    open_render = flow.Child(OpenRenderShortcut)

    script = flow.Child(PolishTaskScript)
    on_validate_options = flow.Child(OnValidateParams)

    publish = flow.Child(PublishAll)
    render = flow.Child(PolishRenderFolder).ui(label='Render Folder')

    log = flow.Child(EventLog).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file == self.script:
            if self.on_validate_options.create_new_render_version.get():
                self.log.add_entry('Validate Polish Script', 'Creating New Render Version')
            else:
                self.log.add_entry('Validate Polish Script', 'New Render Version not requested in on_validate_options, nothing to do...')
                return
            self.create_new_render_folder()

    def get_output_sequence(self):
        first_frame = self.shot.montage.first.get()
        return os.path.join(
            self.render.dirname.get(),
            '%s.%04i.png' % (self.render.path_basename(), first_frame)
        )

    def create_new_render_folder(self, version=None):
        import logging

        if not version:
            version = self.script.compute_new_version()

        logger = logging.getLogger('kabaret.smks_studio.polish')

        vs_system = self.root().project().versioning_system()

        try:
            vs_system.add_version_to_version(self.script, version, 'VALID')
        except TypeError:
            import traceback
            logger.error("Cannot set the version %s to the script %s\n\nTraceback:\n%s" %
                         (version, self.script.path(), traceback.format_exc()))

        first_frame = self.shot.montage.first.get()

        self.render.create_new_version(version, False)
        path = vs_system.get_path(self.render, version=version, in_repo=False)

        # first_frame = os.path.join(path, '%s.%04i.png' % (self.render.path_basename(), first_frame))
        # with open(first_frame, 'w') as fh:
        #     fh.write('#\n# Template file name done by Kabaret\n#\n\n')
        logger.info("The new render folder has been created, here is the path to use:\n%s"
                    % self.render.get_folder_path())
        return path

    def summary(self):
        summary = self.script.summary()
        return summary

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def get_work_file(self):
        return self.script
