
import logging
import os

import kabaret.flow as flow
from smks_kabaret.flow.user import UserType

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction, SmksRelative

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.prod_trackers import ProdTrackerAction

from smks_studio.flow.burrow.project.settings import Settings
from smks_studio.flow.burrow.project.settings import LightingRenderSettings
from smks_studio.flow.burrow.project.settings import CompoRenderSettings
from smks_studio.flow.burrow.project.shot.sequence import Sequences

from smks_kabaret.values.choices import SmksMultiChoice
from .edit import Edit


class GlobalSettings(SmksObject):
    """
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Preroll: Frames count for the preroll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    use_one_cam_per_sequence = flow.BoolParam(True).ui(
        tooltip="When this param is activated, the layout will"
                " be initialized with one camera. ")
    shots_start_frame = flow.Param(1001)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.Param(1)
    simulation_preroll = flow.Param(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)
        self.simulation_preroll.set(None)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
            bake_samples=self.bake_samples.get()
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())
        self.bake_samples.set(settings.bake_samples.get())


class SyncFilmsFromProdTracker(ProdTrackerAction):
    """
    Action that will synchronize all films of the production tracker
    so it will synchronize all the shots inside all the sequences inside all the films.
    Allow for : Prod, Tech
    Todo: /Wip\ The different parameters allow you to synchronize also tasks of shots, castings, tasks, montage
    Todo: or Synchronize only missing shots
    """

    _films = flow.Parent()

    running = flow.BoolParam().ui(hidden=True)

    only_missing = flow.BoolParam(True)
    update_montage = flow.BoolParam(False)
    update_castings = flow.BoolParam(False)
    update_tasks_status = flow.BoolParam(False)

    DEFAULT_MESSAGE = "Are you sure to synchronize films from the production tracker ?"
    OK = "Synchronize"

    def __init__(self, parent, name):
        super(SyncFilmsFromProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def allow_context(self, context):
        return True

    def get_buttons(self):
        # if self.running.get():
        # self.message.set("Synchronizing is currently running")
        # return [self.CANCEL]
        return super(SyncFilmsFromProdTracker, self).get_buttons()

    def synchronize(self, prod_tracker_shots):
        """ Take all the shots of the production tracker and synchronize all the project with a specific sequences nomenclature
        Todo: /Wip\ It will consider the parameter send by the user Update_Montage, Update_Castings
        :param list[dict] prod_tracker_shots: Prod tracker list of dict of all the shots
        """

        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.shot')

        for i, prod_tracker_shot in enumerate(prod_tracker_shots):

            is_missing = False
            if not prod_tracker_shot['name']:  # Avoid shot that didn't have name
                continue

            # Todo: Adjust the nomenclature easily with the Prod
            is_shot = False
            film_and_sequence_name = prod_tracker_shot['sequence']['name'].title().split('_')
            film_name, sequence_name = film_and_sequence_name[0], film_and_sequence_name[1]
            shot_name = sequence_name + '_' + prod_tracker_shot['name'].title()

            #  Adding shot that doesn't exists
            film_already_exists = [film.name().title() for film in self._films.mapped_items()]
            if not film_name in film_already_exists:
                is_missing = True
                self._films.add(film_name)
                sequences = self._films.get_mapped(film_name).sequences
                sequences.add(sequence_name)

                shots = sequences.get_mapped(sequence_name).shots
                shot = shots.add(shot_name)
                shot._prod_tracker_id.set(prod_tracker_shot['id'])

            else:
                sequences = self._films.get_mapped(film_name).sequences
                sequence_already_exists = [sequence.name().title() for sequence in
                                           sequences.mapped_items()]
                if not sequence_name in sequence_already_exists:
                    is_missing = True
                    sequences.add(sequence_name)

                    shots = sequences.get_mapped(sequence_name).shots
                    shot = shots.add(shot_name)
                    shot._prod_tracker_id.set(prod_tracker_shot['id'])
                else:
                    shots = sequences.get_mapped(sequence_name).shots
                    shot_already_exists = [shot.name().title() for shot in shots.mapped_items()]
                    if not shot_name in shot_already_exists:
                        is_missing = True

                        shots = sequences.get_mapped(sequence_name).shots
                        shot = shots.add(shot_name)
                        shot._prod_tracker_id.set(prod_tracker_shot['id'])
                    else:
                        shot = shots.get_mapped(shot_name)

            if (is_missing or not self.only_missing.get()) and self.update_tasks_status.get():
                shot.update_from_prod_tracker()
            shots.touch()

        self.running.set(False)
        self._films.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_shots = prod_tracker.get_shots()

        # Todo: Change it in a Job
        # self.running.set(True)

        self._sync_process = threading.Thread(target=self.synchronize,
                                              args=[prod_tracker_shots])
        self._sync_process.start()

    def _fill_ui(self, ui):
        super(SyncFilmsFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


class FilmSettings(Settings):
    global_settings = flow.Child(GlobalSettings).ui(label="Global")
    lighting_render = flow.Child(LightingRenderSettings)
    compo_render = flow.Child(CompoRenderSettings)
    project = flow.Parent(3)

    def set_settings(self, settings):
        super(FilmSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        self.lighting_render.set_settings(settings.lighting_render)
        self.compo_render.set_settings(settings.compo_render)

    def sync_with_project_settings(self):
        # Sync the film settings with their corresponding settings in project if they exist
        self.image.set_settings(self.project.settings.image)
        self.rendering.set_settings(self.project.settings.rendering)
        self.compositing.format.set(self.project.settings.compositing.format.get())
        self.shading.maya_turn.set(self.project.settings.shading.maya_turn.get())

    def as_dict(self):
        result_dict = super(FilmSettings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        result_dict.update(self.lighting_render.as_dict())
        result_dict.update(self.compo_render.as_dict())
        return result_dict


class RemoveFilmAction(SmksAction):
    ICON = 'delete'
    USER_RESTRICTION = UserType.PROD

    _films = flow.Parent(2)
    _film = flow.Parent()
    confirm = flow.SessionParam(False).ui(editor='bool')
    OK = 'Remove it !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Are you sure to remove %s' % self._film.name())
        return super(RemoveFilmAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        if not self.confirm.get():
            self.message.set('<font color=red>Enter "Confirm" !</font>')
            return self.get_result(close=False)

        films = self._films
        films.remove(self._film.name())
        films.touch()


class Film(SmksObject, FolderMixin):
    ICON = 'sequence'
    FOLDER = ''
    project = flow.Parent(2)

    sequences = flow.Child(Sequences).ui(expanded=True, default_height=300)
    edit = flow.Child(Edit).ui(expanded=True)
    open_edit = SmksRelative(default_type=SmksAction).ui(hidden=True)
    settings = flow.Child(FilmSettings)

    _prod_tracker_id = flow.Param()
    remove = flow.Child(RemoveFilmAction)

    def get_child_relative_oid(self, relation):
        if relation is Film.open_edit:
            return self.edit.open_edit.oid()

    def path_dirname(self):
        return os.path.join(super(Film, self).path_dirname(), self.FOLDER)

    def get_settings(self):
        return self.settings

    def make_timelines(self):
        from opentimelineio import schema, opentime, adapters
        from smks_studio.utils.file import get_resolve_sequence_path, get_ffmpeg_sequence_pattern
        from smks_studio.flow.common.dcc_scripts.resolve import utils
        from smks_studio.flow.burrow.project.shot import AnimTask, CompTask
        from smks_studio.flow.burrow.project.shot.lighting import BaseLightingTask

        frame_rate = self.settings.image.frame_rate.get()

        tasks_types_by_folder = dict({
            "/{}/BLAST/ANIM".format(self.name()): AnimTask,
            "/{}/RENDER/LIGHTING".format(self.name()): BaseLightingTask,
            "/{}/RENDER/COMPO".format(self.name()): CompTask,
            # "/{}/RENDER/POLISH".format(self.name()): PolishTask,  # Not Yet Implemented
        })

        clips_per_tracks = dict()
        for task_type in tasks_types_by_folder.values():
            clips_per_tracks[task_type.TYPENAME] = []

        for sequence in self.sequences.mapped_items():
            for shot in sequence.shots.mapped_items():  # type: Shot
                if not shot.name().startswith('P') and not shot.name().startswith('S'):
                    continue
                for folder, task_type in tasks_types_by_folder.items():
                    # media_pool.SetCurrentFolder(folders[folder])
                    task = shot.tasks.get_task_of_type(task_type)  # type: ProductTask
                    if not task:
                        continue
                    images = task.default_images_product()
                    if not images:
                        continue
                    image_products = images.folder.products(update=False, ensure_version=True)
                    if not image_products:
                        image_products = images.folder.products(update=True, ensure_version=True)

                    medias = []
                    for product_name, product in image_products.items():
                        if not product:
                            continue
                        path = get_resolve_sequence_path(product[1], product[2], product[3])
                        pattern = get_ffmpeg_sequence_pattern(product[1])
                        media = {
                            "FilePath": pattern.replace('\\', '/'),
                            "ResolveFilePath": path.replace('\\', '/'),
                            "StartIndex": product[2], "EndIndex": product[3],
                            "Duration": product[3] - product[2]
                        }
                        medias.append(media)
                    if medias:
                        # clips = media_pool.ImportMedia(medias)
                        for media in medias:
                            clips_per_tracks[task_type.TYPENAME].append(dict(
                                path=media["ResolveFilePath"],
                                first=shot.montage.first.get(),
                                last=shot.montage.last.get(),
                                duration=shot.montage.nb_frames.get(),
                                source_duration=media["Duration"]
                            ))

        timeline = schema.Timeline(
            name=self.name(), global_start_time=opentime.from_frames(0, frame_rate)
        )
        for track, clips in clips_per_tracks.items():
            track = schema.Track(name=track)
            timeline.tracks.append(track)
            last_end = 0
            for clip in clips:
                if clip["first"] > last_end + 1:
                    track.append(schema.Gap(
                        duration=opentime.from_frames(clip["first"] - last_end, frame_rate)
                    ))
                elif clip["first"] < last_end:
                    continue  # make a new track
                time_range = opentime.TimeRange(
                    start_time=opentime.from_frames(0, frame_rate),
                    duration=opentime.from_frames(clip["source_duration"], frame_rate)
                )
                ref = schema.ExternalReference(
                    target_url=clip["path"],
                    # available range is the content available for editing
                    available_range=time_range
                )
                track.append(schema.Clip(
                    name=clip["name"],
                    media_reference=ref,
                    source_range=time_range
                ))
                last_end = clip["last"]


class FilmTypeChoice(flow.values.ChoiceValue):
    DEFAULT = "Normal"
    CHOICES = {
        DEFAULT: Film
    }

    @classmethod
    def default_value(cls):
        return cls.DEFAULT

    def choices(self):
        return self.CHOICES.keys()

    def get_type(self):
        return self.CHOICES[self.get()]


class FilmChoice(flow.values.ChoiceValue):
    _films = flow.Parent(2)

    def choices(self):
        names = self._films.mapped_names()
        if not self.get():
            self.set_default_value(names[0])
        return self._films.mapped_names()


class CreateFilmAction(SmksAction):
    """
    Action that will create a film that will contain some sequences
    """
    ICON = 'add'
    DEFAULT_MESSAGE = "Create new film:"
    CANCEL, OK = 'Cancel', 'Create'

    _films = flow.Parent()
    project = flow.Parent(2)

    film_name = flow.Param('Frouti_Vegui_Saison_05')
    film_type = flow.Param(FilmTypeChoice.default_value(), FilmTypeChoice)

    global_settings = flow.Child(GlobalSettings)

    def get_buttons(self):
        from smks_kabaret.flow.user import UserType
        self.sync_global_settings_to_project()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
            if UserType.get_level_of(current_user['type']) < UserType.get_level_of(
                    UserType.LEAD_ARTIST):
                raise Exception()
        except Exception:
            self.message.set(
                "<font color='orange'><b>Please ask your lead before creating a film !</b></orange>")
            return [self.OK, self.CANCEL]
        return [self.CANCEL, self.OK]

    def run(self, button):

        if button == self.CANCEL:
            return

        if button == self.OK:
            film_name = self.film_name.get()
            film = self._films.add(film_name, self.film_type.get_type())
            film.settings.global_settings.set_settings(self.global_settings)
            film.settings.sync_with_project_settings()
            self.message.set('Film %r created.' % film_name)
            self._films.touch()

    def sync_global_settings_to_project(self):
        # Sync global UI settings with the project ones 
        self.global_settings.shots_start_frame.set(self.project.settings.global_settings.shots_start_frame.get())
        self.global_settings.bake_start_frame.set(self.project.settings.global_settings.bake_start_frame.get())
        self.global_settings.bake_samples.set(self.project.settings.global_settings.bake_samples.get())
        self.global_settings.simulation_preroll.set(self.project.settings.global_settings.simulation_preroll.get())

    def unit_test(self):
        self.film_type.set(FilmTypeChoice.DEFAULT)
        self.film_name.set("zzFilmDev")
        self.run(self.OK)


class ChangeFilmTypeAction(flow.Action):
    _films = flow.Parent()

    film = flow.Param(None, FilmChoice)
    film_type = flow.Param(FilmTypeChoice.default_value(), FilmTypeChoice)
    CANCEL, OK = 'Cancel', 'Change'

    def get_buttons(self):
        self.message.set('Change type of:')
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.film_type.get_type() != self._films.get_mapped_type(self.film.get()):
            self._films.change_type(self.film.get(), self.film_type.get_type())
            film = self._films.get_mapped(self.film.get())
            film.sequences.change_type(None, None)
            for sequence in film.sequences.mapped_items():
                sequence.shots.change_type(None, None)


class FilmChoices(SmksMultiChoice):

    def unfiltered_choices(self):
        return self.root().project().films.mapped_names()


class MultiExportAnimDataAction(SmksAction):
    ICON = "anim"
    DEFAULT_MESSAGE = "Export anim data for all anim tasks of all shots for selected films"
    films = flow.Param([], FilmChoices)

    def run(self, button):
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.shared.data_export import SubmitBake
        if button == self.CANCEL:
            return

        for film_name in self.films.get():
            film = self.root().project().films.get_mapped(film_name)
            for sequence in film.sequences.mapped_items():
                for shot in sequence.shots.mapped_items():
                    anim_task = shot.get_task_of_type(AnimTask)
                    if not anim_task:
                        continue
                    export_anim_data_job = anim_task.actors_to_bake.jobs.create_job(force=True)
                    anim_task.actors_to_bake.submit._configure_job(export_anim_data_job, SubmitBake.OK_ALL)
                    export_anim_data_job.submit()

    def needs_dialog(self):
        return True


class Films(SmksMap, FolderMixin):
    ICON = 'sequence'
    FOLDER = 'FILMS'
    project = flow.Parent()

    create_film = flow.Child(CreateFilmAction)
    export_anim_data_batch = flow.Child(MultiExportAnimDataAction)
    # change_film_type = flow.Child(ChangeFilmTypeAction)

    _sync_films_from_prod_tracker = flow.Child(SyncFilmsFromProdTracker)

    @classmethod
    def mapped_type(cls):
        return Film

    def columns(self):
        return ['Name']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(
                UserType.LEAD_ARTIST):
            return

        film_departments = (UserDepartments.ANIM, UserDepartments.LIGHTING, UserDepartments.FX)
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in film_departments)

    def path_basename(self):
        return super(Films, self).path_basename().upper()

    def unit_test(self):
        # init new test film
        self.create_film.unit_test()
        # init new sequence
        film = self.get_mapped("zzFilmDev")
        film.sequences.create_sequence.sequence_name.set("SEQ001")
        film.sequences.create_sequence.connect_to_prod_tracker.set(False)
        film.sequences.create_sequence.run(film.sequences.create_sequence.OK)
        # init new shot
        sequence = film.sequences.get_mapped("SEQ001")
        sequence.unit_test()
