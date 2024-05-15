import logging
import os

from kabaret import flow

from smks_kabaret.flow import VirtualChild, SmksAction, SmksObject
from smks_kabaret.values.user_value import CustomizableParam


class CreateEnvAction(SmksAction):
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


class RemoveEnvironmentsAction(SmksAction):
    _environments = flow.Parent()

    env_name = flow.SessionParam("")
    password = flow.SessionParam("").ui(editor="password")

    CANCEL, OK = "Cancel", "DELETE IT !!"
    __PASSWORD = "FUCKIT"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.env_name.get():
            self.message.set("Please enter the environment to remove")
            return self.get_result(close=False)
        if self.password.get() != self.__PASSWORD:
            self.message.set("Nice try but <font color='#F05656' weight='bold'>this is not the right password</font>")
            return self.get_result(close=False)
        self._environments.environments.remove(self.env_name.get())
        self._environments.environments.touch()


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


class RemovePluginAction(flow.Action):
    _plugin = flow.Parent()
    _plugins = flow.Parent(2)

    CANCEL, OK = "Cancel", "Yes Do It !"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Are you sur you want to delete %r" % self._plugin.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        plugins_oid = self._plugins.oid()
        self._plugins.remove(self._plugin.name())
        return self.get_result(goto=plugins_oid)


class PluginEnvironment(flow.Object):
    remove_action = flow.Child(RemovePluginAction).ui(hidden=True)
    active = flow.Param(False).ui(editor="bool", label="Auto Load")
    disable = CustomizableParam(False).ui(editor="bool", hidden=True)

    @staticmethod
    def clean_env_paths(value):
        paths = set([path for path in value.split(';') if os.path.isdir(path)])
        return ';'.join(paths)

    @staticmethod
    def add_environment_path(key, value):
        value = str(value).replace('\\', '/')

        if len(value) == 0:
            return

        if os.environ.get(key):
            value = ';'.join((os.environ[key], value))
            if len(value) > 2800:
                value = PluginEnvironment.clean_env_paths(value)
                if len(value) > 2800:
                    logging.getLogger("kabaret.smks_studio").error("Cannot set %s with %s\n"
                                                                   "The value is too long" % (key, value))
                    return
            os.environ[key] = value
        else:
            os.environ[key] = value

    @staticmethod
    def add_environment_paths(key, values):
        for value in values:
            PluginEnvironment.add_environment_path(key, value)

    @staticmethod
    def load_plugin(plugin_file):
        import maya.utils

        maya.utils.executeDeferred(
            "import maya.cmds as cmds\n"
            "if not cmds.pluginInfo('%(plugin_file)s', loaded=True, q=True):\n"
            "\tcmds.loadPlugin('%(plugin_file)s')" % {'plugin_file': plugin_file}
        )

    def install(self, maya_version):
        if self.disable.get():
            return
        self._install_plugin(maya_version)
        if self.active.get():
            self._load_plugin(maya_version)

    def _install_plugin(self, maya_version):
        """
        Called at the start of Maya and before the loading of the GUI.
        Should configure Maya or set env variables to make the plugin
        available and to make it work
        """
        raise NotImplementedError()

    def _load_plugin(self, maya_version):
        pass

    def status(self, editor_version):
        """
        Check if the plugin will work. Especially check if needed path
        exists.

        :return: Return a boolean which tell if it should work and a string
        explaining why
        :rtype: (bool, str)
        """
        return True, "Ready"

    def copy(self, other_env):
        self.active.set(other_env.active.get())
        self.disable.set(other_env.disable.get())


class PluginEnvironments(flow.Map):

    def __init__(self, parent, name):
        super(PluginEnvironments, self).__init__(parent, name)
        self._default = None

    @classmethod
    def mapped_type(cls):
        return PluginEnvironment

    def _get_mapped_item_type(self, mapped_name):
        '''
        Returns the type of the given mapped item.
        NB: The GUI assumes that the returned type is a subclass
        of mapped_type().

        '''
        object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        try:
            object_type = self._mng.qualified_type_name_to_type(
                object_qualified_type_name
            )
        except ImportError:
            object_type = None
            if 'organ' in object_qualified_type_name:
                try:
                    object_type = self._mng.qualified_type_name_to_type(
                        object_qualified_type_name.replace('organ', 'common')
                    )  # Hack due to a refactor of Organ
                except ImportError:
                    pass
            if not object_type:
                mapped_type = self.mapped_type()
                object_type = mapped_type
        return object_type


class Environment(SmksObject):
    DEFAULT_VERSION = ""
    DEFAULT_INSTALL_PATH = ""

    version = CustomizableParam("")  # type: "smks_kabaret.values.user_value.CustomizableValue"
    make_default = flow.Child(MakeDefaultAction).ui(hidden=True)
    is_default = flow.Param(False).ui(editor='bool', editable=False)
    install_path = flow.Computed()
    user_override = flow.SessionParam({}).watched(True).ui(hidden=True)
    _users_override = flow.HashParam()

    SMKS_RENDER_ENV = "_SMKS_RENDER_ENV_"

    def __init__(self, parent, name):

        super(Environment, self).__init__(parent, name)
        self._env = {}
        self.version.set_default_value(self.DEFAULT_VERSION)
        if not self.version.get():
            self.version.set(self.DEFAULT_VERSION)

    @staticmethod
    def add_environment_path(environ, key, value):
        value = str(value)
        if key in environ:
            environ[key] = ';'.join((environ[key], value))
        else:
            environ[key] = value

    def get_user_overrides(self):
        current_user = self.root().session().cmds.Flow.current_user()["account_name"]
        if self._users_override.has_key(current_user):
            return self._users_override.get_key(current_user)
        return dict()

    def compute_child_value(self, child_value):
        if child_value is self.install_path:
            self.install_path.set(self.find_install_path())
        else:
            super(Environment, self).compute_child_value(child_value)

    def child_value_changed(self, child_value):
        if child_value is self.user_override:
            current_user_override = self.get_user_overrides()
            changed = False
            for key, value in self.user_override.get().items():
                if value != current_user_override.get(key, ""):
                    current_user_override[key] = value
                    changed = True
            if changed:
                self._users_override.set_key(
                    self.root().session().cmds.Flow.current_user()["account_name"],
                    current_user_override
                )
                self.touch()

    def get_value(self, param):
        """
        return the current value of the flow.Param or the user override if exists
        """
        return self.user_override.get().get(param.name()) or param.get()

    def install_folder_name(self):
        """
        :return: the folder name which we should find the executable or the list of versions,
        example for Maya: "Autodesk/Maya"
        :rtype: str|list[str]
        """
        raise NotImplementedError()

    def get_install_paths(self):
        install_disks = ["C:\\software", "D:\\", "C:\\", "E:\\", "R:\\third_party", "I:\\bin"]
        if os.environ.get("PROGRAMFILES"):
            install_disks = [
                os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(x86)", "")
            ] + install_disks

        paths = []
        version = str(self.get_value(self.version))
        for disk in install_disks:
            install_folders = self.install_folder_name()
            if not isinstance(install_folders, list):
                install_folders = [install_folders]
            for folder in install_folders:
                disk_path = os.path.join(disk, folder)
                paths += [
                    disk_path + version,
                    disk_path + ' ' + version,
                    os.path.join(disk_path, version)
                ]
        for disk in install_disks:
            install_folders = self.install_folder_name()
            if not isinstance(install_folders, list):
                install_folders = [install_folders]
            for folder in install_folders:
                disk_path = os.path.join(disk, folder)
                paths += [
                    disk_path + '*',
                    os.path.join(disk_path, '*')
                ]
        return paths

    def get_editor(self):
        return self.find_exe()

    def executable_name(self):
        raise NotImplementedError()

    def find_install_path(self):
        import glob
        install_path = None
        not_found = []

        for path in self.get_install_paths():
            path = os.path.join(path, self.executable_name())
            found = glob.glob(path)
            if found:
                install_path = found[0]
                break
            not_found.append(path)

        for path in self.get_install_paths():
            found = glob.glob(path)
            if found:
                install_path = found[0]
                break
            not_found.append(path)

        if install_path is None:
            if self.DEFAULT_INSTALL_PATH:
                return self.DEFAULT_INSTALL_PATH
            self.logger.debug(
                "{} not found, list of search path:\n - {}".format(
                    self.executable_name(), "\n - ".join(not_found)
                )
            )
            raise RuntimeError('The application %s is not installed, '
                               '<b>Please Contact the IT department</b>' % self.executable_name())
        return install_path

    @classmethod
    def check_executable(cls, executable):
        import subprocess
        process = subprocess.Popen([executable])
        process.poll()
        process.terminate()

    def find_exe(self):
        exe = os.path.join(self.find_install_path(), self.executable_name())
        errors = []
        try:
            self.check_executable(exe)
        except Exception as e:
            errors.append(e)
        else:
            return exe
        exe = os.path.join(self.find_install_path(), 'bin', self.executable_name())
        try:
            self.check_executable(exe)
        except Exception as e:
            errors.append(e)
        else:
            return exe
        self.logger.debug(errors)
        raise RuntimeError(
            'The application {} (version: {}) is not installed, '
            '<b>Please Contact the IT department</b>'.format(
                self.executable_name(), self.get_value(self.version)
            )
        )

    def get_env(self, context, for_rendering=False, base_environment=None):
        if base_environment:
            self._env = base_environment
        else:
            self._env = dict()

        path_var = self._env.get("PATH")
        if path_var:
            path_var = path_var.split(os.pathsep)
            self._env["PATH"] = os.pathsep.join(
                path for path in path_var if 'python' not in path.lower()
            )

        self.setup(context, for_rendering)
        new_env = dict()
        for key, value in self._env.items():
            new_env[str(key)] = str(value)
        if for_rendering:
            for key, value in list(new_env.items()):
                if ';' in value:
                    new_env[key] = ';'.join(path for path in value.split(';') if 'D:' not in path)
                elif 'D:' in value:
                    del new_env[key]
            if 'PYTHONPATH' in new_env:
                del new_env['PYTHONPATH']
        self._env = new_env
        return self._env

    def setup_context_oid(self, context_oid):
        self._env['KABARET_CONTEXT_OID'] = str(context_oid)

    def setup_editor_variable(self, for_rendering):
        if for_rendering:
            self._env[self.SMKS_RENDER_ENV] = True

    def get_smks_studio_home(self):
        import smks_studio

        return os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        )

    def setup_smks_studio_home(self):
        self._env['SMKS_STUDIO_HOME'] = os.path.abspath(self.get_smks_studio_home())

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

    def setup_kabaret_variable(self):
        for key, value in os.environ.items():
            if 'kabaret' in key.lower():
                if os.path.exists(value):
                    value = os.path.abspath(value)
                self._env[key] = value

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib
        import kabaret  # package

        python_dir = os.path.dirname(os.path.dirname(socket.__file__))
        packages_path = os.path.dirname(os.path.dirname(kabaret.__file__))

        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if packages_path in path or python_dir not in path
        ]
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)

    def setup(self, context, for_rendering):
        self.setup_kabaret_variable()
        if context:
            self.setup_context_oid(context.oid())
        self.setup_smks_studio_home()
        self.setup_editor_variable(for_rendering)

        if not for_rendering:  # set by the SMKS Template
            env_oid = str(self.oid())
            if 'KABARET_ENVIRONMENT_OID' in self._env:
                env_oid = self._env['KABARET_ENVIRONMENT_OID'] + ";" + env_oid
            self._env['KABARET_ENVIRONMENT_OID'] = env_oid
        else:
            try:
                del self._env["KABARET_ENVIRONMENT_OID"]
            except KeyError:
                pass

    def status(self):
        try:
            executable = self.find_exe()
        except RuntimeError as e:
            return False, "%r" % e
        return True, "Ready (exec: %s)" % executable

    def copy(self, other_env):
        self.version.set(other_env.version.get())
        self.install_path.set(other_env.install_path.get())


class CustomEnvironment(Environment):
    _envs = flow.Parent(2)
    _envs_map = flow.Parent()

    executable_folder = flow.Computed()
    version = flow.Computed()
    executable = flow.Computed()

    environment_variables = flow.HashParam()

    def compute_child_value(self, child_value):
        try:
            self._envs.version
        except AttributeError:
            envs = self._envs_map
        else:
            envs = self._envs

        if child_value is self.executable_folder:
            self.executable_folder.set(envs.executable_folder.get())
        elif child_value is self.executable:
            self.executable.set(envs.executable.get())
        elif child_value is self.version:
            self.version.set(envs.version.get())
        else:
            super(CustomEnvironment, self).compute_child_value(child_value)

    def install_folder_name(self):
        return self.executable_folder.get()

    def executable_name(self):
        return self.executable.get()

    def setup_editor_variable(self, for_rendering):
        super(CustomEnvironment, self).setup_editor_variable(for_rendering)
        for key, value in self.environment_variables.get():
            self._env[str(key)] = str(value)

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Name: %s\n" \
            "//Last modified: %s\n"
        file_content = file_content % (filename, datetime.datetime.now().isoformat().replace('T', ' '))
        return file_content


class Environments(flow.Map):
    _parent = flow.Parent()

    def __init__(self, parent, name):
        super(Environments, self).__init__(parent, name)
        self._default = None

    @classmethod
    def mapped_type(cls):
        return Environment

    def _get_mapped_item_type(self, mapped_name):
        type = super(Environments, self)._get_mapped_item_type(mapped_name)
        if type is Environment:
            type = self._parent.environment_type() or type
        return type

    def columns(self):
        return ['Name', 'Status']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Status'] = '\n' + item.status()[1] + '\n'

    def _fill_row_style(self, style, item, row):
        style['background-color'] = (50, 45, 50)
        if not item.status()[0]:
            style['Status_background-color'] = (130, 85, 70)
            style['Status_foreground-color'] = (200, 200, 187)
            style['icon'] = ('icons.status', 'WARN')

        else:
            style['Status_background-color'] = (80, 130, 75)
            style['Status_foreground-color'] = (200, 210, 208)
            style['icon'] = ('icons.status', 'DONE')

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


class AbstractEnvironment(object):

    def __init__(self, version):
        super(AbstractEnvironment, self).__init__()
        self.version = version

    @classmethod
    def install_folder_name(cls):
        """
        :return: the folder name which we should find the executable or the list of versions,
        example for Maya: "Autodesk/Maya"
        """
        raise NotImplementedError()

    @classmethod
    def executable_name(cls):
        raise NotImplementedError()

    def get_install_paths(self):
        install_disks = [
            "C:\\software", "D:\\", "C:\\",
            "C:\\Program Files", "E:\\", "I:\\bin", "R:\\third_party"
        ]
        mayas = []
        version = self.version
        install_folder_name = self.install_folder_name()
        for disk in install_disks:
            disk_path = os.path.join(disk, install_folder_name)
            mayas += [
                disk_path + version,
                disk_path + ' ' + version,
                os.path.join(disk_path, version)
            ]
        return mayas

    def get_editor(self):
        return self.find_exe()

    def find_install_path(self):
        logger = logging.getLogger('kabaret.smks_studio')
        install_path = None
        for path in self.get_install_paths():
            logger.debug('   ' + path)
            if os.path.isdir(path):
                install_path = path
                break
        if install_path is None:
            raise RuntimeError('Could not find installation path of %s' % self.executable_name())
        return install_path

    @classmethod
    def check_executable(cls, executable):
        import subprocess
        process = subprocess.Popen([executable])
        process.poll()
        process.terminate()

    def find_exe(self):
        exe = os.path.join(self.find_install_path(), self.executable_name())
        try:
            self.check_executable(exe)
        except Exception:
            pass
        else:
            return exe
        exe = os.path.join(self.find_install_path(), 'bin', self.executable_name())
        try:
            self.check_executable(exe)
        except Exception:
            pass
        else:
            return exe
        raise RuntimeError("Cannot find executable")

    def get_env(self, context, for_rendering=False, base_environment=None):
        if base_environment:
            _env = base_environment
        else:
            _env = dict()
        self.setup(context, for_rendering)
        _env = dict([(str(key), str(value)) for key, value in _env.items()])
        return _env

    def setup(self, context, for_rendering):
        pass


class EditorEnvironments(flow.Object):
    NAMESPACE = ''

    environments = flow.Child(Environments).ui(expanded=True)
    common_environment = VirtualChild(Environments.mapped_type()).ui(label='Common (not yet available)')
    _remove_env = flow.Child(RemoveEnvironmentsAction)

    def __init__(self, parent, name):
        super(EditorEnvironments, self).__init__(parent, name)

    def add_default_environment(self):
        env = self.add("Default")
        env.is_default.set(True)
        env.version.set(self.environment_type().DEFAULT_VERSION)
        self.touch()

    def get_default(self):
        default = self.environments.get_default()
        if default:
            try:
                VirtualChild.override_child_type(self.common_environment, default.__class__)
            except RuntimeError:
                pass
        return default

    def set_default(self, env_name):
        self.environments.set_default(env_name)

    def environment_type(self):
        raise NotImplementedError()

    def add(self, environment_name, environment_type=None):
        if not environment_type:
            environment_type = self.environment_type()
        return self.environments.add(environment_name, environment_type)

    def get(self, environment_name, default=None):
        if not self.environments.has_mapped_name(environment_name):
            return default or self.get_default()
        return self.environments.get_mapped(environment_name)


class CustomEnvironments(EditorEnvironments):
    EXECUTABLE_FOLDER = ''
    EXECUTABLE = ''
    DEFAULT_VERSION = ''

    executable_folder = flow.Param(None)
    executable = flow.Param(None)
    version = flow.Param(None)
    environments = flow.Child(EditorEnvironments.environments.related_type)

    def __init__(self, parent, name):
        super(CustomEnvironments, self).__init__(parent, name)
        if self.executable_folder.get() is None:
            self.executable_folder.set(self.EXECUTABLE_FOLDER)
        if self.executable.get() is None:
            self.executable.set(self.EXECUTABLE)
        if self.version.get() is None:
            self.version.set(self.DEFAULT_VERSION)

    def environment_type(self):
        return CustomEnvironment
