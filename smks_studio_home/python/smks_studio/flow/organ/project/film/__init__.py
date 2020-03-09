"""
The Film Module list all steps of a shot which are mainly Animation, Lighting and Compo
"""

# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap

# smks_studio.flow.organ imports
from ..settings import ImageSettings, MayaSettings, LightingRenderSettings, CompoRenderSettings, Settings

from ..bank import FilmBank
from ...file.path import FolderMixin
from .shared_vrak import SharedVraks
from .sequence import Sequences, PrintSequences
from .batch import Deliveries

from ...file.browsing.browser import BABImageType, BABBlender

from ...utils.flow_utils import SyncWithDiskAction


class CreateEditCutAction(flow.Action):

    _film = flow.Parent()

    cut_name = flow.Param('Delivery')

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.message.set('Enter The Cut name and click "Create".')
        return ['Create']
        
    def run(self, button):
        cut_name = str(self.cut_name.get())  # cannot use unicode in **kwargs :/
        edit = self._film.project.edith.get_or_create_edit(self._film.name())
        edit.cuts.add(cut_name)
        edit.cuts.touch()
        self.message.set('Cut %r created.' % (cut_name,))


class FilmBABBlender(BABBlender):

    _film = flow.Parent()
    images = flow.Param(BABImageType.default(), BABImageType)

    def _get_shots_images(self, sequence, shot_folder_getter):
        import os
        bab_shots = []
        for shot in sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            images_path = shot_folder_getter(shot)
            if os.path.exists(images_path):
                bab_shots.append((shot_index, shot.montage.first.get(), shot.montage.last.get(), images_path, shot.name()))
        return [x[1:] for x in sorted(bab_shots, key=lambda x: x[0])]

    def get_settings(self):
        return self._film.get_settings().image.as_dict()

    def get_images(self, argv):
        images_type = None
        if argv:
            images_type = argv[0]
        if images_type != self.images.ALL:
            shot_folders = [(images_type, self.images.folder_getter(images_type))]
        else:
            shot_folders = self.images.all_folder_getters()

        for sequence in self._film.sequences.mapped_items():
            layout = sequence.layout
            yield layout.blast.folder.get_valid_dirname(), layout.montage.first.get(), layout.montage.last.get(), \
                  "Layout", layout.montage.first.get()
            for bab_type, shot_folder_getter in shot_folders:
                for start, end, path, name in self._get_shots_images(sequence, shot_folder_getter):
                    yield path, start, end, "%s %s" % (bab_type, name), start

    def _get_edited_object(self):
        return self._film

    def _get_blender_arguments(self, button):
        return [self.images.get()]


class Film(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films"
    
    ICON = 'sequence'

    project = flow.Parent(2)
    
    bank = flow.Child(FilmBank)
    shared_vrak = flow.Child(SharedVraks)
    sequences = flow.Child(Sequences)
    create_edit_cut = flow.Child(CreateEditCutAction).ui("Create Edit Cut From Film")
    settings = flow.Child(Settings)
    batches = flow.Child(Deliveries)
    open_blender_bab = flow.Child(FilmBABBlender)

    def get_settings(self):
        return self.settings


class PrintFilm(Film):
    sequences = flow.Child(PrintSequences)


class FilmTypeChoice(flow.values.ChoiceValue):

    DEFAULT, PRINT = "Normal", "Print"
    CHOICES = {
        DEFAULT: Film,
        PRINT: PrintFilm
    }

    @classmethod
    def default_value(cls):
        return cls.DEFAULT

    def choices(self):
        return self.CHOICES.keys()

    def get_type(self):
        return self.CHOICES[self.get()]


class CreatePrintAction(flow.Action):
    _create_film = flow.Parent()

    CANCEL, OK_FILM, OK_PRINT = 'Cancel', 'No, Create Film', 'Yes, Create Print'

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.message.set('Do you want to create a Film for making <b>prints</b> ?')
        return [self.CANCEL, self.OK_FILM, self.OK_PRINT]

    def run(self, button):
        if button == self.CANCEL:
            return
        if button == self.OK_PRINT:
            film_name = str(self._create_film.film_name.get())  # cannot use unicode in **kwargs :/

            film = self._create_film._films.add(film_name, PrintFilm)
            film.settings.set_settings(self._create_film)
            self.message.set('Print %r created.' % (film_name,))
            self._create_film._films.touch()
        else:
            return self._create_film.run(button)


class CreateFilmAction(flow.Action):

    _films = flow.Parent()

    film_type = flow.Param(FilmTypeChoice.default_value(), FilmTypeChoice)
    film_name = flow.Param('Film01')
    image = flow.Child(ImageSettings).ui(label="Image Settings")
    lighting_render = flow.Child(LightingRenderSettings).ui(label="Lighting Settings")
    compo_render = flow.Child(CompoRenderSettings).ui(label="Compo Settings")
    maya = flow.Child(MayaSettings).ui(label="Maya Settings")

    _create_print = flow.Child(CreatePrintAction)

    CANCEL, OK = 'Cancel', 'Create'

    def allow_context(self, context):
        return True

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a film !</b></orange>")
        return [self.CANCEL, self.OK]
        
    def run(self, button):
        if button == self.CANCEL:
            return

        film_name = str(self.film_name.get())  # cannot use unicode in **kwargs :/
        if self.film_type.get() != FilmTypeChoice.PRINT and \
                "Print" in film_name and button not in (CreatePrintAction.OK_FILM, CreatePrintAction.OK_PRINT):
            return self.get_result(next_action=self._create_print.oid())
        film = self._films.add(film_name, self.film_type.get_type())
        film.settings.set_settings(self)
        self.message.set('Film %r created.' % film_name)
        self._films.touch()




class FilmChoice(flow.values.ChoiceValue):

    _films = flow.Parent(2)

    def choices(self):
        names = self._films.mapped_names()
        if not self.get():
            self.set_default_value(names[0])
        return self._films.mapped_names()


class ChangeFilmTypeAction(flow.Action):
    _films = flow.Parent()

    film = flow.Param(None, FilmChoice)
    film_type = flow.Param(FilmTypeChoice.default_value(), FilmTypeChoice)
    CANCEL, OK = 'Cancel', 'Change'

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.message.set('Change type of:')
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.film_type.get_type() != self._films.get_mapped_type(self.film.get()):
            self._films.change_type(self.film.get(), self.film_type.get_type())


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


class Films(SmksMap, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films"

    ICON = 'sequence'

    project = flow.Parent()

    create_film = flow.Child(CreateFilmAction)
    change_film_type = flow.Child(ChangeFilmTypeAction)
    _remove_film = flow.Child(RemoveFilmAction)

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Film
    
    def add(self, name, object_type=None):
        film = super(Films, self).add(name, object_type)
        return film

    def change_type(self, mapped_name, object_type):
        if not self._mapped_types.has_key(mapped_name):
            raise ValueError("Cannot find %r in %r" % (mapped_name, self.oid()))
        try:
            self._mng.destroy_child(mapped_name)
        except flow.MissingChildError:
            pass
        qualified_type_name = self._mng.get_qualified_type_name(object_type)
        self._mapped_types.set_key(mapped_name, qualified_type_name)

    def get_mapped_type(self, mapped_name):
        return self._mapped_types.get_key(mapped_name)

    def columns(self):
        return ['Name']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.path()
        folders = [
            name for name in
            os.listdir(path)
            if os.path.isdir(path+'/'+name)
        ]
        for name in folders:
            if name not in self.mapped_names():
                logger('Adding Film', name)
                self.create_film.film_name.set(name)
                self.create_film.run(None)
            else:
                logger(' skipping creation of', name, '(already exists)')
            if recursive:
                film = self.get_mapped(name)
                film.bank._sync_with_disk(logger, recursive)
                film.sequences._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))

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
