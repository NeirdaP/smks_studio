import os

from smks_studio.flow.organ.project import OrganProject
import kabaret.flow as flow

import smks_studio.flow.organ.project.film as film_module
import smks_studio.flow.organ.project.film.shot as shot_module
import smks_studio.flow.organ.project.film.sequence as seq_module

from .batch import Batches

seq_module.OriginalSequence = seq_module.Sequence


class Shot(shot_module.Shot):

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


class Sequence(seq_module.OriginalSequence):

    shots = flow.Child(Shots)


class Film(film_module.Film):

    bank = film_module.Film.bank.ui(hidden=True)
    export = flow.Child(Batches)


class Films(film_module.Films):

    @classmethod
    def mapped_type(cls):
        return Film


class EntorganProject(OrganProject):
    films = flow.Child(Films)
    settings = OrganProject.settings
    admin = OrganProject.admin
    vraks = OrganProject.vraks.ui(hidden=True)
    edith = OrganProject.edith.ui(hidden=True)
    muster= OrganProject.muster.ui(hidden=True)

    def __init__(self, *args, **kwargs):
        super(EntorganProject, self).__init__(*args, **kwargs)
        seq_module.Sequence = Sequence
        film_module.Film = Film