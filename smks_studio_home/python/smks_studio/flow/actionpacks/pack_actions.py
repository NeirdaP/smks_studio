
from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin


class ActionFramings(flow.Object):

    fsep = flow.Label('Front')
    front_large = flow.BoolParam(True)
    front_close = flow.BoolParam(True)

    ssep = flow.Label('Side')
    side_large = flow.BoolParam(True)
    side_close = flow.BoolParam(True)

    fssep = flow.Label('Font/Side (3/4 Face)')
    fs_large = flow.BoolParam(True)
    fs_close = flow.BoolParam(True)

    fbsep = flow.Label('Back/Side (3/4 Dos)')
    bs_large = flow.BoolParam(True)
    bs_close = flow.BoolParam(True)

class Action(flow.Object, FolderMixin):

    pack = flow.Parent(2)

    framings = flow.Child(ActionFramings)

    def _get_path_folder_object(self):
        return self.pack

    def get_framings(self, namespaced=False):
        framings = []

        if self.framings.front_large.get():
            framings.append('FrontLarge')
        if self.framings.front_close.get():
            framings.append('FrontClose')

        if self.framings.side_large.get():
            framings.append('SideLarge')
        if self.framings.side_close.get():
            framings.append('SideClose')

        if self.framings.fs_large.get():
            framings.append('FrontSideLarge')
        if self.framings.fs_close.get():
            framings.append('FrontSideClose')

        if self.framings.bs_large.get():
            framings.append('BackSideLarge')
        if self.framings.bs_close.get():
            framings.append('BackSideClose')

        if namespaced:
            action_name = self.name()
            return [ action_name+'_'+i for i in framings ]
        return framings

class ActionNamePresetValue(flow.values.MultiChoiceValue):

    STRICT_CHOICES = False
    CHOICES = [
        'Walk',
        'WalkFall',

        'Run',
        'RunHit',

        'FingerWhistle',

        'Talk',
        'TalkHappy',

        'SupriseJoy',
        'SurpriseFear',

        'TakeOff',
        'Dance',

        'LieSleep',

        'Sneeze',
    ]

class AddActionsAction(flow.Action):

    _DEFAULT_PRESETS = None
    _DEFAULT_CUSTOM = None

    _actions = flow.Parent()

    presets = flow.Param([], ActionNamePresetValue).watched()
    custom = flow.Param('').watched()
    actions_to_add = flow.Param('').ui(editable=False)

    def update_action_names(self):
        v = self.custom.get()
        v = [ str(i).strip(', ') for i in str(v).split() if str(i).strip(', ') ]
        self.actions_to_add.set(', '.join(sorted(set(v+self.presets.get()))))

    def get_action_names(self):
        return [ i.strip() for i in self.actions_to_add.get().split(',') ]

    def child_value_changed(self, child_value):
        self.update_action_names()

    def needs_dialog(self):
        return True

    def set_session_defaults(self):
        if self.__class__._DEFAULT_PRESETS is not None:
            self.presets.set(self.__class__._DEFAULT_PRESETS)
        if self.__class__._DEFAULT_CUSTOM is not None:
            self.custom.set(self.__class__._DEFAULT_CUSTOM)

    def get_buttons(self):
        self.set_session_defaults()
        return ['Add Actions']

    def run(self, button):
        self.__class__._DEFAULT_PRESETS = self.presets.get()
        self.__class__._DEFAULT_CUSTOM = self.custom.get()

        existing_names = self._actions.mapped_names()
        for name in self.get_action_names():
            if name not in existing_names:
                self._actions.add(name)
        self._actions.touch()



class Actions(flow.Map):

    add_actions = flow.Child(AddActionsAction)

    @classmethod
    def mapped_type(cls):
        return Action

    def columns(self):
        return ['Name', 'Framings']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Framings'] = ', '.join(item.get_framings(namespaced=False))

    def add(self, name, object_type=None):
        if '_' in name:
            raise ValueError('Forbidden char "_" for action in "{}"'.format(name))
        return super(Actions, self).add(name, object_type)

    def get_all_framings(self):
        framings = set()
        for action in self.mapped_items():
            framings.update(action.get_framings())
        return sorted(framings)
