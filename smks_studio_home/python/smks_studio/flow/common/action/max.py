# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow
# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class MaxEnv(object):

    def __init__(self, env):
        super(MaxEnv, self).__init__()
        self._env = env
        self._set_up = False

    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env
    
    def setup(self):
        logging.getLogger('kabaret.smks_studio.max').debug('Setting Up %s Environment...' % self.__class__.__name__)


class MaxEdit(EditAction):

    ICON = '3dsmax'

    EDITOR_NAME = '3DS Max'

    _alembic_archive = flow.Parent()
    
    def allow_context(self, context):
        return False

    @classmethod
    def get_default_executable(cls, button):
        return r'D:\Autodesk\3ds Max 2016\3dsmax.exe'

    def _get_edited_path(self, button):
        return self._alembic_archive.filename.get()

    
@ExtensionBasedEditAction.add_editor
class MaxEditor(AbstractEditor):
    
    LABEL = '3DS Max'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('max',)

    def get_executable(self):
        return MaxEdit.get_default_executable('')
    
    def get_environment_dict(self, for_rendering=False):
        env = MaxEnv(os.environ.copy())
        return env.get_env()
