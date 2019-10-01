# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.vrak import VrakEdit


class VrakStage(ReversionFile):

    ICON = 'vrak'

    vrak_edit = flow.Child(VrakEdit).ui(label='Open in VRak')

    def path_extension(self):
        return 'vrak'


class VSLFile(ReversionFile):

    ICON = 'vrak'

    def path_extension(self):
        return 'vsl'
