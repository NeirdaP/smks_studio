import datetime
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksMapWithDefault, GenericRemoveFromMapAction, SetMapItemAsDefault
from smks_studio.flow.common.action.maya_client_actions import MayaContext, AddToSelectionSetAction
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.utils.python.string import titlelized
from smks_kabaret.flow import DefaultMapItem

SCALE_SELECTION_SET = "scene_scale"


class AddRenderSetAction(SmksAction):
    """
    Add a new render set
    Copy the file into the project global resources location
    """
    _render_sets = flow.Parent()

    base_file_path = flow.SessionParam("").ui(editor="path")

    DEFAULT_MESSAGE = "Add a new render set, you can use an existing file as base file"
    OK = "Add"

    def run(self, button):
        if button == self.CANCEL:
            return

        file_path = self.base_file_path.get()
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
        file.do_publish("init version", also_validate=True)

        self._render_sets.touch()


class RenderSetMap(SmksMapWithDefault, FolderMixin):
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
        return ["Name", "Type", "Summary", "Date", "Default"]


    def _fill_row_cells(self, row, item):
        row["Name"] = os.path.relpath(item.path(), self.path())
        row["Type"] = titlelized(self.SET_TYPE.__name__)
        row["Summary"] = item.summary()
        row["Default"] = ""

        date = item.last_modification.get()
        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime(
                "%Y/%m/%d %Hh%M"
            )
        else:
            row["Date"] = "?"

    def _fill_row_style(self, style, item, row):
        super()._fill_row_style(style, item, row)
        if item.is_default.get():
            style["Default_icon"] = ("icons.flow", "check")

    def get_default(self):
        for item in self.mapped_items():
            if item.is_default.get():
                return item


class RenderSet(DefaultMapItem):
    """
    Base class for render sets
    """

    remove = flow.Child(GenericRemoveFromMapAction)

    first_frame = flow.Param()
    last_frame = flow.Param()
    duration = flow.Computed()

    def get_environment_namespace(self):
        return "Lighting"

    def compute_child_value(self, child_value):
        if child_value is self.duration:
            self.duration.set(self.last_frame.get() - self.first_frame.get() + 1)
        else:
            super(RenderSet, self).compute_child_value(child_value)


class AddtoScaleSet(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return SCALE_SELECTION_SET


class MayaRenderContext(MayaContext):
    _render_set = flow.Parent()
    flag_scale_controller = flow.Child(AddtoScaleSet)

    def on_maya_load(self):
        super(MayaRenderContext, self).on_maya_load()
        self._update_flow_data()

    def on_maya_save(self):
        super(MayaRenderContext, self).on_maya_save()
        self._update_flow_data()

    def _update_flow_data(self):
        from smks_studio.flow.common.dcc_scripts.maya.rigging_anim import get_animation_keys_by_frames
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_range
        keys = get_animation_keys_by_frames()
        if keys:
            self._render_set.first_frame.set(min(keys))
            self._render_set.last_frame.set(max(keys))
        else:
            first, last = get_range()
            self._render_set.first_frame.set(first)
            self._render_set.last_frame.set(last)


class MayaRenderSet(MayaScene, RenderSet):
    _context = flow.Child(MayaRenderContext)

    def get_context_node(self):
        return self._context


class MayaRenderSetMap(RenderSetMap):
    SET_TYPE = MayaRenderSet
    ICON = "maya"
