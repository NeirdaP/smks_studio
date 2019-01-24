

from kabaret import flow

from smks_studio.flow.organ.action.edit_action import ExploreEditAction



class ExploreAssetActionFile(ExploreEditAction):

    def _get_raw_path(self):
        return self._file.path()


class MayaContextAction(flow.Object):

    _actions = flow.Parent()

    status = flow.Param('NYS').ui(editable=False)
    comments = flow.Param('').ui(editor='textarea', editable=False)
    length = flow.Computed() # Use a "Set from current range action to edit !

    load_anim = flow.Child(flow.Action).ui(group='Action Lib')
    load_framing = flow.Child(flow.Action).ui(group='Action Lib')
    save_anims = flow.Child(flow.Action).ui(group='Action Lib')

    set_WIP = flow.Child(flow.Action).ui(group='Task')
    set_RVW = flow.Child(flow.Action).ui(group='Task')
    set_DONE = flow.Child(flow.Action).ui(group='Task')
    edit_comments = flow.Child(flow.Action).ui(group='Task')

    explore = flow.Child(ExploreAssetActionFile).ui(group='Utils')

    def compute_child_value(self, child_value):
        if child_value is self.length:
            action = self._actions.get_action_lib(self.name())
            self.length.set(action.length.get())

    def path(self):
        return self._actions.get_action_lib(self.name()).path()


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
