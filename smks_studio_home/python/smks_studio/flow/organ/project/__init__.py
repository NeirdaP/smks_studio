"""
OrganProject

.. codeauthor:: Damien Dee Coureau <https://gitlab.com/dee909>

"""

# lib imports
import logging
import os

import kabaret.flow as flow

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.file.reversion_file import ReversionSystem
from smks_studio.flow.common.file.versa_file import VersaSystem
from smks_studio.flow.common.file.nuke import NukeTemplates
from smks_studio.flow.common.jobs.batch import BatchesMap


from .prod.refs import Refs
from .prod.prod import Prods
from .bank import Banks
from .edith import Edith
from .film import Films
from .settings import Settings
from .admin import Admin
from .proj_vraks import ProjVraks
from .launchers import Launchers
# smks_studio.flow.organ imports
from smks_studio.flow.common.dispatcher.muster import Muster

# icons


class OrganProject(SmksProject):
    """
    This Project describe three main step of the production: Creation of Assets/Actor, Creation of Shots and Editing
    """

    open = flow.Child(Launchers).ui(hidden=True)  # type: Launchers

    with flow.group('Common Ressources'):

        vraks = flow.Child(ProjVraks)
        nuke_templates = flow.Child(NukeTemplates)

    preprods = flow.Child(Refs).ui(columns_width=(30, 70), auto_fit=False, hidden=True)  # type: Refs
    prods = flow.Child(Prods).ui(columns_width=(30, 70), auto_fit=False, hidden=True)

    banks = flow.Child(Banks).ui(columns_width=(30, 70), auto_fit=False, expanded=True)  # type: Banks
    films = flow.Child(Films).ui(sort_by="Name").ui(expanded=True)  # type: Films

    edith = flow.Child(Edith)  # type: Edith
    batches_map = flow.Child(BatchesMap)

    with flow.group('Tech'):
        muster = flow.Child(Muster)  # type: Muster
        admin = flow.Child(Admin)  # type: Admin

        _reversion_system = flow.Child(ReversionSystem)
        _versa_system = flow.Child(VersaSystem)

    def __init__(self, parent, name):
        import smks_studio.flow.organ.project.film as film

        # TODO: this piece of code is for removing old film.casting.pyc
        # remove it when you're sure it does not exist anymore
        old_casting_path = os.path.join(os.path.dirname(film.__file__), "casting.pyc")
        if os.path.exists(old_casting_path):
            os.remove(old_casting_path)

        super(OrganProject, self).__init__(parent, name)
        self._prod_tracker_attempt = 0

    def get_work_path(self):
        return os.path.join(self.path_dirname(), 'WORK')

    def versioning_system(self):
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self._versa_system
        return self._reversion_system

    def get_launcher_actions_oid(self):
        oid = self.open.oid()
        return ["%s/%s" % (oid, child[1]) for child in self.root().session().cmds.Flow.ls(self.open.oid())[0]
                if child and child[3]]

    def get_maya_project_path(self):
        return os.path.join(self.get_away_path(), 'MayaProjects')

    def get_user_away_path(self):
        return os.path.join(self.get_away_path(), 'Users', os.environ['USERNAME'])

    def production_tracker_client(self, auto_connect=True):
        production_tracker = self.admin.production_tracker.system
        if production_tracker.get() == production_tracker.AQUARIUM:
            client = self.admin.production_tracker.aquarium
        else:
            client = self.admin.production_tracker.kitsu
        if self._prod_tracker_attempt < 2 and auto_connect and not client.is_connected():
            try:
                client.connect()
            except Exception:
                self._prod_tracker_attempt += 1
                logging.getLogger('kabaret.smks_studio').warning("Cannot connect Prod Tracker Client")
        return client

    def dispatcher(self):
        return self.muster

    def get_settings(self):
        default_bank = self.banks.get_default_bank()
        if default_bank:
            return default_bank.settings
        return self.get_default_settings()

    def get_default_settings(self):
        return self.banks.create_bank

    def get_default_maya_settings_dict(self):
        settings = self.get_default_settings()
        settings_dict = settings.image.as_dict()
        settings_dict.update(settings.maya.as_dict())
        return settings_dict

    def get_default_bank(self):
        return self.banks.get_default_bank()

    def get_repo_path(self, abs_work_path):
        '''
        return the repo_root, in_repo_path for the given absolute work path.
        '''
        work_path = self.get_work_path()
        if not abs_work_path.startswith(work_path):
            raise ValueError('Cannot get repo path for path outside WORK: %r (WORK=%r)' % (abs_work_path, work_path))
        
        in_repo_path = abs_work_path[len(work_path)+1:]
        repo_root_path = self.admin.reversion.get_repo_path(linux=False)
        return repo_root_path, in_repo_path

    def object_from_path(self, path):
        repo_path = os.path.realpath(self.admin.reversion.get_repo_path(linux=False))
        path = path.replace(repo_path, self.path())
        basename = os.path.basename(path)
        if '=' in basename:
            basename = basename.split('=', 1)[-1]
            path = os.path.join(os.path.dirname(path), basename)
        return super(OrganProject, self).object_from_path(path)

    def unit_test(self):
        from smks_studio.flow.organ.project.bank import CreatePropAction

        self.banks.create_bank.bank_name.set("BankTest")
        self.banks.create_bank.run('')
        bank = self.banks.get_mapped("BankTest")
        bank.assets.create_asset.type.set(CreatePropAction.ASSET_TYPE.__name__)
        bank.assets.create_asset.asset_name.set("AssetTest")
        bank.assets.create_asset.run('')
        asset = bank.assets.get_mapped("AssetTest")
        asset.unit_test()

        self.films.create_film.film_name.set("FilmTest")
        self.films.create_film.run('')
        film = self.films.get_mapped("FilmTest")

        film.sequences.create_sequence.sequence_name.set("SequenceTest")
        film.sequences.create_sequence.run('')
        sequence = film.sequences.get_mapped("SequenceTest")

        sequence.shots.create_shot.run('')
        shot = sequence.shots.mapped_items(page_size=1)[0]
        shot.unit_test()
