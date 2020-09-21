# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow
from .edit_action import EditAction


class KritaEdit(EditAction):
    ICON = 'krita'
    EDITOR_NAME = 'Krita'

    EXES = (
        r'C:\software\krita\*\bin\krita.exe',
        r'I:\bin\krita\bin\krita.exe',
        r'D:\krita\bin\krita.exe'
    )

    _document = flow.Parent()

    NEW, CANCEL = 'Reset', 'Cancel'

    def __init__(self, parent, name):
        super(KritaEdit, self).__init__(parent, name)

    @classmethod
    def get_default_executable(cls, button):
        import glob
        for p in cls.EXES:
            found = glob.glob(p)
            if found:
                return sorted(found)[-1]
        return None

    def _get_edited_object(self):
        return self._document

    def needs_dialog(self):
        if self._get_executable('') is None:
            return True
        return False

    def get_buttons(self):
        if self._get_executable('') is None:
            self.message.set("Sorry this application is not available")
            return [self.CANCEL]
        return super(KritaEdit, self).get_buttons()

    def get_environment_dict(self, button, for_rendering=False):
        env = os.environ.copy()
        return env

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.krita import configure_krita_startup, init_document
        edited_path = self._get_edited_path(button)
        args = [
            edited_path,
            self._get_edited_object().inputs(),
            {
                'color_model': 'RGBA',
                'fps': self._get_edited_object().get_image_settings().frame_rate.get()
            }
        ]
        script_file = init_document.__file__.replace('.pyc', '.py')
        configure_krita_startup(script_file, args, self._get_edited_object().output())

        executable = self._get_executable(button)
        return [executable]
