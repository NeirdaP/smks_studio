# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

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
    PLUGINS_PATH = r"T:\TOOLZ\plugins\AE"

    _afterfx_file = flow.Parent()

    def _get_edited_path(self, button):
        return self._afterfx_file.filename.get()

    def _get_edited_object(self):
        return self._afterfx_file

    def get_environment_dict(self, button, for_rendering=False):
        import glob
        import shutil
        env_dict = super(AfterFXEdit, self).get_environment_dict(button, for_rendering)
        ae_extension_folder = os.path.join(os.path.dirname(self._get_executable(button)), "Plug-ins", "Extensions")

        for file in glob.glob(os.path.join(self.PLUGINS_PATH, "*.aex")):
            destination = os.path.join(ae_extension_folder, os.path.basename(file))
            if not os.path.exists(destination):
                shutil.copyfile(os.path.join(self.PLUGINS_PATH, file), destination)
        return env_dict


@ExtensionBasedEditAction.add_editor
class AfterFXEditor(AbstractEditor):
    
    LABEL = 'AfterFX'
    EDITOR_NAME = 'AfterFX'


    @classmethod
    def accepts_extension(cls, extension):
        return extension == 'aep'
