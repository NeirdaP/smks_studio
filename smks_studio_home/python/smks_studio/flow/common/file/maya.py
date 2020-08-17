# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.edit_action import TextEditorsAction


class MayaScene(ReversionFile):

    ICON = 'maya'

    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya').ui(hidden=True)

    def path_extension(self):
        return 'ma'


class MayaEdits(ReversionFile):
    
    ICON = 'maya'
    
    text_edit = flow.Child(TextEditorsAction)
    
    def path_extension(self):
        return 'editMA'
