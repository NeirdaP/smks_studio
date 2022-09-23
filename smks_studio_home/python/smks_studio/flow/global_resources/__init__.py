import datetime
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksMap
from smks_studio.flow.burrow.project.admin import Admin
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.project import SmksProject
from smks_studio.utils.python.string import titlelized


class AddRenderSet(SmksAction):
    _render_sets = flow.Parent()
    render_set_path = flow.StringParam("").ui(editor="path")

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            print(self._render_sets.path())
            return

        file_path = self.render_set_path.get()
        filename = os.path.basename(file_path).split(".")[0]
        parent_path = self._render_sets.path()

        # Replace the file if already present
        if filename in self._render_sets.mapped_names():
            self._render_sets.remove(filename)

        # Add it to the map
        file = self._render_sets.add(filename, self._render_sets.SET_TYPE)

        # If the file is not already in the resources path, copy it
        if parent_path not in file_path:
            import shutil
            os.makedirs(parent_path, exist_ok=True)
            shutil.copy2(file_path, parent_path)

        file.add_to_versioning()
        file.do_publish('init version')
        file.do_validate_last_version()

        self._render_sets.touch()


class RenderSetMap(SmksMap, FolderMixin):
    # The render set scene type (needs to be overridden)
    SET_TYPE = object

    add_render_set = flow.Child(AddRenderSet)

    @classmethod
    def mapped_type(cls):
        return cls.SET_TYPE

    def columns(self):
        return ['Name', 'Type', 'Summary', 'Date']

    def _fill_row_cells(self, row, item):
        row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = titlelized(self.SET_TYPE.__name__)
        row['Summary'] = item.summary()
        date = item.last_modification.get()
        if date:
            row['Date'] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row['Date'] = "?"

    def _fill_row_style(self, style, item, row):
        item._fill_ui(style)


class RemoveRenderSetAction(SmksAction):
    _render_set = flow.Parent(1)
    _render_sets = flow.Parent(2)

    def run(self, _):
        render_sets = self._render_sets
        self._render_sets.remove(self._render_set.name())
        render_sets.touch()


class RenderSet(flow.Object):
    remove = flow.Child(RemoveRenderSetAction)


def create_render_set_map_type(name, scene_type):
    """Creates a RenderSetMap from a scene type (e.g. BlenderScene -> BlenderRenderSetMap)"""
    render_set_name = "{}RenderSet".format(name)
    render_set_type = type(render_set_name, (scene_type, RenderSet), {})
    attributes = {"SET_TYPE": render_set_type, "ICON": name.lower()}
    return type("{}Map".format(render_set_name), (RenderSetMap,), attributes)


class GlobalResourcesProject(SmksProject, FolderMixin):
    """
    Special project holding cross-projects resources (e.g. Render Sets)
    """

    GLOBAL_RESOURCES_ROOT_PATH = "M:/PROJECTS/PIPE"

    with flow.group("Render sets"):
        blender_render_sets = flow.Child(create_render_set_map_type("Blender", BlenderScene))
        maya_render_sets = flow.Child(create_render_set_map_type("Maya", MayaScene))

    with flow.group('Tech'):
        admin = flow.Child(Admin)

    def path(self):
        return self.GLOBAL_RESOURCES_ROOT_PATH

    def production_tracker_client(self, auto_connect=False):
        return self.admin.production_tracker.kitsu

    def versioning_system(self):
        return self.admin.versioning_system.versa_system
