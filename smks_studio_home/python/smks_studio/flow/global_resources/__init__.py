from kabaret import flow

from smks_studio.flow.burrow.project.admin import Admin
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.global_resources.render_set import create_render_set_map_type


class GlobalResourcesProject(SmksProject, FolderMixin):
    """
    Special project holding cross-projects resources (e.g. Render Sets)
    """

    NAME = "/GLOBAL_RESOURCES"
    ROOT_PATH = "M:/PROJECTS/PIPE"

    with flow.group("Render sets"):
        blender_render_sets = flow.Child(create_render_set_map_type("Blender", BlenderScene))
        maya_render_sets = flow.Child(create_render_set_map_type("Maya", MayaScene))

    with flow.group('Tech'):
        admin = flow.Child(Admin)

    def path(self):
        return self.ROOT_PATH

    def production_tracker_client(self, auto_connect=False):
        return self.admin.production_tracker.kitsu

    def versioning_system(self):
        return self.admin.versioning_system.versa_system
