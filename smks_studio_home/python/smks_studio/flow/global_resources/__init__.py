import os.path

from kabaret import flow

from smks_studio.flow.burrow.project.admin import Admin
from smks_studio.flow.common.browsing.browser import Browser, FolderBrowser
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.global_resources.render_set import (
    BlenderRenderSetMap,
    MayaRenderSetMap,
)


class GlobalSourcesFolder(FolderBrowser):

    def path_dirname(self):
        return os.path.dirname(super(GlobalSourcesFolder, self).path_dirname())


class GlobalResourcesProject(SmksProject, FolderMixin):
    """
    Special project holding cross-projects resources (e.g. Render Sets)
    """

    NAME = "/GLOBAL_RESOURCES"
    sources = flow.Child(GlobalSourcesFolder)

    with flow.group("Render sets"):
        blender_render_sets = flow.Child(BlenderRenderSetMap).ui(hidden=True)
        maya_render_sets = flow.Child(MayaRenderSetMap)  # type: MayaRenderSetMap

    with flow.group("Tech"):
        admin = flow.Child(Admin)

    def production_tracker_client(self, auto_connect=False):
        return self.admin.production_tracker.kitsu

    def versioning_system(self):
        return self.admin.versioning_system.versa_system

    @classmethod
    def instance(cls, session):
        """
        :param session: Kabaret Session, you can get it with `self.root().session()`
        :rtype: GlobalResourcesProject
        """
        flow_actor = session.get_actor('Flow')
        return flow_actor.get_object(cls.NAME)

    def get_maya_render_sets(self):
        return self.maya_render_sets

    def get_maya_render_set(self, name):
        return self.maya_render_sets.get_mapped(name)

