# lib imports

import os
import logging

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class ResolveEnv(object):

    def __init__(self, env):
        super(ResolveEnv, self).__init__()
        self._env = env
        self._set_up = False


    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env
    
    def setup(self):
        logging.getLogger('kabaret.smks_studio.resolve').info('Setting Up %s Environment...' % self.__class__.__name__)

        logging.getLogger('kabaret.smks_studio.resolve').debug('---------- Resolve ENV')
        for k, v in sorted(self._env.items()):
            logging.getLogger('kabaret.smks_studio.resolve').debug('%30s %r' % (k, v))

class ResolveEdit(EditAction):

    ICON = 'resolve'

    EDITOR_NAME = 'Resolve'

    def _get_child_env(self, button):
        env = ResolveEnv(os.environ.copy())
        return env.get_env()

    def _get_edited_path(self, button):
        raise NotImplementedError()
    
    @classmethod
    def find_executable(cls):
        paths = [
            r'D:\Blackmagic Design\DaVinci Resolve\Resolve.exe',
            r'C:\Program Files (x86)\Blackmagic Design\DaVinci Resolve\Resolve.exe',
        ]
        for path in paths:
            if os.path.exists(path):
                return path
        
        raise Exception('Could not find Resolve in standard installation paths: ', paths)
 
    def _get_executable(self, button):
        return self.find_executable()
    
    
@ExtensionBasedEditAction.add_editor
class ResolveEditor(AbstractEditor):
    
    LABEL = 'Resolve'

    @classmethod
    def accepts_extension(cls, extension):
        return extension.lower() in ('xml', 'fcpxml', 'edl')

    def get_executable(self):
        return ResolveEdit.find_executable()
    
    def get_child_env(self):
        env = ResolveEnv(os.environ.copy())
        return env.get_env()
