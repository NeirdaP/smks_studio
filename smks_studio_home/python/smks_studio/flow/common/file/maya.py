# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

import kabaret.flow as flow
from smks_kabaret.flow import indexed_relation

from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.file.file import File


class AssFile(File):
    ICON = "arnold"
    IS_TEXT_FILE = True
    edit = flow.Child(TextEditorsAction).ui(hidden=True)

    def path_extension(self):
        return "ass"

    def get_edit_action(self):
        return self.edit


class MayaScene(File):
    ICON = "maya"
    IS_TEXT_FILE = True

    binary = flow.BoolParam(False).ui(hidden=True)
    maya_edit = indexed_relation(flow.Child(MayaEdit).ui(label="Open in Maya", hidden=True), 1)

    def path_extension(self):
        if self.binary.get():
            return 'mb'
        return 'ma'

    def get_edit_action(self):
        return self.maya_edit

    def get_context_node(self):
        from smks_kabaret.utils import find_attr_in_parents
        get_context_node = find_attr_in_parents(self, "get_context_node")
        if get_context_node:
            return get_context_node()
        return None


class MayaBinaryScene(File):
    ICON = "maya"

    maya_edit = flow.Child(MayaEdit).ui(label="Open in Maya").ui(hidden=True)

    def path_extension(self):
        return 'mb'

    def get_edit_action(self):
        return self.maya_edit


class MayaEdits(File):
    ICON = 'maya'

    text_edit = flow.Child(TextEditorsAction).ui(hidden=True)

    def path_extension(self):
        return 'editMA'
