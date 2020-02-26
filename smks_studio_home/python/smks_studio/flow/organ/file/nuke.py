# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.nuke import NukeEdit


class NukeScript(ReversionFile):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    ICON = 'nuke'

    nuke_edit = flow.Child(NukeEdit).ui(label='Open in Nuke')

    def path_extension(self):
        return 'nk'
