import os

from smks_studio.flow.organ.project import OrganProject
import kabaret.flow as flow

import smks_studio.flow.organ.project.bank as bank_module

import smks_studio.flow.organ.project.film as film_module
import smks_studio.flow.organ.project.film.shot as shot_module
import smks_studio.flow.organ.project.film.sequence as seq_module
import smks_studio.flow.organ.project.film.anim as anim_module

from smks_studio.flow.organ.file.browsing.browser import FolderBrowser


from .batch import Batches

class OnValidateParams(anim_module.OnValidateParams):
    do_bake = flow.Param(False).ui(editable=False, editor="bool")

    def __init__(self, parent, name):
        super(OnValidateParams, self).__init__(parent, name)
        self.do_bake.set(False)

class PatchedAnim(anim_module.Anim):
    on_validate_options = flow.Child(OnValidateParams).ui(hidden=True)


class Shot(shot_module.Shot):

    anim = flow.Child(PatchedAnim)
    fx = shot_module.Shot.fx
    bake = shot_module.Shot.bake.ui(hidden=True)
    lighting = shot_module.Shot.lighting.ui(hidden=True)
    comp = shot_module.Shot.comp.ui(hidden=True)
    polish = shot_module.Shot.polish.ui(hidden=True)


class Shots(shot_module.Shots):

    @classmethod
    def mapped_type(cls):
        return Shot
    
    def add(self, shot_name, object_type=Shot):
        return super(Shots, self).add(shot_name, object_type)


class Sequence(seq_module.Sequence):

    shots = flow.Child(Shots)
    source_files = flow.Child(FolderBrowser)


class Sequences(seq_module.Sequences):

    def mapped_type(self):
        return Sequence
    
    def add(self, seq_name, object_type=Sequence):
        return super(Sequences, self).add(seq_name, object_type)


class FilmBatches(Batches):

    _film = flow.Parent()

    def accept_object(self, o):
        return isinstance(o, shot_module.Shot)

    def get_settings(self):
        return self._film.get_settings()


class Film(film_module.Film):

    bank = film_module.Film.bank.ui(hidden=True)
    batches = flow.Child(FilmBatches)
    sequences = flow.Child(Sequences)


class Films(film_module.Films):

    @classmethod
    def mapped_type(cls):
        return Film


class BankBatches(Batches):
    pass
    # def accept_object(self, o):
    #     return isinstance(o, bank_module.Asset)



class Bank(bank_module.Bank):

    batches = flow.Child(BankBatches)


class Banks(bank_module.Banks):

    @classmethod
    def mapped_type(cls):
        return Bank


class EntorganProject(OrganProject):

    banks = flow.Child(Banks)
    films = flow.Child(Films)
    edith = OrganProject.edith

    admin = OrganProject.admin
    vraks = OrganProject.vraks.ui(hidden=True)
    muster= OrganProject.muster.ui(hidden=True)

    def __init__(self, *args, **kwargs):
        super(EntorganProject, self).__init__(*args, **kwargs)
