# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class PhotoshopEdit(EditAction):

    ICON = 'photoshop'

    EDITOR_NAME = 'Photoshop'

    _document = flow.Parent()

    def _get_edited_path(self, button):
        return self._document.filename.get()

    def _get_edited_object(self):
        return self._document

    def get_default_executable(self, button):
        return ""


@ExtensionBasedEditAction.add_editor
class AfterFXEditor(AbstractEditor):
    
    LABEL = 'Photoshop'
    EDITOR_NAME = 'Photoshop'

    @classmethod
    def accepts_extension(cls, extension):
        return extension == 'psd'
