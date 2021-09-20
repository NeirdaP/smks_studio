"""
EggoProject

.. codeauthor:: Damien Dee Coureau <https://gitlab.com/dee909>

"""

# lib imports
import os

import kabaret.flow as flow

from smks_kabaret.values.user_value import CustomizableParam, CustomizableValue

from smks_kabaret.flow import SmksObject
from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.file.reversion_file import ReversionSystem
from smks_studio.flow.common.file.versa_file import VersaSystem
from smks_studio.flow.common.jobs.batch import BatchesMap
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.substance import SubstanceProject

# from .prod.refs import Refs
# from .prod.prod import Prods
from .asset import Assets

from .settings import Settings
from .admin import Admin

from .launchers import Launchers
# smks_studio.flow.eggo imports

# icons


class SupValue(CustomizableValue):

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)


class CommonResources(SmksObject, FolderMixin):
    ICON = 'bank'

    surfacing_base_file = flow.Child(SubstanceProject)

    def path_basename(self):
        return super(CommonResources, self).path_basename().upper()


class EggoProject(SmksProject):
    """
    This Project describe three main step of the production: Creation of Assets/Actor, Creation of Shots and Editing
    """

    open = flow.Child(Launchers).ui(hidden=True)

    assets = flow.Child(Assets).ui(
        show_filter=True, columns_width=(40, 20, 20), auto_fit=False, sort_by="Name", expanded=True
    )

    common_resources = flow.Child(CommonResources)
    batches_map = flow.Child(BatchesMap)

    with flow.group('Hook'):
        for_anim_script = CustomizableParam('', SupValue).ui(editor='path', mode='r', filters='*.py;')
        for_anim_script_override = CustomizableParam('', SupValue).ui(editor='path', mode='r', filters='*.py;')

    with flow.group('Tech'):
        # muster = flow.Child(Muster)
        admin = flow.Child(Admin)

        _reversion_system = flow.Child(ReversionSystem)
        _versa_system = flow.Child(VersaSystem)

    def __init__(self, parent, name):
        super(EggoProject, self).__init__(parent, name)

    def versioning_system(self):
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self._versa_system
        return self._reversion_system

    def get_launcher_actions_oid(self):
        oid = self.open.oid()
        return ["%s/%s" % (oid, child[1]) for child in self.root().session().cmds.Flow.ls(self.open.oid())[0]
                if child and child[3]]

    def get_settings(self):
        return self.admin.get_settings()

    def get_maya_project_path(self):
        return os.path.join(self.get_away_path(), 'MayaProjects')

    def get_user_away_path(self):
        return os.path.join(self.get_away_path(), 'Users', os.environ['USERNAME'])

    def get_repo_path(self, abs_work_path):
        """
        Return the repo_root, in_repo_path for the given absolute work path.
        """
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
        return super(EggoProject, self).object_from_path(path)

    def unit_test(self):
        from smks_studio.flow.eggo.project.asset import CreatePropAction

        self.assets.create_asset.type.set(CreatePropAction.ASSET_TYPE.__name__)
        self.assets.create_asset.asset_name.set("AssetTest")
        self.assets.create_asset.run('')
        asset = self.assets.get_mapped("AssetTest")
        asset.unit_test()

    def get_for_anim_script(self):
        import os
        override = self.for_anim_script_override.get()
        if override and os.path.isfile(override):
            return self.for_anim_script_override.get()
        return self.for_anim_script.get()

    def get_default_bank(self):
        return self.assets
