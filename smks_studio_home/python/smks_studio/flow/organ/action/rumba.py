# lib imports

import os
import logging

import kabaret.flow as flow
# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class RumbaEdit(EditAction):

    ICON = 'rumba'

    EDITOR_NAME = 'Rumba'
    EXES_PATH = [r"C:\software\Rumba", r"I:\bin\Rumba\1.0-beta"]

    _rumba_file = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        for path in cls.EXES_PATH:
            if os.path.isdir(path):
                return os.path.join(path, 'rumba.exe')
        raise RuntimeError("Cannot find Rumba !")

    def _get_edited_object(self):
        return self._rumba_file

    def _get_command_args(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)

        if not filename:
            return [executable]
        filename = os.path.normpath(filename)
        if not os.path.exists(filename):
            raise RuntimeError("The file/folder %r does not exists ! Please initialize it first."
                               % filename)
        return [executable, "-l", "trace", filename]



@ExtensionBasedEditAction.add_editor
class RumbaEditor(AbstractEditor):
    ICON = 'rumba'
    LABEL = 'Rumba'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('rumba', 'rumbanode')

    def get_executable(self):
        return RumbaEdit.get_default_executable('')

