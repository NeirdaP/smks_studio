# lib imports
import os
import sys
import logging

import kabaret.flow2 as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor

# smks_studio.organ import

class NatronEnv(object):

    _INSTALL_PATHS = (
            'I:/bin/NATRON/Natron-2.3.2',
    )

    @classmethod
    def find_install_path(cls):
        logging.getLogger('kabaret.smks_studio.natron').debug('Looking for Natron Installation.')
        install_path = None
        for path in cls._INSTALL_PATHS:
            logging.getLogger('kabaret.smks_studio.natron').debug('   ' + path)
            if os.path.isdir(path):
                logging.getLogger('kabaret.smks_studio.natron').debug('    Found!')
                install_path = path
                break
            logging.getLogger('kabaret.smks_studio.natron').debug('    Missing.')
        if install_path is None:
            raise Exception('Could not find Natron Installation')
        return install_path

    @classmethod
    def find_natron_exe(cls):
        return os.path.join(cls.find_install_path(), 'bin', 'Natron.exe')
        
    def __init__(self, env):
        super(NatronEnv, self).__init__()
        self._set_up = False

        self._env = env

        self._install_path = None
        self._context_oid = None
        self._project_natron_tools_path = None

    def install_path(self):
        if self._install_path is None:
            self._install_path = self.find_install_path()
        return self._install_path

    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env

    def set_project_natron_tools_path(self, path):
        self._project_natron_tools_path = path
        self._set_up = False
        
    def set_context_oid(self, oid):
        self._context_oid = oid
        self._set_up = False

    def setup_context_oid(self):
        if self._context_oid:
            self._env['KABARET_CONTEXT_OID'] = str(self._context_oid)

    def get_smks_studio_home(self):
        import smks_studio
        return os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        ) 
        
    def setup_smks_studio_home(self):
        self._env['SMKS_STUDIO_HOME'] = self.get_smks_studio_home()

    def setup(self):
        logging.getLogger('kabaret.smks_studio.natron').info('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_smks_studio_home()
        self.setup_context_oid()

        # We must get ride of the system python path to avoid
        # conflicts with natron's internal python 
        PYTHONPATH = self._env.get('PYTHONPATH')
        if PYTHONPATH is not None:
            # We must get ride of the system python path to avoid
            # conflicts with maya's internal python (which is a
            # damn old version)
            python_dir = os.path.dirname(sys.executable)
            logging.getLogger('kabaret.smks_studio.natron').info("  Removing System Python Path:" + python_dir)
            PYTHONPATH = PYTHONPATH.split(';')
            PYTHONPATH = [
                path for path in PYTHONPATH
                if python_dir not in path
            ]
        else:
            PYTHONPATH = []
            
        PYTHONPATH.append(self.get_smks_studio_home())
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)
        
        # We will be using this to run nuke processes
        self._env['NATRON'] = self.find_natron_exe()
        
        NATRON_PATH = []
        # This will let natron exec the init.py / menu.py in smks_stufio.organ.nuke
        #import smks_studio.organ.natron
        #NATRON_PATH = [os.path.dirname(smks_studio.organ.natron.__file__)]
        
        # Tools by TDs:
        #NATRON_PATH += ['T:/TOOLZ/SCRIPT/_NATRON']
        
        # Project Tools by TDs:
        if self._project_natron_tools_path is not None:
            self._env['SMKS_NATRON_PROJECT_TOOLS'] = str(self._project_natron_tools_path) # avoid unicode in env vars !
            if self._project_natron_tools_path not in NATRON_PATH:
                NATRON_PATH += [str(self._project_natron_tools_path)]# avoid unicode in env vars !

        self._env['NATRON_PATH'] = ':'.join(NATRON_PATH)

        logging.getLogger('kabaret.smks_studio.natron').debug('---------- NATRON ENV')
        for k, v in sorted(self._env.items()):
            logging.getLogger('kabaret.smks_studio.natron').debug('%30s %r' % (k, v))
        logging.getLogger('kabaret.smks_studio.natron').debug('---------- NATGON ENV PYTHONPATH')
        for p in self._env['PYTHONPATH'].split(';'):
            logging.getLogger('kabaret.smks_studio.natron').debug('\t' + p)

class NatronEdit(EditAction):

    ICON = 'natron'

    EDITOR_NAME = 'Natron'

    _script = flow.Parent()

    def _get_natron_context_node(self):
        script_parent = self._script._mng.parent
        try:
            context_node = script_parent.get_natron_context()
        except:
            import traceback
            logging.getLogger('kabaret.smks_studio.natron').warning('No natron context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.natron').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = script_parent
        return context_node
    
    def _get_project_tools_path(self):
        project = self.root().project()
        return os.path.join(project.get_tools_path(), 'NATRON')
    
    def _get_child_env(self, button):
        env = NatronEnv(os.environ.copy())
        
        context_node = self._get_natron_context_node()
        env.set_context_oid(context_node.oid())
        
        project_tools_path = self._get_project_tools_path()
        env.set_project_natron_tools_path(project_tools_path)
        
        return env.get_env()

    def _get_edited_path(self, button):
        return self._script.filename.get()

    def _get_executable(self, button):
        return NatronEnv.find_natron_exe()

    def get_render_env(self):
        env = NatronEnv({})

        context_node = self._get_natron_context_node()
        env.set_context_oid(context_node.oid())
        
        project_tools_path = self._get_project_tools_path()
        env.set_project_natron_tools_path(project_tools_path)
        
        ret = env.get_env()
        ret['_SMKS_FOR_RENDER_ENV_'] = 'TRUE' # not used by natron render but anyway...
        return ret

@ExtensionBasedEditAction.add_editor
class NatronEditor(AbstractEditor):
    
    LABEL = 'Natron'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('ntp',)

    def get_executable(self):
        return NatronEnv.find_natron_exe()

    def _get_natron_context_node(self, edited_object):
        parent = edited_object._mng.parent
        try:
            context_node = parent.get_natron_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.natron').warning(
                'No natron context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.natron').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = parent
        return context_node

    def _get_project_tools_path(self, edited_object):
        project = self.root().project()
        return os.path.join(project.get_tools_path(), 'NATRON')

    def get_child_env(self):
        env = NatronEnv(os.environ.copy())

        script = self._action._get_edited_object()
        context_node = self._get_natron_context_node(script)
        env.set_context_oid(context_node.oid())
        project_tools_path = self._get_project_tools_path(script)
        env.set_project_natron_tools_path(project_tools_path)

        return env.get_env()

    
    