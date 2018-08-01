

from kabaret import flow


class AddEpicsAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _epics = flow.Parent()

    epic_names = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Enter Epic names separated by spaces.')
        return ['Add Epic(s)']

    def run(self, button):
        names = [ i.strip() for i in self.epic_names.get().split() ]

        epics = self._epics.get_epic_list()
        epics.extend(names)
        self._epics.set_epic_list(epics)

class RemoveEpicsAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _epics = flow.Parent()

    epic_names = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Enter Epic names separated by spaces.')
        return ['Remove Epic(s)']

    def run(self, button):
        names = [ i.strip() for i in self.epic_names.get().split() ]

        epics = self._epics.get_epic_list()
        for name in names:
            try:
                epics.remove(name)
            except IndexError:
                pass

        epics = sorted(set(epics))
        self._epics.set_epic_list(epics)

class Epics(flow.Object):

    ICON = ('icons.gui', 'folder-closed-black-shape')

    add_epics = flow.Child(AddEpicsAction).ui(label='Add Epic(s)')
    remove_epics = flow.Child(RemoveEpicsAction).ui(label='Remove Epic(s)')
    epics = flow.Param(['Dev']).ui(editable=False)

    def get_epic_list(self):
        return self.epics.get().split(' ')

    def set_epic_list(self, epic_names):
        self.epics.set(' '.join(sorted(set(epic_names))))