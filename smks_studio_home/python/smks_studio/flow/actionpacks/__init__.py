"""
Flow derived from Organ for Houf Action Packs
"""

import os

from ..organ.project import OrganProject
from ..organ.file.path import FolderMixin
from ..organ.project.bank import Banks

import kabaret.flow as flow

from .actions_pack import ActionsPacks


class ActionPacksProject(flow.Object, FolderMixin):
    """
    Action Packs Project
    """

    open = OrganProject.open

    actions_packs = flow.Child(ActionsPacks)

    store = flow.Param(r'P:\KABARET_PROJECTS').ui(editable=False, hidden=True)
    admin = OrganProject.admin
    muster = OrganProject.muster

    _banks = flow.Child(Banks) # for default settings :/

    def path_dirname(self):
        return os.path.join(self.store.get(), self.name())

    def path_basename(self):
        return 'WORK'

    def get_project_path(self):
        return self.path()

    def get_work_path(self):
        return self.path()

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
        # Added bc maya complained it does not exists:
        path = os.path.join(self.get_away_path(), 'MayaProjects')
        if not os.path.exists(path):
            os.makedirs(path)
        return path.replace('\\', '/')

    def get_user_away_path(self):
        return os.path.join(
            self.get_away_path(),
            'Users',
            os.environ['USERNAME']
        ).replace('\\', '/')

    def get_default_settings(self):
        return self._banks.create_bank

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

        in_repo_path = abs_work_path[len(work_path):]
        repo_root_path = self.admin.reversion.get_repo_path(linux=False)
        return repo_root_path, in_repo_path
