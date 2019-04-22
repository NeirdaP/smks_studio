import os
import logging

from kabaret import flow


class CreateEnvAction(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.Param("")

    CANCEL, OK = 'Damn what am i doing here ? Sorry I made a mistake...', 'Let\'s do this bro'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to create an environment for %s" % self._environments.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.environment_name.get() in self._environments.mapped_names():
            self.message.set("<font color='orange'>The environment %r already exists !</font>"
                             % self.environment_name.get())
            return self.get_result(close=False)
        self._environments.add(self.environment_name.get())
        self._environments.touch()


class Environments(flow.Map):

    # create_environment = flow.Child(CreateEnvAction)

    def __init__(self, parent, name):
        super(Environments, self).__init__(parent, name)
        self._default = None

    @classmethod
    def mapped_type(cls):
        return Environment

    def get_default(self):
        if not self._default:
            items = self.mapped_items()
            if not items:
                raise RuntimeError("There is no environment set for this editor !")
            self._default = items[0]
            for item in self.mapped_items():
                if item.is_default.get():
                    self._default = item
        return self._default

    def set_default(self, env_name):
        default = self.get_default()
        default.is_default.set(False)
        if env_name:
            self._default = self.get_mapped(env_name)
            self._default.is_default.set(True)


class EditorEnvironments(flow.Object):

    environments = flow.Child(Environments)

    def __init__(self, parent, name):
        super(EditorEnvironments, self).__init__(parent, name)

    def get_default(self):
        return self.environments.get_default()

    def set_default(self, env_name):
        self.environments.set_default(env_name)

    def environment_type(self):
        raise NotImplementedError()

    def add(self, environment_name, environment_type=None):
        if not environment_type:
            environment_type = self.environment_type()
        return self.environments.add(environment_name, environment_type)

    def get(self, envirnoment_name):
        return self.environments.get_mapped(envirnoment_name)


class AddMayaEnvironments(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    maya_version = flow.SessionParam("")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new maya environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("Please define the environment name")
            return self.get_result(close=False)

        version = self.maya_version.get()
        if not version:
            self.message.set("Please define the version of Maya")
            return self.get_result(close=False)
        try:
            version = int(version)
        except ValueError:
            version = int(version.lower().replace("maya", "").strip())
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.maya_version.set(version)
        self._environments.touch()
        return self.get_result(goto=env.oid())


class MayaEnvironments(EditorEnvironments):

    create_environement = flow.Child(AddMayaEnvironments)

    def environment_type(self):
        return MayaEnvironment


class MakeDefaultAction(flow.Action):

    _editor_environments = flow.Parent(2)
    _env = flow.Parent()

    CANCEL, OK = 'Hmmm sounds a bad idea finally', 'Yes do it !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Set this environment (%s) as default for %s ?' %
                         (self._env.name(), self._editor_environments.name()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._editor_environments.set_default(self._env.name())


class Environment(flow.Object):

    make_default = flow.Child(MakeDefaultAction).ui(hidden=True)
    is_default = flow.Param(False).ui(editor='bool', editable=False)
    install_path = flow.Computed()

    def __init__(self, parent, name):
        super(Environment, self).__init__(parent, name)
        self._set_up = False
        self._env = {}

    def compute_child_value(self, child_value):
        if child_value is self.install_path:
            self.install_path.set(self.find_install_path())
        else:
            super(Environment, self).compute_child_value(child_value)

    def get_install_paths(self):
        return []

    def get_editor(self):
        return self.find_exe()

    def executable_name(self):
        raise NotImplementedError()

    def find_install_path(self):
        logger = logging.getLogger('kabaret.smks_studio')
        logger.debug('Looking for installation path')
        install_path = None
        for path in self.get_install_paths():
            logger.debug('   ' + path)
            if os.path.isdir(path):
                logger.debug('    Found!')
                install_path = path
                break
            logger.debug('    Missing.')
        if install_path is None:
            raise Exception('Could not find installation path')
        return install_path

    def find_exe(self):
        exe = os.path.join(self.find_install_path(), self.executable_name())
        if os.path.isfile(exe):
            return exe
        exe = os.path.join(self.find_install_path(), 'bin', self.executable_name())
        if os.path.isfile(exe):
            return exe
        raise RuntimeError("Cannot find executable")

    def get_env(self, environment, context):
        if not self._set_up:
            self._env = environment
            self.setup(context)
            self._set_up = True
        return self._env

    def setup_context_oid(self, context_oid):
        self._env['KABARET_CONTEXT_OID'] = str(context_oid)
        self._env['KABARET_ENVIRONMENT_OID'] = str(self.oid())

    def setup_editor_variable(self):
        pass

    def get_smks_studio_home(self):
        import smks_studio

        return os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        )

    def setup_smks_studio_home(self):
        self._env['SMKS_STUDIO_HOME'] = self.get_smks_studio_home()

    def log_env(self):
        logger = logging.getLogger('kabaret.smks_studio.maya')
        logger.debug('---------- %s ENV' % self.__class__.__name__)
        for k, v in sorted(self._env.items()):
            logger.debug('%30s %r' % (k, v))
        logger.debug('---------- %s PYTHONPATH' % self.__class__.__name__)
        for p in self._env['PYTHONPATH'].split(';'):
            logger.debug('\t' + p)

    def empty_file_content(self, filename):
        raise NotImplementedError()

    def setup(self, context):
        self.setup_context_oid(context.oid())
        self.setup_smks_studio_home()
        self.setup_editor_variable()
        for key, value in self._env.iteritems():
            if not isinstance(value, str):
                self._env[key] = str(value)


class MayaEnvironment(Environment):

    maya_version = flow.Param("").watched()
    script_root_path = flow.Param("")
    additionnal_python_path = flow.Param([])
    project_tools_path = flow.Computed()
    maya_project_path = flow.Computed()
    user_away_path = flow.Computed()

    def __init__(self, parent, name):
        super(MayaEnvironment, self).__init__(parent, name)
        if self.maya_version.get():
            self.update_paths()

    def get_install_paths(self):
        install_disks = ["C:\\", "D:\\", "E:\\"]
        maya_name = "Maya%s" % self.maya_version.get()
        mayas = [os.path.join(path, "Autodesk", maya_name) for path in install_disks]
        return mayas

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(project.get_tools_path().replace('\\', '/'))
        elif child_value is self.maya_project_path:
            project = self.root().project()
            self.maya_project_path.set(project.get_maya_project_path().replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(MayaEnvironment, self).compute_child_value(child_value)

    def child_value_changed(self, child_value):
        if child_value is self.maya_version and self.maya_version.get():
            self.update_paths()
            return
        return super(MayaEnvironment, self).child_value_changed(child_value)

    def update_paths(self):
        if not self.additionnal_python_path.get():
            self.additionnal_python_path.set(
                ['P:\DEV\Releases\SupaOpt\current\Maya\Maya%s\python\lib\site-packages' % self.maya_version.get()]
            )
        if not self.script_root_path.get():
            self.script_root_path.set("T:/TOOLZ/SCRIPT/Maya/MAYA_%s" % self.maya_version.get())

    def executable_name(self):
        return 'maya.exe'

    def get_maya_exe(self):
        return os.path.join(self.install_path.get(), 'bin', 'maya.exe')

    def get_maya_batch(self):
        return os.path.join(self.install_path.get(), 'bin', 'mayabatch.exe')

    def get_mayapy(self):
        return os.path.join(self.install_path.get(), 'bin', 'mayapy.exe')

    def setup_project_tools_path(self):
        self._env['SMKS_PROJECT_TOOLS_PATH'] = str(self.project_tools_path.get())

    def setup_maya_project_path(self):
        self._env['SMKS_MAYA_PROJECT_PATH'] = str(self.maya_project_path.get())

    def setup_python_path(self):
        import sys
        PYTHONPATH = self._env.get('PYTHONPATH', '').split(';')

        python_dir = os.path.dirname(sys.executable)
        logging.getLogger('kabaret.smks_studio.maya').info("  Removing System Python Path: " + python_dir)
        PYTHONPATH = [
            path for path in PYTHONPATH
            if python_dir not in path
        ]

        # This will let maya exec the userSetup.py in smks_sutdio\organ\maya\startup\
        import smks_studio.flow.organ.organ_procs.maya.startup as maya_startup
        userSetup_path = os.path.dirname(maya_startup.__file__)
        PYTHONPATH.append(userSetup_path)

        for path in self.additionnal_python_path.get():
            PYTHONPATH.append(path)
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)

    def setup_editor_variable(self):
        self._env['MAYA'] = self.get_maya_exe()
        self._env['MAYABATCH'] = self.get_maya_batch()
        self._env['MAYAPY'] = self.get_mayapy()

        #
        # CONFIGURE MAYA ENV VARS
        script_root_path = self.script_root_path.get()
        self._env['MAYA_FILE_ICON_PATH'] = script_root_path+"/Icons"
        self._env['MAYA_PLUG_IN_PATH'] = script_root_path+"/Plugins"
        self._env['MAYA_MRFM_SHOW_CUSTOM_SHADERS'] = '1'
        self._env['MI_CUSTOM_SHADER_PATH'] = script_root_path+"/include"
        self._env['MI_LIBRARY_PATH'] = script_root_path+"/lib"
        self._env['XBMLANGPATH'] = script_root_path+"/Icons"

        self._env['MAYA_SCRIPT_PATH'] = ';'.join([
            script_root_path+"/Scripts",
            script_root_path+"/AE",
            script_root_path+"/Scripts/others",
        ])
        if int(self.maya_version.get()) >= 2018:
            self._env['QT_API'] = 'pyside2'

    def setup(self, context):
        self.setup_python_path()

        # This is to let the TD install their shit. (see smks_studio.flow.organ.organ_procs.maya.startup.generic_init())
        self._env['SUPA_TOOLS_ROOT'] = self.script_root_path.get()
        self.log_env()
        super(MayaEnvironment, self).setup(context)

    def install(self, maya):

        try:
            maya_project = self.maya_project_path.get()
        except KeyError:
            print("env var not found :/ Using default.")
        else:
            print(' ->', maya_project)
            maya.mel.eval('setProject("%s")' % (maya_project,))

        maya_version = str(maya.cmds.about(version=True).split(' ', 1)[0])

        # for plugin in self.plugins.mapped_items():
        #     plugin.install(maya_version)

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Maya ASCII %s scene\n" \
            "//Name: %s\n" \
            "//Last modified: %s\n" \
            "//Codeset: 1252\n" \
            "requires maya \"%s\";\n"
        file_content = file_content % (self.maya_version.get(), filename,
                                       datetime.datetime.now().isoformat().replace('T', ' '),
                                       self.maya_version.get())
        return file_content
