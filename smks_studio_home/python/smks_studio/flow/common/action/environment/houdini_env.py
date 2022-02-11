import os
from kabaret import flow
from smks_studio.flow.common.action.environment import EditorEnvironments
from smks_studio.flow.common.action.environment import Environment
from smks_kabaret.values.user_value import CustomizableParam
from smks_kabaret.values.overridable import OverridableComputed


class HoudiniEnvironment(Environment):
    """
    Houdini Environment
    """
    _environments = flow.Parent(2)

    DEFAULT_VERSION = "17.5.460"
    DEFAULT_INSTALL_PATH = r"C:\software\SideEffectsSoftware\houdini\17.5.460"

    version = flow.Param("", value_type=Environment.version.related_type).watched()
    smks_core_path = CustomizableParam(None)
    houdini_project_path = flow.Computed()
    project_tools_path = OverridableComputed()
    user_away_path = flow.Computed()

    def __init__(self, parent, name):
        super(HoudiniEnvironment, self).__init__(parent, name)

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(os.path.join(project.get_tools_path(), "HOUDINI", "SCRIPTS").replace('\\', '/'))
        elif child_value is self.houdini_project_path:
            project = self.root().project()
            self.houdini_project_path.set(os.path.join(project.get_away_path(), 'HoudiniProjects').replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))

        else:
            return super(HoudiniEnvironment, self).compute_child_value(child_value)

    def install_folder_name(self):
        return "SideEffectsSoftware/houdini"

    def executable_name(self):
        return 'houdinifx.exe'

    def setup_editor_variable(self, for_rendering):
        """
        Here we don't use %HOME%/houdini.X.Y/houdini.env but directly env path that point in dcc_script.houdini
        to get the python2.7libs/pythonrc.py and python3.7libs/pythonrc.py
        :param context:
        :param for_rendering:
        :return:
        """
        from smks_studio.flow.common.dcc_scripts.houdini import process, python_panels
        startup_script_path = os.path.dirname(process.__file__)
        python_panel_path = os.path.dirname(python_panels.__file__)
        self._env["HOUDINI_PATH"] = self._env.get("HOUDINI_PATH", "&") + ";" + startup_script_path
        self._env["HOUDINI_PYTHON_PANEL_PATH"] = self._env.get("HOUDINI_PYTHON_PANEL_PATH", "&") + ";" \
            + python_panel_path

    def get_hython(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", "hython.exe"))

    def setup_python_path(self):
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__)))
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path)
        ]

        # This will let houdini exec the pythonrc.py in smks_studio.flow.common.dcc_scripts.houdini.process
        from smks_studio.flow.common.dcc_scripts.houdini import process
        pythonrc_path = os.path.dirname(process.__file__)
        PYTHONPATH.append(os.path.abspath(pythonrc_path))

        smks_core_path = self.smks_core_path.get()
        if not smks_core_path or not os.path.exists(smks_core_path):
            import third_party
            smks_core_path = os.path.dirname(third_party.__file__)
            smks_core_path = os.path.abspath(smks_core_path)

        for path in smks_core_path.split(';'):
            PYTHONPATH.append(os.path.abspath(path))

        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def setup(self, context, for_rendering):
        self.setup_python_path()

        self._env['SMKS_PROJECT_TOOLS_PATH'] = self.project_tools_path.get()
        self._env['SMKS_HOUDINI_PROJECT_PATH'] = self.houdini_project_path.get()

        bank = self.root().project().get_default_bank()
        if bank:
            self._env['STUDIO_LIBRARY_WORKSPACE'] = bank.get_anim_bank_folder_path(create=True)

        # This is to let the TD install their shit.
        # (see smks_studio.flow.common.dcc_scripts.houdini.startup.generic_init())
        super(HoudiniEnvironment, self).setup(context, for_rendering)

    def install(self):
        tools_root = os.environ.get("SUPA_TOOLS_ROOT")


class AddHoudiniEnvironment(flow.Action):
    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    houdini_version = flow.SessionParam("17.5.460")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new houdini environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("Please define the environment name")
            return self.get_result(close=False)

        version = self.houdini_version.get()
        if not version:
            self.message.set("Please define the version of Houdini")
            return self.get_result(close=False)

        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.version.set(str(version))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class HoudiniEnvironments(EditorEnvironments):

    NAMESPACE = "Houdini"
    create_environment = flow.Child(AddHoudiniEnvironment)

    def __init__(self, parent, name):
        super(HoudiniEnvironments, self).__init__(parent, name)
        qualified_type_name = self._mng.get_qualified_type_name(HoudiniEnvironment)
        for name in self.environments.mapped_names():
            self.environments._mapped_types.set_key(name, qualified_type_name)

    def environment_type(self):
        return HoudiniEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        self.touch()
