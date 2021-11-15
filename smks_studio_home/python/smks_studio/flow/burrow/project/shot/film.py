"""
TODO: This file is globally a copy past from organ so it can contain some error
"""
import logging
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.prod_trackers import ProdTrackerAction

from smks_studio.flow.burrow.project.settings import Settings
from smks_studio.flow.burrow.project.settings import LightingRenderSettings
from smks_studio.flow.burrow.project.settings import CompoRenderSettings

from smks_studio.flow.burrow.project.shot.sequence import Sequences


class GlobalSettings(SmksObject):
    """ Copy past from organ
    * Shots Start Frame: First frame of all shots, if None (not set), shots starts at the frame defined in montage
    * Bake Start Frame: Start frame of bake, if None (not set), the bake use the shot actual range
    * Simulation Preroll: Frames count for the preroll, if set, the bake will take count the this number of frame before
    the actual start frame.
    * Auto validate bake: If set to True/On, the Animation alembic cache will be validate after the bake.
    """
    ICON = "settings"

    shots_start_frame = flow.Param(None)
    bake_start_frame = flow.Param(None)
    bake_samples = flow.Param(1)
    simulation_preroll = flow.Param(101)

    auto_validate_bake = flow.BoolParam(True)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, settings):
        self.shots_start_frame.set(settings.shots_start_frame.get())
        self.bake_start_frame.set(settings.bake_start_frame.get())
        self.simulation_preroll.set(settings.simulation_preroll.get())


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
        #if self.running.get():
            #self.message.set("Synchronizing is currently running")
           # return [self.CANCEL]
        return super(SyncFilmsFromProdTracker, self).get_buttons()

    def synchronize(self, prod_tracker_shots):
        """ Take all the shots of the production tracker and synchronize all the project with a specific sequences nomenclature
        Todo: /Wip\ It will consider the parameter send by the user Update_Montage, Update_Castings
        :param (list of dict) prod_tracker_shots: Prod tracker list of dict of all the shots
        :return:
        """
        import time
        import threading
        from smks_studio.utils.time import str_timecode, frames_to_timecode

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
                sequence_already_exists = [sequence.name().title() for sequence in sequences.mapped_items()]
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

            if is_missing or not self.only_missing.get():
                """ 
                Todo: Update montage & castings
                if self.update_montage.get():
                    pass
                     if shot.get('data'):
                    data = shot.get('data', dict())
                    frames = data.get('frames')
                    if frames:
                        frames = int(frames)
                        shot['nb_frames'] = frames
                        timecode = frames_to_timecode(frames, self._shots.get_settings().image.frame_rate.get(),
                                                      milliseconds=False)
                        timecode = "%smin %ss %sf" % (timecode[1], timecode[2], timecode[3])
                        prod_tracker.update_shot_metadata(shot, duration=timecode)
                    if self.update_montage.get():
                    data = shot["data"]
                    if data:
                        frame_in, frame_out = data.get("frame_in"), data.get("frame_out")
                        if frame_in is not None:
                            shot_object.montage.first.set(frame_in)
                        if frame_out is not None:
                            shot_object.montage.last.set(frame_out)
                            
                            
                if self.update_castings.get():
                    pass
                    if update_castings:
                        shot_object.update_casting_from_prod_tracker()
                        
                """
                if self.update_tasks_status.get():  # Update of tasks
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

    def set_settings(self, settings):
        super(FilmSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)
        self.lighting_render.set_settings(settings.lighting_render)
        self.compo_render.set_settings(settings.compo_render)

    def as_dict(self):
        result_dict = super(FilmSettings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        result_dict.update(self.lighting_render.as_dict())
        result_dict.update(self.compo_render.as_dict())
        return result_dict


class Film(SmksObject, FolderMixin):

    ICON = 'sequence'
    FOLDER = ''
    project = flow.Parent(2)

    sequences = flow.Child(Sequences).ui(expanded=True, default_height=300)
    settings = flow.Child(FilmSettings)

    _prod_tracker_id = flow.Param()  # Not implemented in Kitsu yet but can be useful for another prod tracker

    def path_dirname(self):
        return os.path.join(super(Film, self).path_dirname(), self.FOLDER)

    def get_settings(self):
        return self.settings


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

    film_name = flow.Param('Frouti_Vegui_Saison_05')
    film_type = flow.Param(FilmTypeChoice.default_value(), FilmTypeChoice)

    global_settings = flow.Child(GlobalSettings)


    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
            if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
                raise Exception()
        except Exception:
            self.message.set("<font color='orange'><b>Please ask your lead before creating a film !</b></orange>")
            return [self.OK, self.CANCEL]
        return [self.CANCEL, self.OK]

    def run(self, button):

        if button == self.CANCEL:
            return

        if button == self.OK:
            film_name = self.film_name.get()
            film = self._films.add(film_name, self.film_type.get_type())
            self.message.set('Film %r created.' % film_name)
            self._films.touch()


class RemoveFilmAction(flow.Action):
    _films = flow.Parent()
    confirm = flow.Param('')

    def get_buttons(self):
        self.confirm.set('')
        self.message.set('Enter "Confirm" and click the film to remove.')
        return self._films.mapped_names()

    def run(self, button):
        if self.confirm.get() != 'Confirm':
            self.message.set('Enter "Confirm" and click the film to remove.'
            '<font color=red> Enter "Confirm" !</font>')
            return self.get_result(close=False)

        self._films.remove(button)
        self._films.touch()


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


class Films(SmksMap, FolderMixin):

    ICON = 'sequence'
    FOLDER = 'FILMS'
    project = flow.Parent()

    create_film = flow.Child(CreateFilmAction)
    change_film_type = flow.Child(ChangeFilmTypeAction)
    remove_film = flow.Child(RemoveFilmAction)

    _sync_films_from_prod_tracker = flow.Child(SyncFilmsFromProdTracker)

    @classmethod
    def mapped_type(cls):
        return Film

    def columns(self):
        return ['Name']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return

        film_departments = (UserDepartments.ANIM, UserDepartments.LIGHTING, UserDepartments.FX)
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in film_departments)

    def path_basename(self):
        return super(Films, self).path_basename().upper()