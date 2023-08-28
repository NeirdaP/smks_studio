from kabaret import flow

from smks_studio.flow.burrow.project.admin import Admin
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.global_resources.render_set import (
    BlenderRenderSetMap,
    MayaRenderSetMap,
)


class GlobalResourcesProject(SmksProject, FolderMixin):
    """
    Special project holding cross-projects resources (e.g. Render Sets)
    """

    NAME = "/GLOBAL_RESOURCES"

    with flow.group("Render sets"):
        blender_render_sets = flow.Child(BlenderRenderSetMap)
        maya_render_sets = flow.Child(MayaRenderSetMap)

    with flow.group("Tech"):
        admin = flow.Child(Admin)

    def production_tracker_client(self, auto_connect=False):
        return self.admin.production_tracker.kitsu

    def versioning_system(self):
        return self.admin.versioning_system.versa_system
