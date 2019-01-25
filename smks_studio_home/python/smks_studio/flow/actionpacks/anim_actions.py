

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

class MayaContextAction(flow.Object):

    _actions = flow.Parent()

    _studio_library_tools = flow.Child(StudioLibraryTools)

    status = flow.Computed()
    comments = flow.Computed().ui(editor='textarea')
    length = flow.Computed() # Use a "Set from current range action to edit !

    lib_path = flow.Computed(cached=True).ui(group='Action Lib')

    load_anim = flow.Child(flow.Action).ui(group='Asset Actions')
    save_anim = flow.Child(flow.Action).ui(group='Asset Actions')
    load_framing = flow.Child(flow.Action).ui(group='Framing Actions')
    save_framing = flow.Child(flow.Action).ui(group='Framing Actions')

    set_WAIT = flow.Child(SetStatusAction_WAIT).ui(group='Task')
    set_WIP = flow.Child(SetStatusAction_WIP).ui(group='Task')
    set_RVW = flow.Child(SetStatusAction_RVW).ui(group='Task')
    set_DONE = flow.Child(SetStatusAction_DONE).ui(group='Task')
    comment = flow.Child(EditCommentsAction).ui(group='Task')

    explore = flow.Child(ExploreAssetActionFile).ui(group='Utils')

    def _get_action(self):
        return self._actions.get_action_lib(self.name())

    def compute_child_value(self, child_value):
        if child_value is self.status:
            self.status.set(self._get_action().status.get())

        if child_value is self.length:
            action = self._get_action()
            self.length.set(action.length.get())

        elif child_value is self.lib_path:
            self.lib_path.set(self.path())

    def path(self):
        return self._actions.get_action_lib(self.name()).path()

    def set_status(self, status):
        self._actions.get_action_lib(self.name()).status.set(status)
        self.status.touch()
        self.touch()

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
