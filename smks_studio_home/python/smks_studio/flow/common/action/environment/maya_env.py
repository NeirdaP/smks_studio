# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging
import os
import sys

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.values.overridable import OverridableComputed
from smks_kabaret.values.user_value import CustomizableParam
from smks_studio.flow.common.action.environment import (
    EditorEnvironments, Environment
)
from smks_studio.flow.common.action.environment.maya_plugin_env import (
    BCSEnvironment, RenderManEnvironment,
    MayaPlugins
)


class AddMayaEnvironment(SmksAction):
    _environments = flow.Parent()
    environment_name = flow.SessionParam("")  # type: flow.values.Value
    maya_version = flow.SessionParam("Maya2018")  # type: flow.values.Value

    CANCEL, OK = "Cancel", "Create"
    DEFAULT_MESSAGE = "Add a new maya environment:"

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
        env.version.set(str(version))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class MayaEnvironments(EditorEnvironments):
    NAMESPACE = "Maya"
    ICON = "maya"

    create_environment = flow.Child(AddMayaEnvironment)

    def environment_type(self):
        return MayaEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        env.add_plugin("BCS", BCSEnvironment)
        # env.add_plugin("RenderMan", RenderManEnvironment)
        env.is_default.set(True)

        env = self.add("Anim")
        env.add_plugin("BCS", BCSEnvironment)

        env = self.add("Lighting")
        # plug = env.add_plugin("RenderMan", RenderManEnvironment)
        # plug.active.set(True)
        self.touch()


class MayaEnvironment(Environment):
    ICON = "maya"

    _environments = flow.Parent(2)

    DEFAULT_VERSION = "2022"
    version = flow.Param("", value_type=Environment.version.related_type).watched()
    script_root_path = CustomizableParam(r"R:\supamonks\production\homemade_softwares\maya_tools")  # type: flow.values.Value
    users_scripts_path = flow.Param("")  # type: flow.values.Value
    smks_core_path = CustomizableParam(None)
    additional_python_path = CustomizableParam("")
    project_tools_path = OverridableComputed()
    maya_project_path = flow.Computed()
    user_away_path = flow.Computed()

    plugins = flow.Child(MayaPlugins)  # type: MayaPlugins

    def __init__(self, parent, name):
        super(MayaEnvironment, self).__init__(parent, name)
        maya_tools_path = self.script_root_path.get()
        if maya_tools_path is None or not os.path.isdir(maya_tools_path):
            self.script_root_path.revert_to_default()
        if self.version.get():
            self.update_paths()

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(os.path.join(project.get_tools_path(), "MAYA", "SCRIPTS").replace('\\', '/'))
        elif child_value is self.maya_project_path:
            project = self.root().project()
            self.maya_project_path.set(os.path.join(project.get_away_path(), "MayaProjects").replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(MayaEnvironment, self).compute_child_value(child_value)

    def child_value_changed(self, child_value):
        if child_value is self.version and self.version.get():
            self.update_paths()
            return
        return super(MayaEnvironment, self).child_value_changed(child_value)

    def update_paths(self):
        pass

    def install_folder_name(self):
        return "Autodesk/Maya"

    def executable_name(self):
        return 'maya.exe'

    def get_maya_exe(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", 'maya.exe'))

    def get_maya_batch(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", 'mayabatch.exe'))

    def get_maya_render(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", 'render.exe'))

    def get_mayapy(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", 'mayapy.exe'))

    def setup_python_path(self):
        python_path = []

        # This will let maya exec the userSetup.py in smks_studio/flow/common/dcc_scripts/maya/process/userSetup.py
        import smks_studio.flow.common.dcc_scripts.maya.process.startup as maya_startup
        user_setup_path = os.path.dirname(maya_startup.__file__)
        python_path.append(os.path.abspath(user_setup_path))

        smks_core_path = self.smks_core_path.get()
        if not smks_core_path or not os.path.exists(smks_core_path):
            import third_party
            smks_core_path = os.path.dirname(third_party.__file__)
            smks_core_path = os.path.abspath(smks_core_path)

        for path in smks_core_path.split(';'):
            python_path.append(os.path.abspath(path))

        additional_path = self.additional_python_path.get()
        if not isinstance(additional_path, list):
            additional_path = additional_path.split(';')
        for path in additional_path:
            python_path.append(os.path.abspath(path))

        self._env["PYTHONPATH"] = str(';'.join(python_path))

    def setup_editor_variable(self, for_rendering):
        from smks_studio.flow.common.dispatcher.deadline import Deadline

        super(MayaEnvironment, self).setup_editor_variable(for_rendering)
        self._env["MAYA"] = self.get_maya_exe()
        self._env["MAYABATCH"] = self.get_maya_batch()
        self._env["MAYAPY"] = self.get_mayapy()

        try:
            self._env["PROJECT_ASSETS_PATH"] = self.root().project().get_assets_path()
            self._env["PROJECT_SHOTS_PATH"] = self.root().project().get_shots_path()
        except (AttributeError, NotImplementedError):
            pass
        self._env["PROJECT_PATH"] = self.root().project().path()

        #
        # CONFIGURE MAYA ENV VARS
        script_root_path = self.get_value(self.script_root_path)
        self._env["MAYA_FILE_ICON_PATH"] = script_root_path + "/Icons"
        self._env["MAYA_PLUG_IN_PATH"] = script_root_path + "/Plugins"
        self._env["MAYA_MRFM_SHOW_CUSTOM_SHADERS"] = '1'
        self._env["MI_CUSTOM_SHADER_PATH"] = script_root_path + "/include"
        self._env["MI_LIBRARY_PATH"] = script_root_path + "/lib"
        self._env["XBMLANGPATH"] = script_root_path + "/Icons"

        self._env["MAYA_DISABLE_OPENCL"] = '1'
        self._env["MAYA_ENABLE_LEGACY_VIEWPORT"] = '1'

        script_paths = [
            script_root_path + "/Scripts",
            script_root_path + "/AE",
            script_root_path + "/Scripts/others",
        ]
        dispatcher = self.root().project().dispatcher()
        if isinstance(dispatcher, Deadline):
            script_paths.append(dispatcher.get_maya_plugin_path())

        self._env["MAYA_SCRIPT_PATH"] = ';'.join(script_paths)
        if int(self.get_value(self.version)) >= 2018:
            self._env["QT_API"] = "pyside2"

    def setup(self, context, for_rendering):
        self.setup_python_path()

        self._env["SMKS_PROJECT_TOOLS_PATH"] = self.project_tools_path.get()
        self._env["SMKS_MAYA_PROJECT_PATH"] = self.maya_project_path.get()
        if self.users_scripts_path.get():
            self._env["SMKS_SCRIPTS_PATH"] = self.users_scripts_path.get()

        bank = self.root().project().get_default_bank()
        if bank:
            self._env["STUDIO_LIBRARY_WORKSPACE"] = bank.get_anim_bank_folder_path(create=True)

        # Maya/Supa tools repo path
        self._env["SUPA_TOOLS_ROOT"] = self.get_value(self.script_root_path)
        super(MayaEnvironment, self).setup(context, for_rendering)

    def install_supa_tools(self, tools=None):
        from smks_studio.flow.common.dcc_scripts.maya.gui.shelf import add_shelf_button
        import maya.cmds as cmds
        import maya.mel as mel
        from supa_tools_install import tool_view, install

        gMainWindow = mel.eval('$_=$gMainWindow')
        kMenu = gMainWindow + "|KabaretMenu"
        if not cmds.menu('KabaretMenu', query=True, exists=True):
            kMenu = cmds.menu("KabaretMenu", parent=gMainWindow, label="-[ K ]-")

        def install_tool(*args):
            tool_view.show() if tool_view else install(None, self.oid(), os.environ.get("KABARET_CONTEXT_OID"))

        cmds.menuItem("OpenSupaTools", parent=kMenu,
                      label="Open SupaTools", command=install_tool)

        import supa_tools_install  # @UnresolvedImport
        logger = logging.getLogger('kabaret.smks_studio.maya')
        logger.info('Install %r' % supa_tools_install.__file__)
        install(self.root().session(), self.oid(),
                                   os.environ.get("KABARET_CONTEXT_OID"))
        logger.info('%r successfully installed' % supa_tools_install.__file__)

    def prepare_supa_tools(self, tools=None):
        import maya.utils  # @UnresolvedImport
        import third_party

        tools_root = os.environ.get("SUPA_TOOLS_ROOT")

        if tools is None:
            tools = []

        logger = logging.getLogger('kabaret.smks_studio.maya')
        logger.info("Prepare Supa Tools from {}".format(tools_root))

        logger.info("Installing Supa Tools")
        if not tools_root or not os.path.exists(os.path.join(tools_root, 'supa_tools_install.py')):
            logger.error('%r does not have supa_tools_install.py file' % tools_root)
            return

        third_party.install_smks_core()

        if tools_root is not None and tools_root not in sys.path:
            sys.path.append(tools_root)

        maya.utils.executeDeferred(self.install_supa_tools)

        import supa_tools_install  # @UnresolvedImport

        try:
            if os.getenv(self.SMKS_RENDER_ENV) or maya.cmds.about(batch=True):
                supa_tools_install.install_env(["render"])
            else:
                supa_tools_install.install_env()
        except Exception as e:
            import traceback
            traceback.print_exc()

    def install(self):
        import maya.utils  # @UnresolvedImport

        logger = logging.getLogger('kabaret.smks_studio.maya')
        maya_project = self.maya_project_path.get()
        logger.info("Maya Project: %s" % maya_project)
        if os.path.isdir(maya_project):
            maya.mel.eval('setProject("%s")' % maya_project)

        try:
            self.prepare_supa_tools()
        except Exception as e:
            import traceback
            logger.error("Cannot use Supa Tools: {}".format(e))
            traceback.print_exc()

        maya_version = str(maya.cmds.about(version=True).split(' ', 1)[0])

        logger.info("Installing plugins from Maya Environment...")
        for plugin in ['AbcImport', ]:
            if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
                logger.info("Loading Maya plugin: {}".format(plugin))
                maya.cmds.loadPlugin(plugin)
        for plugin in self.plugins.mapped_items():
            logger.info("Loading Maya plugin: {}".format(plugin.name()))
            try:
                plugin.install(maya_version)  # We get the maya version
            except NotImplementedError:
                logger.warning("Invalid plugin {}".format(plugin.name()))

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Maya ASCII %(version)s scene\n" \
            "//Name: %(name)s\n" \
            "//Last modified: %(date)s\n" \
            "//Codeset: 1252\n" \
            "requires maya \"%(version)s\";\n" \
            "currentUnit -l centimeter -a degree -t pal;\n" \
            "fileInfo \"application\" \"maya\";\n" \
            "fileInfo \"product\" \"Maya %(version)s\";\n" \
            "fileInfo \"version\" \"%(version)s\";\n"
        file_content = file_content % dict(
            version=self.get_value(self.version),
            name=filename,
            date=datetime.datetime.now().isoformat().replace('T', ' '),
        )
        return file_content

    def add_plugin(self, name, type):
        return self.plugins.add(name, type)

    def status(self):
        plugins_valid = []
        plugins_status = []
        for plugin in self.plugins.mapped_items():
            valid, status = plugin.status(str(self.get_value(self.version)))
            plugins_valid.append(valid)
            plugins_status.append(plugin.name() + ": " + status)
        ok, status_message = super(MayaEnvironment, self).status()
        return (ok and all(plugins_valid)), '\n'.join(["Maya: " + status_message] + plugins_status)

    def copy(self, other_env):
        super(MayaEnvironment, self).copy(other_env)
        self.script_root_path.set(other_env.script_root_path.get())
        self.additional_python_path.set(other_env.additional_python_path.get())
        self.plugins.clear()
        for plugin in other_env.plugins.mapped_items():
            self_plugin = self.plugins.add(plugin.name(), plugin.__class__)
            try:
                self_plugin.copy(plugin)
            except Exception as e:
                print("Copy", plugin, "failed:", e)

    def get_version(self):
        return self.version.get()
