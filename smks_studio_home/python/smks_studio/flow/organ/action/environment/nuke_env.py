import os
import logging

from kabaret import flow

from . import EditorEnvironments, Environment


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
    create_environment = flow.Child(AddNukeEnvironment)

    def environment_type(self):
        return NukeEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        env.version.set("10.0v1")
        self.touch()


class NukeEnvironment(Environment):

    version = flow.Param("10.0v1", value_type=Environment.version.related_type).watched()
    script_root_path = flow.Param("")
    additionnal_python_path = flow.Param([])
    project_tools_path = flow.Computed()
    nuke_project_tools_path = flow.Computed()
    license_server = flow.Param('4101@supafarm01')
    user_away_path = flow.Computed()

    def __init__(self, parent, name):
        super(NukeEnvironment, self).__init__(parent, name)
        if self.version.get():
            self.update_paths()

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(project.get_tools_path().replace('\\', '/'))
        elif child_value is self.nuke_project_tools_path:
            project = self.root().project()
            self.nuke_project_tools_path.set(project.get_nuke_project_tools_path().replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(NukeEnvironment, self).compute_child_value(child_value)

    def child_value_changed(self, child_value):
        if child_value is self.version and self.version.get():
            self.update_paths()
            return
        return super(NukeEnvironment, self).child_value_changed(child_value)

    def update_paths(self):
        if not self.additionnal_python_path.get():
            # 'P:\DEV\Releases\SupaOpt\current\Nuke\Nuke%s\python\lib\site-packages'
            # % self.version.get().split("v", 1)[0]
            pass
        if not self.script_root_path.get():
            self.script_root_path.set("T:/TOOLZ/SCRIPT/_NUKE")

    def install_folder_name(self):
        return "TheFoundry/Nuke"

    def executable_name(self):
        return 'nuke%s.exe' % self.version.get().split('v',1)[0]

    def setup_project_tools_path(self):
        self._env['SMKS_PROJECT_TOOLS_PATH'] = str(self.project_tools_path.get())

    def setup_nuke_project_path(self):
        self._env['SMKS_NUKE_PROJECT_TOOLS'] = str(self.nuke_project_tools_path.get())

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.dirname(os.path.dirname(socket.__file__))
        logging.getLogger('kabaret.smks_studio.nuke').info("  Removing System Python Path: " + python_dir)
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in path
        ]
        for path in self.additionnal_python_path.get():
            PYTHONPATH.append(os.path.abspath(path))
        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def setup_editor_variable(self, for_rendering):
        self._env['foundry_LICENSE'] = self.license_server.get()
        self._env['NUKE'] = self.get_editor()

        self._env['NUKE_NUM_THREAD'] = "%NUMBER_OF_PROCESSORS%"

        import smks_studio.flow.organ.organ_procs.nuke
        script_root_path = self.script_root_path.get()
        NUKE_PATH = [os.path.dirname(smks_studio.flow.organ.organ_procs.nuke.__file__), script_root_path]
        if self.project_tools_path.get():
            NUKE_PATH += [str(self.project_tools_path.get())]

        self._env['NUKE_PATH'] = ';'.join(NUKE_PATH)

    def setup(self, context, for_rendering):
        self.setup_python_path()
        self.setup_nuke_project_path()
        self.setup_project_tools_path()

        # This is to let the TD install their shit. (see smks_studio.flow.organ.organ_procs.nuke.startup.generic_init())
        self._env['SUPA_TOOLS_ROOT'] = self.script_root_path.get()
        self.log_env()
        super(NukeEnvironment, self).setup(context, for_rendering)

    def install(self, nuke):

        try:
            nuke_project = self.nuke_project_tools_path.get()
        except KeyError:
            print("env var not found :/ Using default.")
        else:
            print(' ->', nuke_project)
            nuke.mel.eval('setProject("%s")' % (nuke_project,))

        nuke_version = str(nuke.cmds.about(version=True).split(' ', 1)[0])

        # for plugin in self.plugins.mapped_items():
        #     plugin.install(nuke_version)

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

    def add_default_environment(self):
        env = self.add("Default")
        env.version.set("4.0v1")
        self.touch()


class MariEnvironment(Environment):

    version = flow.Param("4.0v1", value_type=Environment.version.related_type).watched()
    license_server = flow.Param('4101@supafarm01')

    def __init__(self, parent, name):
        super(MariEnvironment, self).__init__(parent, name)

    def install_folder_name(self):
        return "TheFoundry/Mari"

    def executable_name(self):
        return 'Bundle/bin/Mari%s.exe' % self.version.get()

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.dirname(os.path.dirname(socket.__file__))
        logging.getLogger('kabaret.smks_studio.nuke').info("  Removing System Python Path: " + python_dir)
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in path
        ]
        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def setup_editor_variable(self, for_rendering):
        self._env['foundry_LICENSE'] = self.license_server.get()
        self._env['MARI'] = self.get_editor()

        self._env['NUKE_NUM_THREAD'] = "%NUMBER_OF_PROCESSORS%"

    def setup(self, context, for_rendering):
        self.setup_python_path()

        # This is to let the TD install their shit. (see smks_studio.flow.organ.organ_procs.nuke.startup.generic_init())
        self.log_env()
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
