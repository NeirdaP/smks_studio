import logging
import os
from kabaret import flow
from smks_studio.flow.common.action.environment import EditorEnvironments
from smks_studio.flow.common.action.environment import Environment
from smks_kabaret.values.user_value import CustomizableParam


class HoudiniEnvironment(Environment):
    """
    Houdini Environment
    """
    _environments = flow.Parent(2)

    DEFAULT_VERSION = "19.5.569"
    DEFAULT_INSTALL_PATH = r"C:\software\SideEffectsSoftware\houdini\19.5.569"

    version = flow.Param("", value_type=Environment.version.related_type).watched()
    smks_core_path = CustomizableParam(None)

    def __init__(self, parent, name):
        super(HoudiniEnvironment, self).__init__(parent, name)

    def install_folder_name(self):
        return ["SideEffectsSoftware/houdini", "Side Effects Software/Houdini"]

    def executable_name(self):
        return 'houdinifx.exe'

    def setup_editor_variable(self, for_rendering):
        """
        Here we don't use %HOME%/houdini.X.Y/houdini.env but directly env path that point in dcc_script.houdini
        to get the python2.7libs/pythonrc.py and python3.7libs/pythonrc.py
        :param for_rendering:
        """
        from smks_studio.flow.common.dcc_scripts.houdini import process, python_panels

        startup_script_path = os.path.dirname(process.__file__)
        python_panel_path = os.path.dirname(python_panels.__file__)

        # Add kabaret python2.7libs and python3.7libs paths so houdini can find pythonrc.py
        # (which is launched by houdini at startup)

        self._env["HOUDINI_PATH"] = self._env.get("HOUDINI_PATH", "&") + ";" + startup_script_path + ';L:/DEV/houdini_pipe_hda/'

        # abc reading error: https://www.sidefx.com/forum/topic/44539/#post-199658
        self._env["HOUDINI_ACCESS_METHOD"] = "2"
        # Add kabaret context python panel path so houdini can find it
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
        self.install_user_pref()

        # This is to let the TD install their shit.
        # (see smks_studio.flow.common.dcc_scripts.houdini.startup.generic_init())
        super(HoudiniEnvironment, self).setup(context, for_rendering)

    def install_user_pref(self):
        """
        Copy user preferences from smks_studio.flow.common.dcc_scripts.houdini.preferences
        in houdini user preference directory
        This provides presets in Houdini to export file caches in the pipeline
        """
        from smks_studio.utils.file import copy_folder, UPDATE_IF_EXISTS
        from smks_studio.flow.common.dcc_scripts.houdini import preferences
        from smks_studio.utils.file import get_user_folder
        version = ".".join(self.version.get().split(".")[:2])
        houdini_folder = "houdini{}".format(version)
        smks_user_pref_dir = os.path.join(os.path.dirname(preferences.__file__), houdini_folder)

        logger = logging.getLogger("kabaret.smks_studio.houdini")

        if os.path.exists(smks_user_pref_dir):
            logger.debug("Installing {} user preferences".format(houdini_folder))
            houdini_user_pref_dir = get_user_folder("Documents/{}".format(houdini_folder))
            copy_folder(smks_user_pref_dir, houdini_user_pref_dir, logger=logger.debug, if_exists_behavior=UPDATE_IF_EXISTS)

    def install(self):
        pass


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
    ICON = "houdini"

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
