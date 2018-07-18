
from __future__ import absolute_import

# lib imports
import os
import sys
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class VrakEnv(object):

    def __init__(self, env, project_name, project_source_path):
        super(VrakEnv, self).__init__()
        self._env = env
        self.project_name = project_name
        self.project_source_path = project_source_path
        self._set_up = False


    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env
    
    def setup_smks_studio_home(self):
        import smks_studio
        self._env['SMKS_STUDIO_HOME'] = os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        ) 

    def setup(self):
        logging.getLogger('kabaret.smks_studio.resolve').info('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_smks_studio_home()

        import vrak
        vrak_path = os.path.dirname(vrak.__file__)
        
        import smks_studio.vrak
        smks_studio_vrak_path = os.path.dirname(smks_studio.vrak.__file__)

        # smks_studio.vrak needs an env var to find the in-project factory code:
        self._env['SMKS_PROJ_PYTHON_PATH'] = str(self.project_source_path)
        self._env['SMKS_PROJ'] = str(self.project_name)
        
        plugin_paths = [vrak_path, smks_studio_vrak_path]
        
        self._env['SLOP_PLUGIN_PATH'] = ';'.join(plugin_paths)
        self._env['python_exe'] = ''

        logging.getLogger('kabaret.smks_studio.resolve').debug('---------- VRAK ENV')
        for k, v in sorted(self._env.items()):
            logging.getLogger('kabaret.smks_studio.resolve').debug('%30s %r' % (k, v))
            logging.getLogger('kabaret.smks_studio.resolve').debug('---------- VRAK PYTHONPATH')
        for p in self._env['PYTHONPATH'].split(';'):
            logging.getLogger('kabaret.smks_studio.resolve').debug('\t' + p)

class VrakEdit(EditAction):

    ICON = 'vrak'

    EDITOR_NAME = 'Vrak'

    _stage = flow.Parent()

    def _get_child_env(self, button):
        project = self.root().project()
        project_source_path = project.get_tools_path()
        env = VrakEnv(os.environ.copy(), project.name(), project_source_path)
        return env.get_env()

    def _get_edited_path(self, button):
        return self._stage.filename.get()

    def _get_executable(self, button):
        exe = sys.executable
        exe = os.environ.get('python_exe', exe) or exe
        return exe

    def _get_command_args(self, button):
        args = [
            '-c', (
                'import sys, os; '
                'sys.path = [ p for p in sys.path if "Maya" not in p ]; ' # ugly workaround for Flak to work after maya launched
#                'sys.path.insert(0, os.environ["SMKS_ADMIN_PATH"]); '
#                'import auto_activate; '
#                'import sys, pprint; '
#                'pprint.pprint(sys.path); '
                'import slop.gui.standalone as GUI; '
                'GUI.main("Vrak", %r)' % (
                    [self._get_edited_path(button)]
                )
            )
        ]
        return [self._get_executable(button)] + args
    
    
@ExtensionBasedEditAction.add_editor
class VrakEditor(AbstractEditor):
    
    LABEL = 'Vrak'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('vrak',)

    def get_executable(self):
        exe = sys.executable#.replace('w.exe', '.exe')
        exe = os.environ.get('python_exe', exe) or exe
        return exe
        
    def get_child_env(self):
        project = self._action.root().project()
        project_source_path = project.get_tools_path()
        env = VrakEnv(os.environ.copy(), project.name(), project_source_path)
        return env.get_env()

    def get_command_args(self):
        args = [
            '-c', (
                'import sys, os; '
                'sys.path = [ p for p in sys.path if "Maya" not in p ]; ' # ugly workaround for Flak to work after maya launched
#                'sys.path.insert(0, os.environ["SMKS_ADMIN_PATH"]); '
#                'import auto_activate; '
#                'import sys, pprint; '
#                'pprint.pprint(sys.path); '
                'import slop.gui.standalone as GUI; '
                'GUI.main("Vrak", %r)' % (
                    [self._filename]
                )
            )
        ]

        return [self.get_executable()]+args
