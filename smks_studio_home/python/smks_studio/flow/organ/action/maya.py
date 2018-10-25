# lib imports

import os
import sys
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor



class MayaEnv2015(object):

    _INSTALL_PATHS = (
            'D:/Autodesk/Maya2015',
            'E:/Autodesk/Maya2015',
            #'I:/bin/Autodesk/Maya2015/bin'
        )

    @classmethod
    def find_install_path(cls):
        logging.getLogger('kabaret.smks_studio.maya').debug('Looking for {} Installation.'.format(cls.__name__))
        install_path = None
        for path in cls._INSTALL_PATHS:
            logging.getLogger('kabaret.smks_studio.maya').debug('   ' + path)
            if os.path.isdir(path):
                logging.getLogger('kabaret.smks_studio.maya').debug('    Found!')
                install_path = path
                break
            logging.getLogger('kabaret.smks_studio.maya').debug('    Missing.')
        if install_path is None:
            raise Exception('Could not find {} Installation'.format(cls.__name__))
        return install_path

    @classmethod
    def find_maya_exe(cls):
        return os.path.join(cls.find_install_path(), 'bin', 'maya.exe')
        
    def __init__(self, env):
        super(MayaEnv2015, self).__init__()
        self._set_up = False

        self._env = env

        self.script_root_path = 'T:/TOOLZ/SCRIPT/Maya/MAYA_2015'

        self._install_path = None
        self._context_oid = None
        self._project_tools_path = None
        self._maya_project_path = None

    def install_path(self):
        if self._install_path is None:
            self._install_path = self.find_install_path()
        return self._install_path         

    def get_maya_exe(self):
        return os.path.join(self.install_path(), 'bin', 'maya.exe')

    def get_maya_batch(self):
        return os.path.join(self.install_path(), 'bin', 'mayabatch.exe')

    def get_mayapy(self):
        return os.path.join(self.install_path(), 'bin', 'mayapy.exe')

    def get_env(self):
        if not self._set_up:
            self.setup()
            self._set_up = True
        return self._env

    def set_context_oid(self, oid):
        self._context_oid = oid
        self._set_up = False

    def setup_context_oid(self):
        if self._context_oid:
            self._env['KABARET_CONTEXT_OID'] = str(self._context_oid)

    def set_project_tools_path(self, tools_path):
        self._project_tools_path = str(tools_path)
        self._set_up = False
    
    def setup_project_tools_path(self):
        if self._project_tools_path:
            self._env['SMKS_PROJECT_TOOLS_PATH'] = self._project_tools_path
            
    def set_maya_project_path(self, maya_project_path):
        self._maya_project_path = maya_project_path
        self._set_up = False

    def setup_maya_project_path(self):
        if self._maya_project_path:
            self._env['SMKS_MAYA_PROJECT_PATH'] = str(self._maya_project_path)
        
    def setup_smks_studio_home(self):
        import smks_studio
        self._env['SMKS_STUDIO_HOME'] = os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        ) 

    def setup(self):
        logging.getLogger('kabaret.smks_studio.maya').info('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_smks_studio_home()
        self.setup_context_oid()
        self.setup_project_tools_path()
        self.setup_maya_project_path()
        
        PYTHONPATH = self._env.get('PYTHONPATH')
        if PYTHONPATH is not None:
            # We must get ride of the system python path to avoid
            # conflicts with maya's internal python (which is a
            # damn old version)
            python_dir = os.path.dirname(sys.executable)
            logging.getLogger('kabaret.smks_studio.maya').info("  Removing System Python Path: " + python_dir)
            PYTHONPATH = PYTHONPATH.split(';')
            PYTHONPATH = [
                path for path in PYTHONPATH
                if python_dir not in path
            ]
            PYTHONPATH = ';'.join(PYTHONPATH)
            self._env['PYTHONPATH'] = PYTHONPATH

        self._env['MAYA'] = self.get_maya_exe()
        self._env['MAYABATCH'] = self.get_maya_batch()
        self._env['MAYAPY'] = self.get_mayapy()

        #
        # CONFIGURE MAYA ENV VARS
        self._env['MAYA_FILE_ICON_PATH'] = self.script_root_path+"/Icons"
        self._env['MAYA_PLUG_IN_PATH'] = self.script_root_path+"/Plugins"
        self._env['MAYA_MRFM_SHOW_CUSTOM_SHADERS'] = '1'
        self._env['MI_CUSTOM_SHADER_PATH'] = self.script_root_path+"/include"
        self._env['MI_LIBRARY_PATH'] = self.script_root_path+"/lib"
        self._env['XBMLANGPATH'] = self.script_root_path+"/Icons"
        #OLD self._env['MAYA_PRESET_PATH'] = self._store_path+'/PROJECTS/'+`self.vars.SMKS_PROJ`+'/_WORK_/Bank/3D/Shad/LIB/Presets/Shared/Shared-Shad/Shared-Shad/presets'

        self._env['MAYA_SCRIPT_PATH'] = ';'.join([
            self.script_root_path+"/Scripts",
            self.script_root_path+"/AE",
            self.script_root_path+"/Scripts/others",
        ])
        
        #TODO:
        # should we add to MAYA_SCRIPT_PATH the mel and python path found for example 
        # in X:\Workspaces\dee\SupaOptRepository\Maya\Maya2012\Scripts ?
        

        # --- BUILD THE PYTHON PATH ---
        PYTHONPATH = self._env.get('PYTHONPATH', '').split(';')

        # TODO:
        # print("WARNING: maya env work in progress")

        # This will let maya exec the userSetup.py in smks_sutdio\organ\maya\startup\
        import smks_studio.flow.organ.organ_procs.maya.startup as maya_startup
        userSetup_path = os.path.dirname(maya_startup.__file__)
        PYTHONPATH += [userSetup_path]

        if 0: #<-- this one works until signla/slot communication :/
            # This will make the Maya PyQt4 compiled by PEL available in maya's python:
            PYTHONPATH += ['I:/bin/Python27_64/Lib/site-packages']
        else:
            # We need our special PyQt4 for maya until we switch to PySide
            # and we need it instead of the one installed in the python running this
            # So:
            PYTHONPATH += ['P:\DEV\Releases\SupaOpt\current\Maya\Maya2015\python\lib\site-packages']
            #FIXME: we should not relay on SupaOpt for this as it will disappear someday.
             
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)
        

        # Set this to avoid user's Maya.env
#        maya_app_dir = 'E:/Temp/%s/maya'%os.environ['USERNAME']
#        if not os.path.exists(maya_app_dir):
#            os.makedirs(maya_app_dir)
#        maya_env = '%s/Maya.env'%maya_app_dir
#        if not os.path.exists(maya_env):
#            with open(maya_env, 'wb') as w:
#                w.write('SMKS_MAYA_ENV_OVERRIDEN=1;')
#        self.vars.MAYA_APP_DIR = maya_app_dir
        
        # This is to let the TD install their shit. (see smks_studio.flow.organ.organ_procs.maya.startup.generic_init())
        self._env['SUPA_TOOLS_ROOT'] = self.script_root_path

        logging.getLogger('kabaret.smks_studio.maya').debug('---------- MAYA 2015 ENV')
        for k, v in sorted(self._env.items()):
            logging.getLogger('kabaret.smks_studio.maya').debug('%30s %r' % (k, v))
        logging.getLogger('kabaret.smks_studio.maya').debug('---------- MAYA 2015 PYTHONPATH')
        for p in self._env['PYTHONPATH'].split(';'):
            logging.getLogger('kabaret.smks_studio.maya').debug('\t' + p)

class MayaEnv2018(MayaEnv2015):

    _INSTALL_PATHS = (
            'D:/Autodesk/Maya2018',
        )

    def __init__(self, env):
        super(MayaEnv2018, self).__init__(env)

        # NB: this does not exists yet:
        self.script_root_path = 'T:/TOOLZ/SCRIPT/Maya/MAYA_2018'

    def setup(self):
        super(MayaEnv2018, self).setup()

        PYTHONPATH = self._env['PYTHONPATH'].split(';')
        NEW_PYTHONPATH = []
        for p in PYTHONPATH:
            np = p.replace('2015', '2018')
            if np != p:
                logging.getLogger('kabaret.smks_studio.maya').info(
                    '--- 2015 -> 2018 PYTHONPATH:\n{}\n->{}'.format(p, np)
                )
                p = np
            NEW_PYTHONPATH.append(p)
        self._env['PYTHONPATH'] = ';'.join(NEW_PYTHONPATH)
        self._env['QT_API'] = 'pyside2'


class MayaEdit(EditAction):

    ICON = 'maya'

    EDITOR_NAME = 'Maya2015'

    _scene = flow.Parent()

    def use_2018(self):
        project = self.root().project()
        try:
            return project.use_maya_2018()
        except AttributeError:
            return False

    def _get_maya_context_node(self):
        try:
            return self._scene.get_maya_context()
        except:
            # old policy was to store the maya context in the scene parent
            # let's try that...
            pass

        scene_parent = self._scene._mng.parent
        try:
            context_node = scene_parent.get_maya_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.maya').warning('No _maya_context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.maya').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = scene_parent
        return context_node
    
    def _get_child_env(self, button):
        if self.use_2018():
            env = MayaEnv2018(os.environ.copy())
        else:
            env = MayaEnv2015(os.environ.copy())
        context_node = self._get_maya_context_node()
        env.set_context_oid(context_node.oid())

        project = context_node.root().project()
        project_tools_path = project.get_tools_path()
        env.set_project_tools_path(project_tools_path)
        maya_project_path = project.settings.maya.project_path.get()
        env.set_maya_project_path(maya_project_path)
        
        return env.get_env()
    
    def _get_edited_path(self, button):
        return self._scene.filename.get()

    def _get_executable(self, button):
        if self.use_2018():
            return MayaEnv2018.find_maya_exe()
        else:
            return MayaEnv2015.find_maya_exe()

    def get_render_env(self):
        if self.use_2018():
            env = MayaEnv2018({})
        else:
            env = MayaEnv2015({})
        context_node = self._get_maya_context_node()
        env.set_context_oid(context_node.oid())

        project = context_node.root().project()
        project_tools_path = project.get_tools_path()
        env.set_project_tools_path(project_tools_path)
        maya_project_path = project.settings.maya.project_path.get()
        env.set_maya_project_path(maya_project_path)
        
        ret = env.get_env()
        ret['_SMKS_FOR_RENDER_ENV_'] = 'TRUE'
        return ret
    
@ExtensionBasedEditAction.add_editor
class MayaEditor(AbstractEditor):

    USE_2018 = False
    
    LABEL = 'Maya (2015)'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('ma', 'mb')

    def get_executable(self):
        if self.USE_2018:
            return MayaEnv2018.find_maya_exe()
        else:
            return MayaEnv2015.find_maya_exe()

    def _get_maya_context_node(self, edited_object):
        parent = edited_object._mng.parent
        try:
            context_node = parent.get_maya_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.maya').warning('No _maya_context node found')
            logging.getLogger('kabaret.smks_studio.maya').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = self._action._no_context
        return context_node
    
    def get_child_env(self):
        if self.USE_2018:
            env = MayaEnv2018(os.environ.copy())
        else:
            env = MayaEnv2015(os.environ.copy())

        scene = self._action._get_edited_object()
        context_node = self._get_maya_context_node(scene)
        env.set_context_oid(context_node.oid())
        
        project = context_node.root().project()
        project_tools_path = project.get_tools_path()
        env.set_project_tools_path(project_tools_path)
        maya_project_path = project.settings.maya.project_path.get()
        env.set_maya_project_path(maya_project_path)

        return env.get_env()

    
@ExtensionBasedEditAction.add_editor
class MayaEditor(AbstractEditor):
    
    USE_2018 = True

    LABEL = 'Maya (2018)'
