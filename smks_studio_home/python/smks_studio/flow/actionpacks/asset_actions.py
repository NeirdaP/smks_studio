
import os

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.action.edit_action import ExploreEditAction

from .asset_render import AssetRender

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

    framing = flow.Parent()

    def path(self):
        return self.framing.asset_actions.get_asset_anim_path(self.framing.name())


class FramingItem(ActionLibItem):

    asset_actions = flow.Parent(2)

    asset_motion = flow.Child(AssetAnimItem)
    render = flow.Child(AssetRender)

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
        return ['Framing', 'Asset Anim', 'Cam Pose']

    def get_item_path(self, item):
        return self._libs.get_action

    def _fill_row_cells(self, row, item):
        row['Framing'] = item.name()
        row['Asset Anim'] = item.asset_motion.exists.get()
        row['Cam Pose'] = item.exists.get()

    def _fill_row_style(self, style, item, row):
        if item.asset_motion.exists.get():
            style['Asset Anim_icon'] = ('icons.gui', 'correct-symbol')
        else:
            style['Asset Anim_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')

        if item.exists.get():
            style['Cam Pose_icon'] = ('icons.gui', 'correct-symbol')
        else:
            style['Cam Pose_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')


class _SetStatusAction(flow.Action):

    STATUS = '???'

    _asset_action_lib = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._asset_action_lib.set_status(self.STATUS)


class SetStatusAction_WAIT(_SetStatusAction):
    STATUS = 'WAIT'
    ICON = ('icons.status', STATUS)

class SetStatusAction_WIP(_SetStatusAction):
    STATUS = 'WIP'
    ICON = ('icons.status', STATUS)

class SetStatusAction_RVW(_SetStatusAction):
    STATUS = 'RVW'
    ICON = ('icons.status', STATUS)

class SetStatusAction_DONE(_SetStatusAction):
    STATUS = 'DONE'
    ICON = ('icons.status', STATUS)

class SetStatusAction_OOP(_SetStatusAction):
    STATUS = 'OOP'
    ICON = ('icons.status', STATUS)


class AssetActionLib(flow.Object, FolderMixin):

    _libs = flow.Parent()
    asset = flow.Parent(2)

    status = flow.Param('NYS').ui(editable=False)
    comments = flow.Param('').ui(editor='textarea')
    length = flow.Param(100)
    framings = flow.Child(FramingItems)

    with flow.group('Task'):
        set_WIP = flow.Child(SetStatusAction_WIP)
        set_RVW = flow.Child(SetStatusAction_RVW)
        set_DONE = flow.Child(SetStatusAction_DONE)
    with flow.group('Task.Admin'):
        set_WAIT = flow.Child(SetStatusAction_WAIT)
        set_OOP = flow.Child(SetStatusAction_OOP)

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

    def get_asset_anim_path(self, for_framing):
        if for_framing:
            f = '_'+for_framing
        else:
            f = ''
        return self._get_item_path(
            self.name()+'_'+self.asset.name()+f+'.anim'
        )

    def get_framing_path(self, framing):
        return self._get_item_path(
            self.name()+'_'+self.asset.name()+'_CAM_{}.pose'.format(framing.name())
        )

    def set_status(self, status):
        self.status.set(status)
        self.touch()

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

    def _fill_row_style(self, style, item, row):
        style['Status_icon'] = ('icons.status', item.status.get())
        # if item.get_exists():
        #     style['Exists_icon'] = ('icons.gui', 'correct-symbol')
        # else:
        #     style['Exists_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')
