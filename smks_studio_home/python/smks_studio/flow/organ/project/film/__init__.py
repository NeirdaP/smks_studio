# lib imports

import kabaret.flow2 as flow

# smks_studio.flow.organ imports
from ...objectslib.search import SearchGroup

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

class FilmSearchGroup(SearchGroup):
    
    _PRESETS = {
        'Assets_Statuses': dict(
            query_select='\n'.join((
                'name = this.name()',
                'mod = this.mod.status.get()',
                'setup = this.setup.status.get()',
                'hair = this.hair.status.get()',
                'shad_anim = this.shad_anim.status.get()',
                'shad_render = this.shad_render.status.get()',
                'usable = not this.usable.get() and "X" or ""',
                'comment = this.comment.get()',
            )),
            query_from='CastingItem',
            query_as='this.asset.get()',
            query_where='',
            query_sort_by='name',
        ),
        'Shot_Statuses': dict(
            query_select='\n'.join((
                'name = this.sequence.name()+"/"+this.name()',
                'status = this.status.get()',
                'anim = this.anim.status.get()',
                'bake = this.bake.status.get()',
                'lighting = this.bake.status.get()',
                'render = this.bake.status.get()',
                'comp = this.bake.status.get()',
            )),
            query_from='Shot',
            query_as='',
            query_where='',
            query_sort_by='name',
        ),
    }

class Film(flow.Object, FolderMixin):
    
    ICON = 'film'

    project = flow.Parent(2)
    
    bank = flow.Child(FilmBank)
    shared_vrak = flow.Child(SharedVraks)
    sequences = flow.Child(Sequences)
    create_edit_cut = flow.Child(CreateEditCutAction)
    
    search = flow.Child(FilmSearchGroup)
    
class CreateFilmAction(flow.Action):

    _films = flow.Parent()

    film_name = flow.Param()

    def get_buttons(self):
        self.message.set('Enter Film name and click "Create".')
        return ['Create']
        
    def run(self, button):
        film_name = str(self.film_name.get()) # cannot use unicode in **kwargs :/
        self._films.add(film_name)
        self.message.set('Film %r created.' % (film_name,))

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
