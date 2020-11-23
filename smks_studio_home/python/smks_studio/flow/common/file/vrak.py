# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.vrak import VrakEdit
from smks_studio.flow.common.file.file import File


class InitializeVrakAction(flow.Action):

    ICON = 'init-file'

    _vrak = flow.Parent()

    CANCEL, OK, FORCE = 'Cancel', 'Do it !', 'Reset !'

    def needs_dialog(self):
        return os.path.exists(self._vrak.path())

    def get_buttons(self):
        if os.path.exists(self._vrak.path()):
            self.message.set("%s already exists ! Want you override it ?" % self._vrak.filename.get())
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._vrak.add_to_versioning()
        with open(self._vrak.filename.get(), 'w') as fd:
            fd.write("# Initial Vrak\n")
        self._vrak.touch()


class VrakStage(File):

    HELP_LINK = "https://sites.google.com/supamonks.com/vrak/accueil"
    ICON = 'vrak'
    IS_TEXT_FILE = True

    initialize = flow.Child(InitializeVrakAction)
    vrak_edit = flow.Child(VrakEdit).ui(label='Open in VRak', hidden=True)

    def path_extension(self):
        return 'vrak'


class VSLFile(File):

    HELP_LINK = "https://sites.google.com/supamonks.com/vrak/vsl"
    ICON = 'vrak'

    def path_extension(self):
        return 'vsl'
