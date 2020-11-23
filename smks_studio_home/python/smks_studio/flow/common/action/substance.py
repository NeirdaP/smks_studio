# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow
from .edit_action import EditAction


class SubstanceEdit(EditAction):
    ICON = 'substance'
    EDITOR_NAME = 'Substance'

    ACCEPT_PULL = True

    _document = flow.Parent()

    def _get_edited_object(self):
        return self._document
