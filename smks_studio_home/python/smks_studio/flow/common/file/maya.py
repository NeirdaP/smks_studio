# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.flow.common.file.file import File


class MayaScene(File):

    ICON = 'maya'
    IS_TEXT_FILE = True

    binary = flow.BoolParam(False).ui(hidden=True)
    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya')

    def path_extension(self):
        if self.binary.get():
            return 'mb'
        return 'ma'

    def get_edit_action(self):
        return self.maya_edit


class MayaBinaryScene(File):

    ICON = 'maya'

    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya')

    def path_extension(self):
        return 'mb'

    def get_edit_action(self):
        return self.maya_edit


class MayaEdits(File):
    
    ICON = 'maya'
    
    text_edit = flow.Child(TextEditorsAction)
    
    def path_extension(self):
        return 'editMA'
