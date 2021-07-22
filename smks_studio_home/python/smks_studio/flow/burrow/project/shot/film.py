"""
TODO: This file is globally a copy past from organ so it can contain some error
"""
import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction

from smks_studio.flow.common.file.path import FolderMixin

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

    project = flow.Parent(2)

    sequences = flow.Child(Sequences).ui(expanded=True, default_height=300)
    settings = flow.Child(FilmSettings)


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

    project = flow.Parent()

    create_film = flow.Child(CreateFilmAction)
    change_film_type = flow.Child(ChangeFilmTypeAction)
    remove_film = flow.Child(RemoveFilmAction)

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

