
import os

from kabaret import flow

from smks_studio.flow.organ.action.edit_action import ExploreEditAction

from .studiolibrary_tools import StudioLibraryTools

class ExploreAssetActionFile(ExploreEditAction):

    def _get_raw_path(self):
        return self._file.path()


class _SetStatusAction(flow.Action):

    STATUS = '???'

    _maya_context_action = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._maya_context_action.set_status(self.STATUS)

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

class EditCommentsAction(flow.Action):

    _maya_context_action = flow.Parent()

    comments = flow.Param('').ui(editor='textarea')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.comments.set(
            self._maya_context_action._get_action().comments.get()
        )
        return ['Ok']

    def run(self, button):
        self._maya_context_action._get_action().comments.set(
            self.comments.get()
        )

class ToLoadAnimFramingsValue(flow.values.ChoiceValue):

    _maya_context_action = flow.Parent(2)

    @classmethod
    def default(cls):
        return '---- Select A Framing ----'

    def framing_exists(self, framing):
        return framing.asset_motion.exists.get()

    def choices(self):
        choices = [self.default()]
        framings = self._maya_context_action.get_framings()
        for framing in framings:
            choices.append(
                '{} - {}'.format(
                    self.framing_exists(framing) and 'EXISTS' or '!! MISSING !!',
                    framing.name()
                )
            )
        return choices

    def get_framing_name(self):
        v = self.get()
        if v == self.default():
            return None
        return self.get().split(' - ')[-1]

class LoadAnimAction(flow.Action):

    ICON = ('icons.gui', 'open-folder')

    _maya_context_action = flow.Parent()

    framing = flow.Param(
        ToLoadAnimFramingsValue.default(), ToLoadAnimFramingsValue
    )

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('This will override current animation !')
        return ['Confirm']

    def run(self, button):
        framing = self.framing.get_framing_name()
        if framing is None:
            self.message.set(
                '<font color=orange>Please select a framing !!!</font>'
            )
            return self.get_result(close=False)
        self._maya_context_action.do_load_anim(framing)

class UpdateStatusChoiceValue(flow.values.ChoiceValue):

    CHOICES = [
        '-- Dont Change Status --',
        'WIP',
        'RVW',
        'DONE',
    ]

    @classmethod
    def default(cls):
        return 'RVW'

class PresetFramingsAction(flow.Action):

    _mcv = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Select All Framings', 'Select None']

    def run(self, button):
        if 'None' in button:
            self._mcv.set([])
        else:
            self._mcv.set(self._mcv.choices())

class ToSaveFramingsValue(flow.values.MultiChoiceValue):

    _maya_context_action = flow.Parent(2)

    presets = flow.Child(PresetFramingsAction)

    def choices(self):
        choices = []
        framings = self._maya_context_action.get_framings()
        for framing in framings:
            choices.append(
                '{} - {}'.format(
                    framing.asset_motion.exists.get() and 'EXISTS' or '!! MISSING !!',
                    framing.name()
                )
            )
        return choices

    def get_framing_names(self):
        v = self.get()
        return [ i.split(' - ')[-1] for i in v ]

class SaveAnimAction(flow.Action):

    ICON = ('icons.gui', 'heart-shape-outline')

    _maya_context_action = flow.Parent()

    also_set_status = flow.Param(
        UpdateStatusChoiceValue.default(),
        UpdateStatusChoiceValue
    )
    framings = flow.Param([], ToSaveFramingsValue)
    backup_previous = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            'Check the Framings you want to overwrite and Save.\n'
            'If the export is slow, complain to R&D !'
        )
        self.framings.set([])
        return ['Save Animation']

    def run(self, button):
        backup = self.backup_previous.get()
        status = self.also_set_status.get()
        if status.startswith('-'):
            status = None
        framings = self.framings.get_framing_names()
        if not framings:
            self.message.set(
                '<font color=orange>'
                'Please Select At Least One Framing to Save'
                '</font>'
            )
            return self.get_result(close=False)

        self._maya_context_action.do_save_anims(framings, backup, status)

class ToLoadFramingsValue(ToLoadAnimFramingsValue):

    def framing_exists(self, framing):
        return framing.exists.get()

class LoadFramingAction(flow.Action):

    ICON = ('icons.gui', 'open-folder')

    _maya_context_action = flow.Parent()

    framing = flow.Param(ToLoadFramingsValue.default(), ToLoadFramingsValue)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Select the Framing to Load')
        #framings = self._maya_context_action.get_framings()
        return ['Load']

    def run(self, button):
        framing = self.framing.get_framing_name()
        if framing is None:
            self.message.set(
                '<font color=orange>'
                'Please Select a Framing to Load !'
                '</font>'
            )
            return self.get_result(close=False)

        self._maya_context_action.do_load_framing(framing)
        return self.get_result(close=False)

class SaveFramingAction(flow.Action):

    ICON = ('icons.gui', 'heart-shape-outline')

    _maya_context_action = flow.Parent()

    framing = flow.Param(ToLoadFramingsValue.default(), ToLoadFramingsValue)

    backup_previous = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Select the Framing to Overwrite')
        self.framing.set(ToLoadFramingsValue.default())
        return ['Save Framing']

    def run(self, button):
        framing = self.framing.get_framing_name()
        if framing is None:
            self.message.set(
                '<font color=orange>'
                'Please Select a Framing to Load !'
                '</font>'
            )
            return self.get_result(close=False)

        backup = self.backup_previous.get()
        self._maya_context_action.do_save_framing(backup, framing)

class SetAnimLengthAction(flow.Action):

    _maya_context_action = flow.Parent()

    custom_length = flow.Param(10)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Set Custom', 'Use PlaybackRange']

    def run(self, button):
        if button is 'Set Custom':
            length = self.custom_length.get()
        else:
            try:
                import maya.cmds
            except ImportError as err:
                self.message.set('Ooop: {}'.format(err))
                return self.get_result(close=False)
            length = maya.cmds.playbackOptions(q=True, aet=True)

        length = int(length)
        self.custom_length.set(length)
        self._maya_context_action.do_set_length(length)

class MayaContextAction(flow.Object):

    _actions = flow.Parent()

    _studio_library_tools = flow.Child(StudioLibraryTools)

    status = flow.Computed()
    comments = flow.Computed().ui(editor='textarea')
    length = flow.Computed() # Use a "Set from current range action to edit !

    lib_path = flow.Computed(cached=True).ui(group='Action Lib')

    load_anim = flow.Child(LoadAnimAction).ui(group='Asset Actions')
    save_anim = flow.Child(SaveAnimAction).ui(group='Asset Actions')

    load_framing = flow.Child(LoadFramingAction).ui(group='Framing Actions')
    save_framing = flow.Child(SaveFramingAction).ui(group='Framing Actions')

    if 0:
        # we choose to store the playbackRange uppon export
        set_action_length = flow.Child(SetAnimLengthAction).ui(group='Actions Config')

    set_WAIT = flow.Child(SetStatusAction_WAIT).ui(group='Task')
    set_WIP = flow.Child(SetStatusAction_WIP).ui(group='Task')
    set_RVW = flow.Child(SetStatusAction_RVW).ui(group='Task')
    set_DONE = flow.Child(SetStatusAction_DONE).ui(group='Task')
    comment = flow.Child(EditCommentsAction).ui(group='Task')

    explore = flow.Child(ExploreAssetActionFile).ui(group='Utils')

    def _get_action(self):
        return self._actions.get_action_lib(self.name())

    def get_framings(self):
        return self._get_action().framings.mapped_items()

    def get_framing_names(self):
        return self._get_action().framings.mapped_names()

    def compute_child_value(self, child_value):
        if child_value is self.status:
            self.status.set(self._get_action().status.get())

        elif child_value is self.length:
            action = self._get_action()
            self.length.set(action.length.get())

        elif child_value is self.lib_path:
            self.lib_path.set(self._get_action().lib_path.get())

    def path(self):
        return self._get_action().path()

    def set_status(self, status):
        self._get_action().status.set(status)
        self.status.touch()
        self.touch()

    def do_set_length_from_playback(self):
        import maya.cmds
        length = maya.cmds.playbackOptions(q=True, aet=True)
        self.do_set_length(int(length))

    def do_set_length(self, length):
        self._get_action().length.set(length)
        self.length.touch()
        self.touch()

    def do_restore_length(self):
        import maya.cmds
        length = self.length.get() or 10
        maya.cmds.playbackOptions(aet=length)
        maya.cmds.playbackOptions(max=length)

    #
    # ANIM BANK TOOLS
    #
    def _get_asset_anim_selection_set_name(self):
        #FIXME: asset_namespace should be defined once, in the asset anim for exemple...
        asset = self._actions.anim.asset
        asset_namespace = asset.name()+'_id0'
        selection_set = asset_namespace+':'+asset.anim_set.get()
        return selection_set

    def _get_cam_anim_selection_set_name(self):
        # FIXME: cam_namespace should be defined once, in the asset anim for exemple...
        cam = self._actions.anim.asset.pack.cam
        cam_namespace = cam.name() + '_id0'
        selection_set = cam_namespace + ':' + cam.asset_config.anim_set.get()
        return selection_set

    def do_load_anim(self, for_framing):
        '''
        Use for_framing = None for a generic anim (not used by the system)
        '''
        selection_set = self._get_asset_anim_selection_set_name()

        framing = self._get_action().framings.get_mapped(for_framing)
        lib_path = framing.asset_motion.item_path.get()

        self._studio_library_tools.load_anim(
            selection_set, lib_path
        )
        self.do_restore_length()

    def do_save_anims(self, for_framings, backup_first, status):
        if status is not None:
            self.set_status(status)

        self.do_set_length_from_playback()

        for framing_name in for_framings:
            self.do_save_anim(framing_name, backup_first)

    def do_save_anim(self, for_framing, backup_first):
        selection_set = self._get_asset_anim_selection_set_name()

        framing = self._get_action().framings.get_mapped(for_framing)
        lib_path = framing.asset_motion.item_path.get()

        self._studio_library_tools.save_anim(
            backup_first,
            selection_set, lib_path
        )

    def do_load_framing(self, framing_name):
        selection_set = self._get_cam_anim_selection_set_name()
        framing = self._get_action().framings.get_mapped(framing_name)
        lib_path = framing.item_path.get()
        self._studio_library_tools.load_framing(
            selection_set, lib_path
        )

    def do_save_framing(self, backup_first, framing_name):
        selection_set = self._get_cam_anim_selection_set_name()
        framing = self._get_action().framings.get_mapped(framing_name)
        lib_path = framing.item_path.get()
        self._studio_library_tools.save_framing(
            backup_first,
            selection_set, lib_path
        )

class MayaContextActions(flow.DynamicMap):

    anim = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return MayaContextAction

    def mapped_names(self, page_num=0, page_size=None):
        return self.anim.asset.pack.actions.mapped_names()

    def columns(self):
        return ['Action', 'Status', 'Length']

    def get_action_lib(self, action_name):
        return self.anim.asset.action_libs.get_mapped(action_name)

    def _fill_row_cells(self, row, item):
        action = self.get_action_lib(item.name())
        row.update(dict(
            Action=action.name(),
            Status='',
            Length=item.length.get(),
        ))

    def _fill_row_style(self, style, item, row):
        status_icon = ('icons.status', item.status.get())
        style['Status_icon'] = status_icon

        # if item.get_exists():
        #     style['Exists_icon'] = ('icons.gui', 'correct-symbol')
        # else:
        #     style['Exists_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')
