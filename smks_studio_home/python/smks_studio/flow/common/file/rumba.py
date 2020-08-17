# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from smks_studio.flow.common.action.rumba import RumbaEdit


class RumbaNode(ReversionFile):
    ICON = 'rumba'

    rumba_edit = flow.Child(RumbaEdit).ui(label='Open in Rumba').ui(hidden=True)

    def path_extension(self):
        return 'rumbanode'


class RumbaScene(ReversionFile):
    ICON = 'rumba'

    rumba_edit = flow.Child(RumbaEdit).ui(label='Open in Rumba').ui(hidden=True)

    def path_extension(self):
        return 'rumba'
