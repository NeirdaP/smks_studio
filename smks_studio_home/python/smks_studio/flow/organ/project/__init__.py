"""
OrganProject

.. codeauthor:: Damien Dee Coureau <https://gitlab.com/dee909>

"""

# lib imports
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.file.reversion_file import ReversionSystem
from smks_studio.flow.common.file.versa_file import VersaSystem

from .prod.refs import Refs
from .prod.prod import Prods
from .bank import Banks
from .edith import Edith
from .film import Films
from .film.batch import BatchesMap
from .settings import Settings
from .admin import Admin
from .proj_vraks import ProjVraks
from .launchers import Launchers
# smks_studio.flow.organ imports
from ..muster import Muster

# icons

class User(SmksObject):
    pass


class AddPeopleConnectAction(flow.ConnectAction):
    _team = flow.Parent()

    def accept_label(self, objects, urls):
        from smks_studio.flow.common import user
        project = self._team.root().project()

        dropable_objects = []
        for o in objects:
            if isinstance(o, user.User):
                if not o.is_assigned_to(project):
                    dropable_objects.append(o)
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), project.name())

    def run(self, objects, urls):
        from smks_studio.flow.common import user

        for o in objects:
            if isinstance(o, user.User):
                o.add_project(self._team.root().project())
        self._team.touch()


class Team(flow.DynamicMap):

    ICON = ('icons.gui', 'group-profile-users')

    _add_people_action = flow.Child(AddPeopleConnectAction)

    def __init__(self, parent, name):
        super(Team, self).__init__(parent, name)
        self.references = dict()

    @classmethod
    def mapped_type(cls):
        return User

    def ref_of(self):
        return self._mng.parent

    def ref_source(self, ref):
        return ref._mng.parent

    def mapped_names(self, page_num=0, page_size=None):
        ref_of = self.ref_of()
        oids = ref_of._mng.refs()
        error = False
        self.references = dict()
        for oid in list(oids):
            try:
                source_object = self.root().session().get_actor('Flow').get_object(oid)
            except (flow.MappedNameError, flow.MissingChildError):
                oids.remove(oid)
                error = True
            else:
                self.references[oid] = source_object._mng.parent._mng.parent
        if error:
            ref_of._mng.value_store.set(ref_of.oid() + '.refs', oids)
        return self.references.keys()

    def get_mapped(self, name):
        if not self.has_mapped_name(name):
            raise flow.MappedNameError(self.oid(), name)
        return self.references[name]

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)


class OrganProject(SmksProject):
    """
    This Project describe three main step of the production: Creation of Assets/Actor, Creation of Shots and Editing
    """

    open = flow.Child(Launchers).ui(hidden=True)

    vraks = flow.Child(ProjVraks)
    preprods = flow.Child(Refs).ui(columns_width=(30, 70), auto_fit=False)
    prods = flow.Child(Prods).ui(columns_width=(30, 70), auto_fit=False)

    banks = flow.Child(Banks).ui(columns_width=(30,70), auto_fit=False, expanded=True)
    films = flow.Child(Films).ui(sort_by="Name").ui(expanded=True)

    edith = flow.Child(Edith)
    batches_map = flow.Child(BatchesMap)
    team = flow.Child(Team)

    with flow.group('Tech'):
        muster = flow.Child(Muster)
        admin = flow.Child(Admin)

        _reversion_system = flow.Child(ReversionSystem)
        _versa_system = flow.Child(VersaSystem)

    def __init__(self, parent, name):
        super(OrganProject, self).__init__(parent, name)
        self._versa_system.set_server_address('192.168.1.189', 10042)

    def versioning_system(self):
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self._versa_system
        return self._reversion_system

    def get_launcher_actions_oid(self):
        oid = self.open.oid()
        return ["%s/%s" % (oid, child[0]) for child in self.root().session().cmds.Flow.ls(self.open.oid())[0]
                if child and child[2]]

    def path_basename(self):
        return 'WORK'

    def get_system_path(self):
        return os.path.join(self.path_dirname(), 'SYSTEM')
    
    def get_tools_path(self):
        return os.path.join(self.get_system_path(), 'TOOLS')

    def get_nuke_project_tools_path(self):
        return os.path.join(self.get_tools_path(), 'NUKE')
    
    def get_away_path(self):
        return os.path.join(self.path_dirname(), 'AWAY')
    
    def get_refs_path(self):
        return os.path.join(self.path_dirname(), 'REFS')
    
    def get_prod_path(self):
        return os.path.join(self.path_dirname(), 'PROD')

    def get_maya_project_path(self):
        return os.path.join(self.get_away_path(), 'MayaProjects')

    def get_user_away_path(self):
        return os.path.join(self.get_away_path(), 'Users', os.environ['USERNAME'])

    def get_default_settings(self):
        return self.banks.create_bank

    def get_default_maya_settings_dict(self):
        settings = self.get_default_settings()
        settings_dict = settings.image.as_dict()
        settings_dict.update(settings.maya.as_dict())
        return settings_dict
    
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
