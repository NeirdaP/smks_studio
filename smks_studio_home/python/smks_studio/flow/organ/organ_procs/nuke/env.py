import os
import sys
import logging

class NukeEnv(object):

    _INSTALL_PATHS = (
            #'I:/bin/TheFoundry/Nuke6.3v2',
            'D:/TheFoundry/Nuke10.0v1',
            'I:/bin/TheFoundry/Nuke10.0v1',
        )

    @classmethod
    def find_install_path(cls):
        logging.getLogger('kabaret.smks_studio.nuke').debug('Looking for Nuke Installation.')
        install_path = None
        for path in cls._INSTALL_PATHS:
            logging.getLogger('kabaret.smks_studio.nuke').debug('   ' + path)
            if os.path.isdir(path):
                logging.getLogger('kabaret.smks_studio.nuke').debug('    Found!')
                install_path = path
                break
            logging.getLogger('kabaret.smks_studio.maya').debug('    Missing.')
        if install_path is None:
            raise Exception('Could not find Nuke Installation')
        return install_path

    @classmethod
    def find_nuke_exe(cls):
        #return os.path.join(cls.find_install_path(), 'Nuke6.3.exe')
        return os.path.join(cls.find_install_path(), 'Nuke10.0.exe')
        
    def __init__(self, env):
        super(NukeEnv, self).__init__()
        self._set_up = False

        self._env = env

        self._install_path = None
        self._context_oid = None
        self._project_nuke_tools_path = None

    def install_path(self):
        if self._install_path is None:
            self._install_path = self.find_install_path()
        return self._install_path

#    def get_nuke_exe(self):
#        return os.path.join(self.install_path(), 'bin', 'maya.exe')
#
#    def get_maya_batch(self):
#        return os.path.join(self.install_path(), 'bin', 'mayabatch.exe')
#
#    def get_mayapy(self):
#        return os.path.join(self.install_path(), 'bin', 'mayapy.exe')

    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env

    def set_project_nuke_tools_path(self, path):
        self._project_nuke_tools_path = path
        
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
        logging.getLogger('kabaret.smks_studio.nuke').debug('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_smks_studio_home()
        self.setup_context_oid()

        # We must get ride of the system python path to avoid
        # conflicts with nuke's internal python (which is a
        # damn old version)
        PYTHONPATH = self._env.get('PYTHONPATH')
        if PYTHONPATH is not None:
            # We must get ride of the system python path to avoid
            # conflicts with maya's internal python (which is a
            # damn old version)
            python_dir = os.path.dirname(sys.executable)
            logging.getLogger('kabaret.smks_studio.nuke').debug("  Removing System Python Path: " + python_dir)
            PYTHONPATH = PYTHONPATH.split(';')
            PYTHONPATH = [
                path for path in PYTHONPATH
                if python_dir not in path
            ]
        else:
            PYTHONPATH = []
            
        PYTHONPATH.append(os.path.abspath(self.get_smks_studio_home()))
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)
        
        # We will be using this to run nuke processes
        self._env['NUKE'] = self.find_nuke_exe()

        #
        # CONFIGURE NUKE ENV VARS

        # We cant specify this since the env is generated locally and the job executed on the farm 
        # + we dont need this, we can use Nuke default behavior....        
        # if 0 and os.path.isdir('E:/'):
        #     self._env['NUKE_DISK_CACHE'] = "E:/temp/nuke_cache"
        #     self._env['NUKE_TEMP_DIR'] = "E:/temp"
        #     self._env['NUKE_DISK_CACHE_GB'] = '20'

        self._env['NUKE_NUM_THREAD'] = "%NUMBER_OF_PROCESSORS%"
        
        # This will let nuke exec the init.py / menu.py in smks_stufio.organ.nuke
        import smks_studio.flow.organ.organ_procs.nuke
        NUKE_PATH = [os.path.dirname(smks_studio.flow.organ.organ_procs.nuke.__file__)]
        
        # Tools by TDs:
        NUKE_PATH += ['T:/TOOLZ/SCRIPT/_NUKE']
        
        # Project Tools by TDs:
        if self._project_nuke_tools_path is not None:
            self._env['SMKS_NUKE_PROJECT_TOOLS'] = str(self._project_nuke_tools_path) # avoid unicode in env vars !
            if self._project_nuke_tools_path not in NUKE_PATH:
                NUKE_PATH += [str(self._project_nuke_tools_path)]# avoid unicode in env vars !

        self._env['NUKE_PATH'] = ':'.join(NUKE_PATH)

        #NUKE_PATH.append(r'I:\bin\TheFoundry\Nuke6.3_plugs\AtomKraft 1.0.0\plugin')
        #self._env['PATH'] += r';I:\bin\TheFoundry\Nuke6.3_plugs\AtomKraft 1.0.0\bin'
        #self._env['PYTHONPATH'] += r';I:\bin\TheFoundry\Nuke6.3_plugs\AtomKraft 1.0.0\plugin'

#        self.vars.PYTHONPATH >> plugins_path

        # Add the correct PyQt for this version of nuke 
        # this is uggly but will be enough until we use the PySide from inside Nuke:
        
        # all those wont import or will crash when poping up a menu :'( 
        #qt_pypath = r'P:\DEV\Releases\SupaOpt\current\Maya\Maya2015\python\lib\site-packages'
        #qt_pypath = r'P:\DEV\Releases\SupaOpt\current\Python27\lib\site-packages'
        #qt_pypath = r'I:\bin\Python27_64\Lib\site-packages'
        #qt_pypath = r'I:\bin\Python26_Kabaret2\Lib\site-packages'
        #qt_pypath = r'I:\bin\Python26_Kabaret2\Lib\site-packages'
        #qt_pypath = r'P:\DEV\Releases\SupaOpt\current\PyQt-Py2.6-gpl-4.7.3-1_x64\Lib\site-packages'
        #qt_pypath = r'I:\bin\Python26_64_for_nuke\Lib\site-packages'        

        # need this to import qt, redis and six
        qt_pypath = r'P:\DEV\Releases\SupaOpt\current\Nuke\Nuke6.3\python\lib\site-packages'
        
        self._env['PYTHONPATH'] += ';'+qt_pypath
        
        # OLD TEST: self._env['PYTHONPATH'] += r'P:\DEV\Releases\SupaOpt\current\PyQt-Py2.6-gpl-4.7.3-1_x64\Lib\site-packages'
        
        #TODO: do we need this ? shouldn't it be configured on each render client:
        self._env['foundry_LICENSE'] = '4101@supafarm01'

        if 1:
            print('---------- NUKE ENV')
            for k, v in sorted(self._env.items()):
                print('%30s %r' % (k, v))
            print('---------- NUKE ENV PYTHONPATH')
            for p in self._env['PYTHONPATH'].split(';'):
                print('\t', p)
