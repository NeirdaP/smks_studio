# import lib

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.vrak import VrakStage


class GenericExtraVrak(VrakStage):

    pass

class FilmVrak(GenericExtraVrak):

    shared_vraks = flow.Parent()
    film = flow.Parent(2)

class ExtraVrak(GenericExtraVrak):

    shared_vraks = flow.Parent(2)
    film = flow.Parent(3)

class CreateExtraVrakAction(flow.Action):

    _stages = flow.Parent()

    extra_stage_name = flow.Param('FilmTweak')

    def __init__(self, *args, **kwargs):
        super(CreateExtraVrakAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        self.message.set('Please enter the name of the extra vrak stage.')
        return ['Create Exta Vrak Stage']

    def run(self, button):
        name = self.extra_stage_name.get()
        if '_' in name or ' ' in name:
            self.message.set('Invalid character in stage name (Only letters and numbers).')
            return self.get_result(close=False)

        self._stages.do_create_stage(name)
        self._stages.touch()

class ExtraVrakStages(flow.Map, FolderMixin):

    create_stage = flow.Child(CreateExtraVrakAction)  # type: CreateExtraVrakAction

    @classmethod
    def mapped_type(cls):
        return ExtraVrak

    def do_create_stage(self, name):
        name = str(name) # cant unicode in kwargs...
        stage = self.add(name)
        self.touch() #TODO: this should occur automaticaly!!! >:/
        return stage

class SharedVraks(SmksObject, FolderMixin):

    ICON = 'vrak'

    film_vrak = flow.Child(FilmVrak)  # type: FilmVrak

    extra = flow.Child(ExtraVrakStages).ui(sort_by="name")

    def get_all_stage_paths(self):
        return [self.film_vrak.filename.get()] + [
            self.extra.get_mapped(_name).filename.get()
            for _name in self.extra.mapped_names()
        ]
