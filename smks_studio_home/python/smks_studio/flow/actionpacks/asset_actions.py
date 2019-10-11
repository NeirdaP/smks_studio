
import os

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.action.edit_action import ExploreEditAction

from .bulk_asset_render import BulkAssetRender

class ExplorePath(ExploreEditAction):

    def _get_raw_path(self):
        return self._file.path()

class ActionLibItem(flow.Object):

    exists = flow.Computed()
    item_path = flow.Computed()
    explore = flow.Child(ExplorePath)

    def compute_child_value(self, child_value):
        if child_value is self.exists:
            self.exists.set(self.get_exists())
        elif child_value is self.item_path:
            self.item_path.set(self.path())

    def get_exists(self):
        return os.path.exists(self.item_path.get())

    def path(self):
        raise NotImplementedError()

    def summary(self):
        if self.exists.get():
            return '<font color=#008800>Exists</font>'
        else:
            return '<font color=#FF8888>!!! Missing !!!</font>'

class AssetAnimItem(ActionLibItem):

    framing = flow.Parent()

    save_path = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.save_path:
            self.save_path.set(
                self.framing.asset_actions.get_asset_anim_path(
                    self.framing.name(), resolve_to_default=False
                )
            )
        else:
            return super(AssetAnimItem, self).compute_child_value(child_value)

    def get_exists(self):
        return os.path.exists(
            self.framing.asset_actions.get_asset_anim_path(
                self.framing.name(), resolve_to_default=False
            )
        )

    def path(self):
        return self.framing.asset_actions.get_asset_anim_path(
            self.framing.name(), resolve_to_default=True
        )


class _SetValueAction(flow.Action):

    VALUE = '???'

    _value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._value.set(self.VALUE)

class SetNYSAction(_SetValueAction):
    VALUE = 'NYS'
    ICON = ('icons.status', VALUE)

class SetWIPAction(_SetValueAction):
    VALUE = 'WIP'
    ICON = ('icons.status', VALUE)

class SetRVWAction(_SetValueAction):
    VALUE = 'RVW'
    ICON = ('icons.status', VALUE)

class SetDONEAction(_SetValueAction):
    VALUE = 'DONE'
    ICON = ('icons.status', VALUE)

class WorkStatusValue(flow.values.Value):

    CHOICES = (
        'NYS', 'WIP', 'RVW', 'DONE'
    )

    nys = flow.Child(SetNYSAction)
    wip = flow.Child(SetWIPAction)
    rvw = flow.Child(SetRVWAction)
    done = flow.Child(SetDONEAction)


class FramingItem(ActionLibItem):

    asset_actions = flow.Parent(2)

    anim_status = flow.Param('NYS', WorkStatusValue).ui(editable=False).watched()
    framing_status = flow.Param('NYS', WorkStatusValue).ui(editable=False).watched()

    asset_motion = flow.Child(AssetAnimItem)
    render = flow.Child(BulkAssetRender)

    def path(self):
        return self.asset_actions.get_framing_path(self)

    def child_value_changed(self, child_value):
        if child_value in (self.framing_status, self.anim_status):
            # Update the maps showing me
            self.touch()

class FramingItems(flow.DynamicMap):

    _lib = flow.Parent()
    _libs = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return FramingItem

    def mapped_names(self, page_num=0, page_size=None):
        return self._libs.get_action(self._lib).get_framings()

    def columns(self):
        return ['Framing', 'Anim', 'Cam']

    def get_item_path(self, item):
        return self._libs.get_action

    def _fill_row_cells(self, row, item):
        row['Framing'] = item.name()
        row['Anim'] = ''#item.asset_motion.exists.get() and 'exists' or 'missing'
        row['Cam'] = ''#item.exists.get() and 'exists' or 'missing'

    def _fill_row_style(self, style, item, row):
        style['Anim_icon'] = ('icons.status', item.anim_status.get())
        style['Cam_icon'] = ('icons.status', item.framing_status.get())
        # if item.asset_motion.exists.get():
        #     style['Asset Anim_icon'] = ('icons.gui', 'correct-symbol')
        # else:
        #     style['Asset Anim_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')
        #
        # if item.exists.get():
        #     style['Cam Pose_icon'] = ('icons.gui', 'correct-symbol')
        # else:
        #     style['Cam Pose_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')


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

    def allow_context(self, context):
        return context == 'Flow.details'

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

    def allow_context(self, context):
        return context == 'Flow.details'

class DropToDefaultMotionSourceValueConnectAction(flow.ConnectAction):
    #FIXME: drop target is not activated on 'Param' gui :'(

    value = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            return None
        try:
            objects[1]
        except IndexError:
            return 'Set '+objects[0].name()
        else:
            return None

    def run(self, objects, urls):
        self.value.set(objects[0].name())

class SelectMotionSourceAction(flow.Action):

    _action_lib = flow.Parent(2)
    _value = flow.Parent()

    def allow_context(self, context):
        return context == 'Flow.inline'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Select one of the Framings containing an Asset Motion:')
        ret = [
            framing.name()
            for framing in self._action_lib.framings.mapped_items()
            if framing.asset_motion.exists.get()
        ]
        return ret

    def run(self, button):
        self._value.set(button)
        self._value.touch()

class DefaultMotionSourceValue(flow.values.Value):

    _drop_to_set = flow.Child(DropToDefaultMotionSourceValueConnectAction)
    select = flow.Child(SelectMotionSourceAction)

class AssetActionLib(flow.Object, FolderMixin):

    _libs = flow.Parent()
    asset = flow.Parent(2)

    status = flow.Param('NYS').ui(editable=False)
    comments = flow.Param('').ui(editor='textarea')
    length = flow.Param(100)
    framings = flow.Child(FramingItems)

    default_motion_source = flow.Param('', DefaultMotionSourceValue).ui(
        placeholder='Enter the name of the Framings containing the default anim'
    )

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

    def resolve_motion_source_name(self):
        default_motion_source = self.default_motion_source.get()
        if default_motion_source:
            return default_motion_source

        for framing in self.framings.mapped_items():
            if framing.asset_motion.exists.get():
                return framing.name()

        return '_NO_MOTION_SOURCE_FOUND_'

    def get_asset_anim_path(self, for_framing, resolve_to_default=False):
        if for_framing:
            f = '_'+for_framing
        else:
            f = ''
        path = self._get_item_path(
            self.name()+'_'+self.asset.name()+f+'.anim'
        )
        if not resolve_to_default or os.path.exists(path):
            return path
        default_motion_source = self.resolve_motion_source_name()
        return self.get_asset_anim_path(default_motion_source)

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
