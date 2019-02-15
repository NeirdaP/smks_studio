# lib imports

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class AfterFXEnv(object):

    def __init__(self, env):
        super(AfterFXEnv, self).__init__()
        self._env = env
        self._set_up = False


    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env
    
    def setup(self):
        logging.getLogger('kabaret.smks_studio.organ').info('Setting Up %s Environment...' % self.__class__.__name__)

class AfterFXEdit(EditAction):

    ICON = 'afterfx'

    EDITOR_NAME = 'After Effects'

    _afterfx_file = flow.Parent()

    PATHS = (
        r'D:\adobe\Adobe After Effects CC 2018\Support Files\AfterFX.exe',
        r'D:\Adobe\Adobe After Effects CS6\Support Files\AfterFX.exe',
        r'C:\Program Files (x86)\Adobe\Adobe After Effects CS4\Support Files\AfterFX.exe',
        r'C:\Program Files\Adobe\Adobe After Effects CC 2018\Support Files\AfterFX.exe'
    )

    _alembic_archive = flow.Parent()

    def _get_child_env(self, button):
        env = AfterFXEnv(os.environ.copy())
        return env.get_env()

    def _get_edited_path(self, button):
        return self._alembic_archive.filename.get()

    @classmethod
    def find_executable(cls):
        for path in cls.PATHS:
            if os.path.exists(path):
                return path
        logging.getLogger("kabaret.smks_studio.afterfx").warning("Can not find AfterFX executable")
        return None

    def _get_executable(self, button):
        return self.find_executable()
    
    
@ExtensionBasedEditAction.add_editor
class AfterFXEditor(AbstractEditor):
    
    LABEL = 'AfterFX'

    @classmethod
    def accepts_extension(cls, extension):
        return extension == 'aep'

    def get_executable(self):
        return AfterFXEdit.find_executable()
    
    def get_child_env(self):
        env = AfterFXEnv(os.environ.copy())
        return env.get_env()
