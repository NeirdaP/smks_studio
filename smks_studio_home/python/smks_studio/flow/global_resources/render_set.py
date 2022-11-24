import datetime
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksMap, GenericRemoveFromMapAction
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.utils.python.string import titlelized


class AddRenderSetAction(SmksAction):
    """
    Add a new render set
    Copy the file into the project global resources location
    """

    _render_sets = flow.Parent()
    render_set_path = flow.StringParam("").ui(editor="path")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new render set.\nIt will copy the file and version it.")
        return super(AddRenderSetAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return

        file_path = self.render_set_path.get()
        filename = os.path.basename(file_path).split(".")[0]
        parent_path = self._render_sets.path()

        # Replace the file if already present
        if filename in self._render_sets.mapped_names():
            self._render_sets.remove(filename)

        file_path_slug = file_path.replace("-", "_")
        filename_slug = os.path.basename(file_path_slug).split(".")[0]

        # Add it to the map
        file = self._render_sets.add(filename_slug)

        # If the file is not already in the resource path, copy it
        if parent_path not in file_path:
            import shutil

            os.makedirs(parent_path, exist_ok=True)
            destination_path = os.path.join(
                parent_path, os.path.basename(file_path_slug)
            )
            shutil.copy2(file_path, destination_path)

        file.add_to_versioning()
        file.do_publish("init version")
        file.do_validate_last_version()

        self._render_sets.touch()


class RenderSetMap(SmksMap, FolderMixin):
    """
    Map of render sets
    Can be of different types
    """

    # The render set scene type (needs to be overridden)
    SET_TYPE = object

    add_render_set = flow.Child(AddRenderSetAction)

    @classmethod
    def mapped_type(cls):
        return cls.SET_TYPE

    def columns(self):
        return ["Name", "Type", "Summary", "Date"]

    def _fill_row_cells(self, row, item):
        row["Name"] = os.path.relpath(item.path(), self.path())
        row["Type"] = titlelized(self.SET_TYPE.__name__)
        row["Summary"] = item.summary()
        date = item.last_modification.get()
        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime(
                "%Y/%m/%d %Hh%M"
            )
        else:
            row["Date"] = "?"

    def _fill_row_style(self, style, item, row):
        item._fill_ui(style)


class RenderSet(flow.Object):
    """
    Base class for render sets
    """

    remove = flow.Child(GenericRemoveFromMapAction)

    def get_environment_namespace(self):
        return "Lighting"


class BlenderRenderSet(BlenderScene, RenderSet):
    pass


class BlenderRenderSetMap(RenderSetMap):
    SET_TYPE = BlenderRenderSet
    ICON = "blender"


class MayaRenderSet(MayaScene, RenderSet):
    pass


class MayaRenderSetMap(RenderSetMap):
    SET_TYPE = MayaRenderSet
    ICON = "maya"
