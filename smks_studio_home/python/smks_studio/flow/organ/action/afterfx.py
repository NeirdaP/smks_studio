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
        logging.getLogger('kabaret.smks_studio.organ').debug('Setting Up %s Environment...' % self.__class__.__name__)



class AfterFXEdit(EditAction):

    ICON = 'afterfx'

    EDITOR_NAME = 'AfterFX'

    _afterfx_file = flow.Parent()

    def _get_edited_path(self, button):
        return self._afterfx_file.filename.get()

    def _get_edited_object(self):
        return self._afterfx_file


@ExtensionBasedEditAction.add_editor
class AfterFXEditor(AbstractEditor):
    
    LABEL = 'AfterFX'
    EDITOR_NAME = 'AfterFX'


    @classmethod
    def accepts_extension(cls, extension):
        return extension == 'aep'
