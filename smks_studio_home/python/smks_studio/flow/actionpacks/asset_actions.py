
import os

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.action.edit_action import ExploreEditAction


class ExplorePath(ExploreEditAction):

    def _get_raw_path(self):
        return self._file.path()

class ActionLibItem(flow.Object):

    exists = flow.Computed()
    item_path = flow.Computed()
    explore = flow.Child(ExplorePath)

    def compute_child_value(self, child_value):
        if child_value is self.exists:
            self.exists.set(
                os.path.exists(self.item_path.get())
            )
        elif child_value is self.item_path:
            self.item_path.set(self.path())

    def path(self):
        raise NotImplementedError()

    def summary(self):
        if self.exists.get():
            return '<font color=#008800>Exists</font>'
        else:
            return '<font color=#FF8888>!!! Missing !!!</font>'

class AssetAnimItem(ActionLibItem):

    asset_actions = flow.Parent()

    def path(self):
        return self.asset_actions.get_asset_anim_path()

class FramingItem(ActionLibItem):

    asset_actions = flow.Parent(2)

    def path(self):
        return self.asset_actions.get_framing_path(self)


class FramingItems(flow.DynamicMap):

    _lib = flow.Parent()
    _libs = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return FramingItem

    def mapped_names(self, page_num=0, page_size=None):
        return self._libs.get_action(self._lib).get_framings()

    def columns(self):
        return ['Action', 'Exists']

    def get_item_path(self, item):
        return self._libs.get_action

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Action=item.name(),
            Exists=''
        ))

    def _fill_row_style(self, style, item, row):
        if item.exists.get():
            style['Exists_icon'] = ('icons.gui', 'correct-symbol')
        else:
            style['Exists_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')


class AssetActionLib(flow.Object, FolderMixin):

    _libs = flow.Parent()
    asset = flow.Parent(2)

    status = flow.Param('NYS').ui(editable=False)
    comments = flow.Param('').ui(editor='textarea')
    length = flow.Param(100)
    asset_motion = flow.Child(AssetAnimItem)
    framings = flow.Child(FramingItems)

    with flow.group('Files'):
        lib_path = flow.Computed(cached=True)
        explore = flow.Child(ExplorePath)

    def compute_child_value(self, child_value):
        if child_value is self.lib_path:
            self.lib_path.set(self.path())

        elif child_value is self.framings:
            action = self._libs.get_action(self)
            self.framings.set(
                ', '.join(action.get_framings())
            )

    def _get_path_folder_object(self):
        return self.asset

    def path_dirname(self):
        return os.path.join(
            super(AssetActionLib, self).path_dirname(),
            'StudioLibrary'
        )

    def _get_item_path(self, item_name):
        return os.path.join(
            self.lib_path.get(), item_name
        )

    def get_asset_anim_path(self):
        return self._get_item_path(self.asset.name()+'.anim')

    def get_framing_path(self, framing):
        return self._get_item_path('CAM_{}.pos'.format(framing.name()))

class AssetActionLibs(flow.DynamicMap):

    asset = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return AssetActionLib

    def mapped_names(self, page_num=0, page_size=None):
        return self.asset.pack.actions.mapped_names()

    def get_action(self, item):
        return self.asset.pack.actions.get_mapped(item.name())

    def columns(self):
        return ['Framing', 'Status', 'Length']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Framing=item.name(),
            Status=item.status.get(),
            Length=item.length.get(),
        ))

    # def _fill_row_style(self, style, item, row):
    #     if item.get_exists():
    #         style['Exists_icon'] = ('icons.gui', 'correct-symbol')
    #     else:
    #         style['Exists_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')
