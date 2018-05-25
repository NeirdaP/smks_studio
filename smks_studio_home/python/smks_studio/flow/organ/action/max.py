# lib imports

import os

import kabaret.flow2 as flow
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
        print('Setting Up %s Environment...' % (self.__class__.__name__))
        
        if 0:
            print('---------- 3DS Max ENV')
            for k, v in sorted(self._env.items()):
                print('%30s %r' % (k, v))

class MaxEdit(EditAction):

    ICON = '3dsmax'

    EDITOR_NAME = '3DS Max'

    _alembic_archive = flow.Parent()

    def _get_child_env(self, button):
        env = MaxEnv(os.environ.copy())
        return env.get_env()

    def _get_edited_path(self, button):
        return self._alembic_archive.filename.get()
    
    @classmethod
    def find_executable(cls):
        path = r'D:\Autodesk\3ds Max 2016\3dsmax.exe'
        return path

    def _get_executable(self, button):
        return self.find_executable()
    
    
@ExtensionBasedEditAction.add_editor
class MaxEditor(AbstractEditor):
    
    LABEL = '3DS Max'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('max',)

    def get_executable(self):
        return MaxEdit.find_executable()
    
    def get_child_env(self):
        env = MaxEnv(os.environ.copy())
        return env.get_env()
