# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...muster.submit import MusterSubmitSettings, ImageSettingsGroup, \
    VrakSettingsGroup, VrakRenderEidsValue, \
    ExtensionValue, UpdateEidsFromVrakAction as _UpdateEidsFromVrakAction

from ..bank import FilmBank
from ...file.path import FolderMixin
from .shared_vrak import SharedVraks
from .sequence import Sequences

class CreateEditCutAction(flow.Action):

    _film = flow.Parent()

    cut_name = flow.Param('Delivery')

    def get_buttons(self):
        self.message.set('Enter The Cut name and click "Create".')
        return ['Create']
        
    def run(self, button):
        cut_name = str(self.cut_name.get()) # cannot use unicode in **kwargs :/
        edit = self._film.project.edith.get_or_create_edit(self._film.name())
        edit.cuts.add(cut_name)
        edit.cuts.touch()
        self.message.set('Cut %r created.' % (cut_name,))


class UpdateEidsFromVrakAction(_UpdateEidsFromVrakAction):

    _settings = flow.Parent()
    _film = flow.Parent(2)

    def get_eids_value(self):
        return self._settings.render_settings.vrak_render_eids

    def get_vrak_stage(self):
        return self._film.shared_vrak.film_vrak

class FilmSettings(MusterSubmitSettings):

    update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)

    extension = flow.Param('exr', ExtensionValue)
    render_settings = flow.Child(VrakSettingsGroup)
    image_settings = flow.Child(ImageSettingsGroup)

    def __init__(self, parent, name):
        super(FilmSettings, self).__init__(parent, name)
        if not self.render_settings:
            self.render_settings.vrak_render_eids.set(VrakRenderEidsValue.get_default())

    def reset(self):
        self.render_settings.reset()
        self.extension.reset()
        self.image_settings.reset()

    def as_dict(self):
        ret = dict({
            'sequence.extension': self.extension.resolved(),
        })
        ret.update(self.render_settings.as_dict('render'))
        ret.update(self.image_settings.as_dict('image'))
        return ret


class Film(flow.Object, FolderMixin):
    
    ICON = 'film'

    project = flow.Parent(2)
    
    bank = flow.Child(FilmBank)
    shared_vrak = flow.Child(SharedVraks)
    sequences = flow.Child(Sequences)
    settings = flow.Child(FilmSettings)
    create_edit_cut = flow.Child(CreateEditCutAction)

    def get_settings(self):
        return self.settings

    
class CreateFilmAction(flow.Action):

    _films = flow.Parent()

    film_name = flow.Param('Film01')

    def get_buttons(self):
        self.message.set('Enter Film name and click "Create".')
        return ['Create']
        
    def run(self, button):
        film_name = str(self.film_name.get()) # cannot use unicode in **kwargs :/
        self._films.add(film_name)
        self.message.set('Film %r created.' % (film_name,))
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
            self.message.set('<font color=red>Enter "Confirm" !</font>')
            return self.get_result(close=False)
        
        self._films.remove(button)
        self._films.force_touch()
        
class Films(flow.Map, FolderMixin):

    ICON = 'film'

    project = flow.Parent()

    create_film = flow.Child(CreateFilmAction)
    _remove_film = flow.Child(RemoveFilmAction)
    
    @classmethod
    def mapped_type(cls):
        return Film
    
    def add(self, name, object_type=Film):
        film = super(Films, self).add(name, object_type)
        return film

    def columns(self):
        return ['Name']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
