import os
import logging

import kabaret.flow2 as flow

# smks_studio.flow.organ imports

from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class AlembitchEnv(object):

    def __init__(self, env):
        super(AlembitchEnv, self).__init__()
        self._env = env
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
        logging.getLogger('kabaret.smks_studio.organ').info('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_smks_studio_home()
        
        if 1:
            logging.getLogger('kabaret.smks_studio.organ').debug('---------- VRAK ENV')
            for k, v in sorted(self._env.items()):
                logging.getLogger('kabaret.smks_studio.organ').debug('%30s %r' % (k, v))
            logging.getLogger('kabaret.smks_studio.organ').debug('---------- VRAK PYTHONPATH')
            for p in self._env['PYTHONPATH'].split(';'):
                logging.getLogger('kabaret.smks_studio.organ').debug('\t' + p)


class AlembitchEdit(EditAction):

    ICON = 'alembic'

    EDITOR_NAME = 'Alembitch'

    _alembic_archive = flow.Parent()

    def _get_child_env(self, button):
        env = AlembitchEnv(os.environ.copy())
        return env.get_env()

    def _get_edited_path(self, button):
        return self._alembic_archive.filename.get()

    def _get_executable(self, button):
        return 'I:/bin/SMKS_BIN/AlembicPlayer-1.0/AlembicPlayer-1.0.bat'
    
    
@ExtensionBasedEditAction.add_editor
class AlembitchEditor(AbstractEditor):
    
    LABEL = 'alembic'

    @classmethod
    def accepts_extension(cls, extension):
        return extension == 'abc'

    def get_executable(self):
        return 'I:/bin/SMKS_BIN/AlembicPlayer-1.0/AlembicPlayer-1.0.bat'
        
    def get_child_env(self):
        env = AlembitchEnv(os.environ.copy())
        return env.get_env()
