# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.nuke import NukeEdit
from smks_studio.flow.common.file.file import File


class NukeScript(File):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    ICON = 'nuke'

    nuke_edit = flow.Child(NukeEdit).ui(label='Open in Nuke')

    def path_extension(self):
        return 'nk'

    def get_edit_action(self):
        return self.nuke_edit
