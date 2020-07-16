"""
OrganProject
"""
# lib imports
import os
import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksDocumented
from smks_kabaret.values import UserValue

from .prod.refs import Refs
from .prod.prod import Prods
from .bank import Banks
from .edith import Edith
from .film import Films
from .film.batch import BatchesMap
from .settings import Settings
from .admin import Admin
from .monkey_patch import MonkeyPatch
from .proj_vraks import ProjVraks
from .launchers import Launchers
# smks_studio.flow.organ imports
from ..file.path import FolderMixin
from ..file.browsing.browser import Browser
from ..muster import Muster
from .environment_manager import EnvironmentManager

from smks_studio.flow.supalib.browser import LibraryView, OpenLibraryBrowserAction

# icons
from smks_studio.resources import status as _, flow as __, gui as ___


class SetPathAction(flow.Action):

    _parent = flow.Parent()
    path = flow.SessionParam('').ui(editor='path')

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def run(self, button):
        self._parent.path.set(self.path.get())
        self._parent.touch()


class CustomBrowser(Browser):

    path = flow.Param('')
    set_path = flow.Child(SetPathAction)

    def get_root_path(self):
        return self.path.get()


class User(SmksObject):
    pass


class AddAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, (Asset, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
        for o in objects:
            asset = None
            cast_id = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, CastingItem):
                    asset = o.asset.get()
                    cast_id = o.cast_id.get()
                elif isinstance(o, Asset):
                    asset = o
                if asset:
                    self._casting.add_asset(asset, cast_id=cast_id)
        self._casting.touch()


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


class Supalib(SmksObject):
    ICON = 'supalib'

    open_library = flow.Child(OpenLibraryBrowserAction)
    library = flow.Child(LibraryView).ui(hidden=True)

    def get_library(self):
        return self.library.get_library()


class OrganProject(SmksObject, FolderMixin):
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
    store = flow.Param(r'P:\KABARET_PROJECTS').ui(editable=False, hidden=True)
    local_store = flow.Param(None, UserValue).ui(hidden=True)

    muster = flow.Child(Muster)

    admin = flow.Child(Admin)
    environments = flow.Child(EnvironmentManager)
    team = flow.Child(Team)

    monkey_patch = flow.Child(MonkeyPatch)

    supalib = flow.Child(Supalib)
    custom_browser = flow.Child(CustomBrowser).ui(hidden=True)

    def __init__(self, *args, **kwargs):
        super(OrganProject, self).__init__(*args, **kwargs)
        # self.admin.project_monkey_patch.apply()

        # For project access restriction, we use the filesystem permissions:
        # If the user can't read the project folder, we raise an exception...
        # if os.path.isdir(self.path_dirname()):
        #     try:
        #         os.listdir(self.path_dirname())
        #     except:
        #         raise RuntimeError('Access not allowed to project %r' % self.name())
        # if not self.local_store.get() and self.local_store.get() is not None:
        #     self.local_store.set(None)
        # self.local_store.set_default_value(os.path.join(os.path.expanduser("~"), "K", self.name() + "Work"))

    def compute_child_value(self, child_value):
        if child_value is self.thumbnail:
            project = self.root().session().cmds.Flow.get_project(self.name())
            self.thumbnail.set(project['settings'].get('thumbnail'))
        else:
            super(OrganProject, self).compute_child_value(child_value)

    def get_object_monkey_patch(self, object):
        override = self.monkey_patch.overrides.get_override(object.__class__)
        if override:
            return override.code.get()
        return ''

    def set_object_monkey_patch(self, object, code):
        override = self.monkey_patch.overrides.get_override(object.__class__)
        if not override:
            override = self.monkey_patch.overrides.add_override(object.__class__)
        override.code.set(code)

    def get_library(self):
        return self.supalib.library.get_library()

    def get_launcher_oid(self):
        return self.open.oid()

    def path_dirname(self):
        store_path = os.path.join(self.store.get(), self.name())
        if os.path.exists(store_path):
            return store_path
        try:
            os.makedirs(store_path)
        except:
            pass
        else:
            return store_path
        default_path = os.path.expanduser('~/Documents')
        logging.getLogger('kabaret.smks_studio.organ')\
            .error("Cannot find %r ! %r will be used instead" % (store_path, default_path))
        return default_path

    def path_basename(self):
        return 'WORK'
    
    def get_project_path(self):
        return self.path()
    
    def get_work_path(self):
        return self.path()

    def local_path(self):
        return self.local_store.get() or os.path.join(os.path.expanduser("~"), "K", self.name() + "Work")

    def local_trash_path(self):
        trash_path = os.path.join(self.local_path(), '.trash')
        try:
            os.makedirs(trash_path)
        except OSError:
            pass
        return trash_path
    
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

    def get_environment(self, env_name):
        return self.environments.get_environment(env_name)
    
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
