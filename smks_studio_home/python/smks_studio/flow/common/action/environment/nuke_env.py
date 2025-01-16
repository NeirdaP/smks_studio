"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
import logging
import os

import fnmatch
import os
import shutil

from kabaret import flow

from smks_kabaret.flow import SmksMap
from smks_kabaret.values.user_value import CustomizableParam
from smks_studio.flow.common.action.environment import EditorEnvironments, Environment
from smks_kabaret.values.overridable import OverridableComputed


class AddNukeEnvironment(flow.Action):
    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    nuke_version = flow.SessionParam("10.0v1")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new nuke environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("Please define the environment name")
            return self.get_result(close=False)

        version = self.nuke_version.get()
        if not version:
            self.message.set("Please define the version of Nuke")
            return self.get_result(close=False)
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.version.set(str(version))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class NukeEnvironments(EditorEnvironments):
    ICON = "nuke"
    NAMESPACE = "Nuke"

    create_environment = flow.Child(AddNukeEnvironment)

    def environment_type(self):
        return NukeEnvironment


class LicenceServer(flow.Object):
    computer_pattern = flow.Param("*OMAR*")
    license_server = flow.Param("4101@supa-muster")
    server = flow.Param().ui(hidden=True)
    neat_license_server = flow.Param("4101@supa-muster")
    rsmb_license_server = flow.Param('supa-muster')


class CustomLicenceServers(SmksMap):

    def __init__(self, parent, name):
        super(CustomLicenceServers, self).__init__(parent, name)
        # there was a trick to dispatch licenses into different server
        # originally asked by Zwib then Thomas and Yannick ask to remove it
        try:
            self.remove("OMAR")
        except flow.MappedNameError:
            pass

    def mapped_type(cls):
        return LicenceServer

    def allow_default_add_action(self):
        return True


class NukeEnvironment(Environment):
    DEFAULT_VERSION = "13.1v3"
    LICENCE_FOLDERS = [
        "~/FoundryLicensing",
        r"C:\ProgramData\The Foundry\RLM",
        r"C:\Program Files\The Foundry\RLM",
        r"C:\Program Files (x86)\The Foundry\RLM"
    ]

    use_local_tools = flow.BoolParam(True).ui(
        tooltip="This option will use tools from the repo https://gitlab.com/smks/nuke_tools \n "
                "It will load the plugin quickly. If you want to add more tools in it, please \n"
                "Look at the notion documentation : https://www.notion.so/supamonks/Optimize-nuke-tools-loading-50fb2766a2a64ea0baf132398a8081d8#88ad92472b5844a097a1d0414320962b")
    td_tools_script_path = CustomizableParam()
    additionnal_python_path = CustomizableParam([])
    license_server = flow.Param("4101@win-srv01")
    neat_license_server = flow.Param("25053@win-srv01")
    rsmb_license_server = flow.Param("win-srv01")
    customs_servers = flow.Child(CustomLicenceServers)
    project_tools_path = OverridableComputed()
    user_away_path = OverridableComputed()

    def __init__(self, parent, name):
        super(NukeEnvironment, self).__init__(parent, name)
        if self.version.get():
            self.update_paths()

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(os.path.join(project.get_tools_path(), "NUKE").replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(NukeEnvironment, self).compute_child_value(child_value)

    def update_paths(self):
        pass

    def install_folder_name(self):
        return ["TheFoundry/Nuke", "Nuke"]

    def executable_name(self):
        version = str(self.version.get())
        return 'nuke{}.exe'.format(version.split('v', 1)[0])

    def setup_project_tools_path(self):
        self._env['SMKS_PROJECT_TOOLS_PATH'] = str(self.project_tools_path.get())

    def setup_nuke_project_path(self):
        pass

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__)))
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path)
        ]
        for path in self.additionnal_python_path.get():
            PYTHONPATH.append(os.path.abspath(path))
        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def _setup_licences_variables(self, params, for_rendering):
        for folder in self.LICENCE_FOLDERS:
            shutil.rmtree(os.path.expanduser(folder), ignore_errors=True)
        self._env['foundry_LICENSE'] = params.license_server.get()
        if True or for_rendering:
            server = params.neat_license_server.get()
            if server:
                self._env['neatlab_LICENSE'] = server
            server = params.rsmb_license_server.get()
            if server:
                self._env['RVL_SERVER'] = server

    def setup_editor_variable(self, for_rendering):
        self._setup_licences_variables(self, for_rendering)

        computer_name = os.getenv("COMPUTERNAME") or ''
        for server in self.customs_servers.mapped_items():
            patterns = server.computer_pattern.get().replace(',', ';').split(';')
            for pattern in patterns:
                pattern = pattern.strip()
                if fnmatch.fnmatch(computer_name, pattern):
                    self._setup_licences_variables(server, for_rendering)

        try:
            self._env['NUKE'] = self.get_editor()
        except RuntimeError:
            pass

        self._env['NUKE_NUM_THREAD'] = "%NUMBER_OF_PROCESSORS%"

        import smks_studio.flow.common.dcc_scripts.nuke
        import third_party.nuke_tools.nuke

        smks_path = os.path.dirname(smks_studio.flow.common.dcc_scripts.nuke.__file__)
        NUKE_PATH = [smks_path]

        if self.use_local_tools.get():
            NUKE_PATH.append(str(os.path.dirname(third_party.nuke_tools.nuke.__file__)))
        else:
            td_tools_script_path = self.td_tools_script_path.get()
            NUKE_PATH.append(str(td_tools_script_path))

        if self.project_tools_path.get():
            NUKE_PATH.append(str(self.project_tools_path.get()))

        self._env['NUKE_PATH'] = ';'.join(NUKE_PATH).replace('\\', '/')

    def setup_plugins(self):
        try:
            import third_party.nuke_tools
            if not third_party.nuke_tools.__file__ or not os.path.isfile(third_party.nuke_tools.__file__):
                raise ImportError("Cannot importe nuke_tools")
        except ImportError:
            import third_party
            logging.getLogger("kabaret.smks_studio.nuke").warning(
                "Cannot find local nuke tools and plugins ({}) !".format(third_party.__file__)
            )
        else:
            plugin_dir = os.path.join(
                os.path.dirname(third_party.nuke_tools.__file__), "nuke", "OFX"
            )
            print("Install OFX Plugins: {}".format(plugin_dir))
            if os.path.isdir(plugin_dir):
                self.logger.debug(os.listdir(plugin_dir))
                self._env["OFX_PLUGIN_PATH"] = plugin_dir
            else:
                self.logger.warning("Cannot find OFX Plugins dir !")

    def setup(self, context, for_rendering):
        self.setup_python_path()
        self.setup_nuke_project_path()
        self.setup_project_tools_path()
        self.setup_plugins()

        # This is to let the TD install their shit. (see smks_studio.flow.common.dcc_scripts.nuke.startup.generic_init())
        # self._env['SUPA_TOOLS_ROOT'] = self.td_tools_script_path.get()
        super(NukeEnvironment, self).setup(context, for_rendering)

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Nuke ASCII %s scene\n" \
            "//Name: %s\n" \
            "//Last modified: %s\n" \
            "//Codeset: 1252\n" \
            "requires nuke \"%s\";\n"
        file_content = file_content % (self.version.get(), filename,
                                       datetime.datetime.now().isoformat().replace('T', ' '),
                                       self.version.get())
        return file_content


class MariEnvironments(EditorEnvironments):

    def environment_type(self):
        return MariEnvironment


class MariEnvironment(Environment):
    DEFAULT_VERSION = "4.0v1"
    license_server = flow.Param("4101@win-srv01")

    def __init__(self, parent, name):
        super(MariEnvironment, self).__init__(parent, name)

    def install_folder_name(self):
        return "TheFoundry/Mari"

    def executable_name(self):
        return 'Bundle/bin/Mari%s.exe' % self.version.get()

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__)))
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path)
        ]
        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def setup_editor_variable(self, for_rendering):
        self._env['foundry_LICENSE'] = self.license_server.get()
        self._env['MARI'] = self.get_editor()

        self._env['NUKE_NUM_THREAD'] = "%NUMBER_OF_PROCESSORS%"

    def setup(self, context, for_rendering):
        self.setup_python_path()
        super(MariEnvironment, self).setup(context, for_rendering)

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Nuke ASCII %s scene\n" \
            "//Name: %s\n" \
            "//Last modified: %s\n" \
            "//Codeset: 1252\n" \
            "requires mari \"%s\";\n"
        file_content = file_content % (self.version.get(), filename,
                                       datetime.datetime.now().isoformat().replace('T', ' '),
                                       self.version.get())
        return file_content
