import logging
import os
import shutil
import site
import sys

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.values.user_value import CustomizableParam, CustomizableValue
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.action.environment import (
    Environment, PluginEnvironment, PluginEnvironments
)


class CustomPluginEnvironment(PluginEnvironment):
    plugin_root = flow.Param('M:/fabLibrary/TD/Maya/PLUGINS/')  # type: flow.values.Value
    plugin_version = flow.Param('')  # type: flow.values.Value
    plugin_module = flow.Param('module.mll')  # type: flow.values.Value

    def __init__(self, parent, name):
        super(CustomPluginEnvironment, self).__init__(parent, name)
        self._plugin_version = str(self.plugin_version.get())
        self._plugin_root = os.path.join(self.plugin_root.get(), self._plugin_version)

    def get_path(self, filename):
        path = os.path.join(self._plugin_root, filename)
        if not os.path.exists(path):
            logger = logging.getLogger('kabaret.organ.maya')
            logger.debug("/!\\ The path %r does not exist /!\\ " % path)
            return ''
        return path.replace('\\', '/')

    def _get_mll_paths(self, maya_version):
        module_filename = self.plugin_module.get()
        paths = [
            self.get_path(module_filename),
            self.get_path("plugin/{}/win64/{}".format(maya_version, module_filename)),
            self.get_path("plugin/win64/{}/".format(maya_version, module_filename)),
            self.get_path("plug-ins/win64/{}/".format(maya_version, module_filename)),
            self.get_path("plug-ins/maya{}_win/".format(maya_version, module_filename)),
            self.get_path("plug-ins/{}/{}".format(maya_version, module_filename)),
            self.get_path("plug-ins/" + module_filename),
            self.get_path("plugins/" + module_filename),
            self.get_path("plugin/" + module_filename),
        ]
        return filter(lambda x: bool(x), paths)

    def _install_plugin(self, maya_version):
        self._plugin_version = str(self.plugin_version.get())
        self._plugin_root = os.path.join(self.plugin_root.get(), self._plugin_version)

        self.add_environment_path("PYTHONPATH", self.get_path("python"))
        self.add_environment_path("XBMLANGPATH", self.get_path("icons"))
        self.add_environment_path("MAYA_SCRIPT_PATH", self.get_path("scripts"))
        self.add_environment_path("PYTHONPATH", self.get_path("scripts"))
        sys.path.append(self.get_path("scripts"))

        for path in self._get_mll_paths(maya_version):
            logging.getLogger('kabaret.organ.maya').info("Plugin found: %r" % path)
            self.add_environment_path("MAYA_MODULE_PATH", os.path.dirname(path))
            self.add_environment_path("MAYA_PLUG_IN_PATH", os.path.dirname(path))

    def _load_plugin(self, maya_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)
        module_filename = self.plugin_module.get()

        if module_filename:
            self.load_plugin(module_filename)

            userSetup = os.path.join(plugin_root, 'scripts/userSetup.py')
            if userSetup and os.path.isfile(userSetup):
                logging.getLogger('kabaret.organ.maya').debug("Execute %r" % userSetup)

                try:
                    exec(open(userSetup).read(), locals(), globals())
                except:
                    import traceback
                    traceback.print_exc()

    def status(self, maya_version):
        self._plugin_version = str(self.plugin_version.get())
        self._plugin_root = os.path.join(self.plugin_root.get(), self._plugin_version)
        module_filename = self.plugin_module.get()

        if not self._plugin_root or not os.path.exists(self._plugin_root):
            return False, "Cannot find {}".format(self._plugin_root)

        paths = list(self._get_mll_paths(maya_version))
        if not paths:
            return False, "Cannot find %r or scripts folder" % module_filename
        return True, "Ready (Directory: %s)" % paths[0]

    def copy(self, other_env):
        super(CustomPluginEnvironment, self).copy(other_env)
        self.plugin_root.set(other_env.plugin_root.get())
        self.plugin_version.set(other_env.plugin_version.get())
        self.plugin_module.set(other_env.plugin_module.get())


class VrayEnvironment(PluginEnvironment):
    vray_root = flow.Param('')  # type: flow.values.Value
    local_vray_root = flow.Param('C:/software/_OFFICIALVRAY')  # type: flow.values.Value
    vray_version = CustomizableParam("43000")  # type: CustomizableValue
    custom_plugins_path = flow.Param('T:/TOOLZ/vray/custom_plugins')  # type: flow.values.Value

    def get_vray_dir(self, maya_version):
        vray_build = self.vray_version.get()
        vray_dir = os.path.join(self.local_vray_root.get(), 'vray_adv_%s_maya%s_x64' % (vray_build, maya_version))
        if os.path.exists(vray_dir):
            return vray_dir
        vray_dir = os.path.join(self.vray_root.get(), 'vray_adv_%s_maya%s_x64' % (vray_build, maya_version))
        return vray_dir

    def _install_plugin(self, maya_version):
        import maya.utils

        if self.vray_version.has_been_overridden():
            logging.getLogger('kabaret.organ.maya').warning("/!\\ You overrode Vray Environment/!\\ ")

            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ You overrode Vray Environment/!\\\\')"
            )

        vray_dir = self.get_vray_dir(maya_version)
        try:
            vray_version = int(self.vray_version.get())
        except:
            vray_version = 43000

        def get_vray_path(vray_filename):
            path = os.path.join(vray_dir, vray_filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return str(path)

        self.add_environment_path("MAYA_RENDER_DESC_PATH", get_vray_path("maya_root/bin/rendererDesc"))
        prefix = '' if vray_version >= 40000 else "_x64"

        os.environ['VRAY_FOR_MAYA%s_MAIN%s' % (maya_version, prefix)] = get_vray_path("maya_vray")
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS%s' % (maya_version, prefix),
                                  get_vray_path("maya_vray/vrayplugins"))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS%s' % (maya_version, prefix), self.custom_plugins_path.get())
        self.add_environment_path('VRAY_TOOLS_MAYA%s%s' % (maya_version, prefix), get_vray_path("vray/bin"))
        self.add_environment_path('VRAY_OSL_PATH_MAYA%s%s' % (maya_version, prefix), get_vray_path("vray/opensl"))
        self.add_environment_path("VRAY_AUTH_CLIENT_FILE_PATH", self.vray_root.get())

        self.add_environment_path("PATH", get_vray_path("maya_root/bin").replace('/', '\\') + ';'
                                  + get_vray_path("maya_vray/bin").replace('/', '\\'))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_vray_path('maya_vray/plug-ins'))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_vray_path("maya_vray/scripts"))
        self.add_environment_path("XBMLANGPATH", get_vray_path("maya_vray/icons"))
        self.add_environment_path("PYTHONPATH", get_vray_path("maya_vray/scripts"))
        # self.add_environment_path("MAYA_MODULE_PATH", get_vray_path("maya_root/modules"))
        os.environ["VRAY_PATH"] = get_vray_path("maya_vray/bin")
        self.add_environment_path('VRAY_TOOLS_MAYA%s%s' % (maya_version, prefix), get_vray_path("maya_vray/bin"))
        self.add_environment_path("VRAY_PLUGINS", get_vray_path("maya_vray/vrayplugins"))

        sys.path.append(get_vray_path("maya_vray/scripts"))

    def _load_plugin(self, maya_version):
        self.load_plugin("vrayformaya")

    def status(self, editor_version):
        vray_build = self.vray_version.get()
        vray_dir = self.get_vray_dir(editor_version)

        if not vray_dir or not os.path.exists(vray_dir):
            return False, "Cannot find {}".format(vray_dir)

        def get_vray_path(vray_filename):
            path = os.path.join(vray_dir, vray_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_vray_path("maya_vray"):
            return False, "Cannot find {}".format(get_vray_path("maya_vray"))
        return True, "Ready (Directory: {})".format(vray_dir)

    def copy(self, other_env):
        super(VrayEnvironment, self).copy(other_env)
        self.vray_root.set(other_env.vray_root.get())
        self.local_vray_root.set(other_env.local_vray_root.get())
        self.vray_version.set(other_env.vray_version.get())
        self.custom_plugins_path.set(other_env.custom_plugins_path.get())


class MayaUSDVersionChoiceValue(SmksChoiceValue):
    usd_env = flow.Parent()  # type: MayaUSDEnvironment

    def choices(self):
        maya_usd_root_path = self.usd_env.get_maya_usd_root_path()
        found_versions = []
        if os.path.exists(maya_usd_root_path):
            found_versions = os.listdir(maya_usd_root_path)
        if self.get() not in found_versions:
            found_versions.append(self.get())
        return found_versions


class MayaUSDEnvironment(PluginEnvironment):
    maya_env = flow.Parent(2)  # type: MayaEnvironment
    maya_usd_root = flow.Param(r"C:\Program Files\Autodesk\MayaUSD\Maya{}").ui(hidden=True)
    maya_usd_version = flow.Param("", MayaUSDVersionChoiceValue)

    def get_maya_usd_root_path(self):
        maya_version = self.maya_env.get_version()
        return self.maya_usd_root.get().format(maya_version)

    def get_maya_usd_version_path(self):
        return "{}/{}".format(self.get_maya_usd_root_path(), self.maya_usd_version.get())

    def _install_plugin(self, maya_version):
        # Remove integrated usd
        for key, value in list(os.environ.items()):
            if "mayausd" in value.lower():
                if ';' in value:
                    new_value = []
                    for v in value.split(';'):
                        if "mayausd" not in v.lower() and os.path.isdir(v):
                            new_value.append(v)
                    os.environ[key] = ';'.join(new_value)
                else:
                    del os.environ[key]

        sys.path = [p for p in sys.path if "mayausd" not in p.lower()]

        # Add our own paths back
        self.add_environment_paths("PATH", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib",
            self.get_maya_usd_version_path() + "/mayausd/USD3/bin",
            self.get_maya_usd_version_path() + "/mayausd/USD3/lib",
            self.get_maya_usd_version_path() + "/mayausd/USD3/plugin/usd"
        ])
        self.add_environment_paths("PYTHONPATH", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/scripts",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/python",
            self.get_maya_usd_version_path() + "/mayausd/USD3/lib/python",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/scripts"
        ])

        self.add_environment_paths("MAYA_SCRIPT_PATH", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/scripts",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/scripts",
            self.get_maya_usd_version_path() + "/mayausd/USD3/lib/python",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/python"
        ])

        self.add_environment_paths("PXR_USD_WINDOWS_DLL_PATH", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib",
            self.get_maya_usd_version_path() + "/mayausd/USD3/bin",
            self.get_maya_usd_version_path() + "/mayausd/USD3/lib",
            self.get_maya_usd_version_path() + "/mayausd/USD3/plugin/usd"
        ])

        self.add_environment_paths("XBMLANGPATH", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/icons",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/icons"
        ])

        self.add_environment_paths("PXR_MTLX_STDLIB_SEARCH_PATHS", [
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/libraries",
            self.get_maya_usd_version_path() + "/mayausd/USD3/libraries"
        ])

        self.add_environment_path(
            "MAYA_PLUG_IN_PATH",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/plugin"
        )

        self.add_environment_path(
            "MAYA_PLUG_IN_RESOURCE_PATH",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/resources"
        )

        self.add_environment_path(
            "MAYAUSD_LIB_LOCATION",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib"
        )

        self.add_environment_path(
            "MAYA_PRESET_PATH",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/plugin/adsk/presets"
        )

        self.add_environment_path(
            "PXR_PLUGINPATH_NAME",
            self.get_maya_usd_version_path() + "/mayausd/MayaUSD3/lib/usd"
        )

        self.add_environment_path(
            "USD_LOCATION",
            self.get_maya_usd_version_path() + "/mayausd/USD3/")

    def _load_plugin(self, maya_version):
        self.load_plugin("mayaUsdPlugin")

    def status(self, editor_version):
        maya_usd_version_path = self.get_maya_usd_version_path()

        if not maya_usd_version_path or not os.path.exists(maya_usd_version_path):
            return False, "Cannot find {}".format(maya_usd_version_path)

        return True, "Ready (Directory: {})".format(maya_usd_version_path)


class MGearEnvironment(PluginEnvironment):
    mgear_root = flow.Param(r"C:\software\mgear")
    mgear_version = flow.Param("4.2.2")

    def _install_plugin(self, maya_version):
        self.add_environment_path("PYTHONPATH", self.get_scripts_path())
        self.add_environment_path("MAYA_PLUG_IN_PATH", self.get_plugins_path(maya_version))
        self.add_environment_path("XBMLANGPATH", self.get_icons_path())
        self.add_environment_path("MAYA_SCRIPT_PATH", self.get_scripts_path())
        self.add_environment_path("MGEAR_MODULE_PATH", self.get_plugin_root_path())
        self.add_environment_path("MAYA_MODULE_PATH", self.get_plugin_root_path())

    def get_plugin_root_path(self):
        return "{}/{}/{}".format(self.mgear_root.get(), self.mgear_version.get(), "release")

    def get_plugins_path(self, maya_version):
        return "{}/platforms/{}/windows/x64/plug-ins".format(self.get_plugin_root_path(), maya_version)

    def get_icons_path(self):
        return "{}/icons".format(self.get_plugin_root_path())

    def get_scripts_path(self):
        return "{}/scripts".format(self.get_plugin_root_path())

    def _load_plugin(self, maya_version):
        self.load_plugin("mgear_solvers")
        self.load_plugin("weightDriver")
        self.execute_plugin_user_setup()

    def execute_plugin_user_setup(self):
        import maya
        user_setup_file = self.get_user_setup_path()
        with open(user_setup_file, 'r') as file:
            maya.utils.executeDeferred(file.read())

    def get_user_setup_path(self):
        return "{}/userSetup.py".format(self.get_scripts_path())


class BiomesPlugin(PluginEnvironment):
    _plugins = flow.Parent()
    biomes_root = flow.Param(r"C:\software\biomes")
    biomes_version = flow.Param("1.0.0")

    def _install_plugin(self, maya_version):
        self.add_environment_path("PYTHONPATH", self.get_scripts_path())
        self.add_environment_path("MAYA_PLUG_IN_PATH", self.get_plugins_path(maya_version))
        self.add_environment_path("XBMLANGPATH", self.get_icons_path())
        print("AAAAAAAAAAAA")
        print(self.get_icons_path())
        print("IYYYYYYYY")
        print(os.environ["XBMLANGPATH"])
        self.add_environment_path("MAYA_SCRIPT_PATH", self.get_scripts_path())
        self.add_environment_path("MAYA_MODULE_PATH", self.get_plugin_root_path())
        self.add_environment_path("BIFROST_LIB_CONFIG_FILES", self.get_lib_config_path())

    def get_lib_config_path(self):
        biomes_bifrost_version = self.get_biomes_bifrost_version_from_kabaret_bifrost_version()
        return "{}/biomes/files/bifrost/{}/plugin_config.json".format(
            self.get_plugin_root_path(),
            biomes_bifrost_version
        )

    def get_biomes_bifrost_version_from_kabaret_bifrost_version(self):
        kabaret_bifrost_version = None
        biomes_bifrost_version = "2.3.1"
        kabaret_plugins = self._plugins.mapped_items()
        for plugin in kabaret_plugins:
            if isinstance(plugin, BifrostEnvironment):
                kabaret_bifrost_version = plugin.bifrost_version.get()
        if kabaret_bifrost_version:
            if int(kabaret_bifrost_version.replace(".", "")) > int(biomes_bifrost_version.replace(".", "")):
                biomes_bifrost_version = "2.7.1"
        return biomes_bifrost_version

    def _load_plugin(self, maya_version):
        self.load_plugin("biomes")

    def execute_plugin_user_setup(self):
        import maya
        user_setup_file = self.get_user_setup_path()
        with open(user_setup_file, 'r') as file:
            maya.utils.executeDeferred(file.read())

    def get_plugin_root_path(self):
        return "{}/{}".format(self.biomes_root.get(), self.biomes_version.get())

    def get_scripts_path(self):
        return self.get_plugin_root_path()

    def get_plugins_path(self, maya_version):
        return "{}/biomes/plugins/maya/plug-ins".format(self.get_plugin_root_path())

    def get_icons_path(self):
        return "{}/biomes/plugins/maya/icons".format(self.get_plugin_root_path())

    def get_user_setup_path(self):
        return "{}/plugins/maya/scripts/userSetup.py".format(self.get_scripts_path())


class ArnoldEnvironment(PluginEnvironment):
    arnold_root = flow.Param(r'C:\software\Autodesk')  # type: flow.values.Value
    local_arnold_root = flow.Param(r'C:\software\Autodesk')  # type: flow.values.Value
    arnold_version = CustomizableParam("MtoA-5.3.2")  # type: CustomizableValue
    custom_plugins_path = flow.Param("")  # type: flow.values.Value
    old_path = flow.Param("").ui(editable=False)

    def __init__(self, parent, item):
        super(ArnoldEnvironment, self).__init__(parent, item)
        arnold_path = self.old_path.get()
        if arnold_path and os.path.isdir(arnold_path):
            shutil.move(arnold_path, arnold_path.replace(".old", ""))

    def get_arnold_dir(self, maya_version):
        arnold_build = self.arnold_version.get()
        arnold_dir = os.path.join(self.local_arnold_root.get(), '{}-{}'.format(arnold_build, maya_version))
        if os.path.exists(arnold_dir):
            return arnold_dir
        arnold_dir = os.path.join(self.arnold_root.get(), '{}-{}'.format(arnold_build, maya_version))
        return arnold_dir

    def _install_plugin(self, maya_version):
        import maya.utils

        if self.arnold_version.has_been_overridden():
            logging.getLogger('kabaret.smks_studio.maya').warning("/!\\ You overrode Arnold Environment/!\\ ")

            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ You overrode Arnold Environment/!\\\\')"
            )

        arnold_dir = self.get_arnold_dir(maya_version)

        if not arnold_dir or not os.path.isdir(arnold_dir):
            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ Arnold is not available at {}/!\\\\')".format(arnold_dir)
            )

        def get_arnold_path(arnold_filename):
            path = os.path.join(arnold_dir, arnold_filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return str(path)

        # remove integrated arnold
        arnold_path = ""

        for key, value in list(os.environ.items()):
            if 'arnold' in value.lower():
                if ';' in value:
                    new_value = []
                    for path in value.split(';'):
                        if 'arnold' in path.lower() and "bifrost" not in path.lower() and os.path.isdir(path):
                            arnold_path = path
                        else:
                            new_value.append(path)
                    os.environ[key] = ';'.join(new_value)
                else:
                    del os.environ[key]

        sys.path = [p for p in sys.path if 'arnold' not in p.lower() and "bifrost" not in p.lower()]

        if arnold_path:
            self.old_path.set(arnold_path + ".old")
            # shutil.move(arnold_path, arnold_path + ".old")

        self.add_environment_path("MAYA_RENDER_DESC_PATH", get_arnold_path(""))

        self.add_environment_path("PATH", get_arnold_path("bin"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_arnold_path('plug-ins'))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_arnold_path("scripts/mtoa/mel"))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_arnold_path("scripts"))
        self.add_environment_path("XBMLANGPATH", get_arnold_path("icons"))
        self.add_environment_path("PYTHONPATH", get_arnold_path("scripts"))
        self.add_environment_path("MAYA_PXR_PLUGINPATH_NAME", get_arnold_path("usd"))
        self.add_environment_path("MAYA_PRESET_PATH", get_arnold_path("preset"))
        self.add_environment_path("MAYA_PLUG_IN_RESOURCE_PATH", get_arnold_path("resources"))
        self.add_environment_path("ARNOLD_PLUGIN_PATH", get_arnold_path("shaders"))
        self.add_environment_path("ARNOLD_PLUGIN_PATH", get_arnold_path("procedurals"))

        os.environ["MAYA_CUSTOM_TEMPLATE_PATH"] = get_arnold_path("scripts/mtoa/ui/templates")
        os.environ["MTOA_PATH"] = get_arnold_path("")

        sys.path.append(get_arnold_path("scripts"))

    def _load_plugin(self, maya_version):
        self.load_plugin("mtoa")

    def status(self, editor_version):
        arnold_dir = self.get_arnold_dir(editor_version)

        if not arnold_dir or not os.path.exists(arnold_dir):
            return False, "Cannot find {}".format(arnold_dir)

        def get_arnold_path(arnold_filename):
            path = os.path.join(arnold_dir, arnold_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_arnold_path("plug-ins"):
            return False, "Cannot find {}".format(get_arnold_path("plug-ins"))
        return True, "Ready (Directory: {})".format(arnold_dir)

    def copy(self, other_env):
        super(ArnoldEnvironment, self).copy(other_env)
        self.arnold_root.set(other_env.arnold_root.get())
        self.local_arnold_root.set(other_env.local_arnold_root.get())
        self.arnold_version.set(other_env.arnold_version.get())
        self.custom_plugins_path.set(other_env.custom_plugins_path.get())


class BifrostEnvironment(PluginEnvironment):
    bifrost_root = flow.Param(r"C:\Program Files\Autodesk\Bifrost")  # type: flow.values.Value
    local_bifrost_root = flow.Param(r"C:\Program Files\Autodesk\Bifrost")  # type: flow.values.Value
    bifrost_version = CustomizableParam("2.7.1.0")  # type: CustomizableValue
    custom_plugins_path = flow.Param("")  # type: flow.values.Value

    def get_bifrost_dir(self, maya_version):
        bifrost_build = self.bifrost_version.get()
        bifrost_dir = os.path.join(
            str(self.local_bifrost_root.get()),
            "Maya" + str(maya_version),
            str(bifrost_build),
        )
        if os.path.exists(bifrost_dir):
            return bifrost_dir

    def _install_plugin(self, maya_version):
        import maya.utils

        if self.bifrost_version.has_been_overridden():
            logging.getLogger('kabaret.smks_studio.maya').warning("/!\\ You overwrote Bifrost Environment/!\\ ")

            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ You overwrote Arnold Environment/!\\\\')"
            )

        bifrost_dir = self.get_bifrost_dir(maya_version)

        def get_bifrost_path(bifrost_file_name):
            path = os.path.join(bifrost_dir, bifrost_file_name)
            if not os.path.exists(path):
                logging.getLogger("kabaret.smks_studio.maya").debug("/!\\ The path %r does not exist /!\\ " % path)
                return ""

            return str(path)

        # remove integrated bifrost
        for key, value in list(os.environ.items()):
            if "bifrost" in value.lower():
                if ";" in value:
                    new_value = []
                    for v in value.split(";"):
                        # Keep non bifrost related paths, and also keep any biomes path
                        if "bifrost" not in v.lower() or "biomes" in v.lower():
                            new_value.append(v)
                    os.environ[key] = ";".join(new_value)
                else:
                    del os.environ[key]

        sys.path = [p for p in sys.path if 'bifrost' not in p.lower()]
        self.add_environment_path("MAYA_MODULE_PATH", get_bifrost_path(bifrost_dir))

        self.add_environment_path("PATH", get_bifrost_path("vnn/bin"))
        self.add_environment_path("PATH", get_bifrost_path("bifrost/bin"))
        self.add_environment_path("PATH", get_bifrost_path("bifrost/thirdparty/bin"))
        self.add_environment_path("PATH", get_bifrost_path("packs/usd_pack/0.21.11-ad1/thirdparty/bin"))

        self.add_environment_path("MAYA_PLUG_IN_PATH", get_bifrost_path("vnn/plug-ins"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_bifrost_path("bifrost/plug-ins"))

        self.add_environment_path("MAYA_SCRIPT_PATH", get_bifrost_path("vnn/scripts"))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_bifrost_path("bifrost/scripts"))

        self.add_environment_path("MAYA_CONTENT_PATH", get_bifrost_path("bifrost/examples/Bifrost_Fluids"))

        self.add_environment_path("XBMLANGPATH", get_bifrost_path("bifrost/icons"))
        self.add_environment_path("XBMLANGPATH", get_bifrost_path("vnn/icons"))

        self.add_environment_path("PYTHONPATH", get_bifrost_path("bifrost/scripts"))
        self.add_environment_path("PYTHONPATH", get_bifrost_path("vnn/scripts"))
        self.add_environment_path("PYTHONPATH", get_bifrost_path("bifrost/python/site-packages"))

        self.add_environment_path("MAYA_PLUG_IN_RESOURCE_PATH", get_bifrost_path("bifrost/resources"))
        self.add_environment_path("MAYA_PLUG_IN_RESOURCE_PATH", get_bifrost_path("vnn/resources"))

        self.add_environment_path("MAYA_PRESET_PATH", get_bifrost_path("bifrost/presets"))
        self.add_environment_path("MAYA_PRESET_PATH", get_bifrost_path("vnn/presets"))

        self.add_environment_path("BIFROST_LIB_CONFIG_FILES", get_bifrost_path("bifrost/resources/plugin_config.json"))
        self.add_environment_path("BIFROST_LIB_CONFIG_FILES", get_bifrost_path("bifrost/packs/packs_plugin_config.json"))

        self.add_environment_path("BIFROST_LOCATION", get_bifrost_path("bifrost"))

        self.add_environment_path("MAYA_MODULE_UI_WORKSPACE_PATH", get_bifrost_path("bifrost/resources/workspaces"))

        self.add_environment_path("MAYA_TOOLCLIPS_PATH", get_bifrost_path("bifrost/resources/toolclips"))

        self.add_environment_path("VNN_PLUGIN_LOCATION", get_bifrost_path("vnn"))

        self.add_environment_path("MAYA_PRESET_PATH", get_bifrost_path("bifrost/presets"))

        for arnold_version in os.listdir(get_bifrost_path("bifrost")):
            self.add_environment_path("ARNOLD_PLUGIN_PATH", get_bifrost_path(os.path.join("bifrost", arnold_version)))

        sys.path.append(get_bifrost_path("vnn/scripts"))
        sys.path.append(get_bifrost_path("bifrost/scripts"))

    def _load_plugin(self, maya_version):
        self.load_plugin("bifrostGraph")

    def status(self, editor_version):
        bifrost_dir = self.get_bifrost_dir(editor_version)
        if not bifrost_dir or not os.path.exists(bifrost_dir):
            return False, "Cannot find {}".format(bifrost_dir)

        def get_bifrost_path(bifrost_file_name):
            path = os.path.join(bifrost_dir, bifrost_file_name)
            if not os.path.exists(path):
                return ''
            return path

        if not get_bifrost_path("bifrost/plug-ins"):
            return False, "Cannot find {}".format(get_bifrost_path("bifrost/plug-ins"))
        return True, "Ready (Directory: {})".format(bifrost_dir)

    def copy(self, other_env):
        super(BifrostEnvironment, self).copy(other_env)
        self.bifrost_root.set(other_env.arnold_root.get())
        self.local_bifrost_root.set(other_env.local_bifrost_root.get())
        self.bifrost_version.set(other_env.bifrost_version.get())
        self.custom_plugins_path.set(other_env.custom_plugins_path.get())


class RenderManEnvironment(PluginEnvironment):
    """
    Plugin to load Pixar render engine RenderMan

    RenderMan should be installed into two folders, one including core files
    "RenderManProServer" and another including maya plugin files "RenderManForMaya"
    It configure env variables to make the plugin available into Maya and make
    RenderMan renderer work
    """

    renderman_version = CustomizableParam('24.4')  # type: CustomizableValue
    license_path = CustomizableParam(r"")

    # custom_plugins_path = flow.Param('T:/TOOLZ/vray/custom_plugins')

    def get_renderman_dir(self, maya_version):
        from smks_studio.utils.file import find_program_folder
        sub_folder = "Pixar/RenderManProServer-{}".format(self.renderman_version.get())
        return find_program_folder(sub_folder)

    def get_renderman_for_maya_dir(self, maya_version):
        from smks_studio.utils.file import find_program_folder
        sub_folder = "Pixar/RenderManForMaya-{}".format(self.renderman_version.get())
        return find_program_folder(sub_folder)

    def _check_override(self):
        try:
            import maya.utils
            if self.renderman_version.has_been_overridden():
                logger = logging.getLogger('kabaret.smks_studio.maya')
                logger.warning("/!\\ You overrode Vray Environment/!\\ ")

                maya.utils.executeDeferred(
                    "import maya.cmds as cmds\n"
                    "cmds.confirmDialog(title='Confirm', icon='warning',"
                    "message='/!\\\\ You overrode RenderMan Environment/!\\\\')"
                )
        except ImportError:
            pass

    def _configure_python_libs(self, render_man_dir):
        logger = logging.getLogger('kabaret.smks_studio.maya')

        rman_python_dir = "lib/{}/Lib/site-packages"
        if sys.version[0] == "3":
            if sys.version[2] == "7":
                rman_python_dir = rman_python_dir.format("Python3.7")
            else:
                rman_python_dir = rman_python_dir.format("Python3.9")
        else:
            rman_python_dir = rman_python_dir.format("Python2.7")
        rman_python_dir = os.path.join(render_man_dir, rman_python_dir)

        if not os.path.exists(rman_python_dir):
            logger.debug("/!\\ The path %r does not exist /!\\ " % rman_python_dir)

        site.addsitedir(rman_python_dir)

    @classmethod
    def _check_path(cls, root_folder, rman_filename):
        """
        Check a RenderMan path, return empty string if not exists and the
        path otherwise
        """
        path = os.path.join(root_folder, rman_filename)
        if not os.path.exists(path):
            logging.getLogger('kabaret.smks_studio.maya').debug(
                "/!\\ The path %r does not exist /!\\ " % path
            )
            return ''
        return str(path)

    def _install_plugin(self, maya_version):
        self._check_override()

        render_man_dir = self.get_renderman_dir(maya_version)
        render_man_maya_dir = self.get_renderman_for_maya_dir(maya_version)

        os.environ["RMANTREE"] = self._check_path(render_man_dir, "")
        os.environ["RFMTREE"] = self._check_path(render_man_maya_dir, "")

        self._configure_python_libs(render_man_dir)

        self.add_environment_path(
            "PATH",
            self._check_path(render_man_dir, "bin") + ';'
            + self._check_path(render_man_dir, "lib") + ';'
            + self._check_path(render_man_maya_dir, "lib/{}".format(maya_version))
        )
        self.add_environment_path("MAYA_PLUG_IN_PATH", self._check_path(render_man_maya_dir, "plug-ins"))
        self.add_environment_path("MAYA_SCRIPT_PATH", self._check_path(render_man_maya_dir, "scripts"))
        self.add_environment_path("XBMLANGPATH", self._check_path(render_man_maya_dir, "icons"))
        self.add_environment_path("PYTHONPATH", self._check_path(render_man_maya_dir, "scripts"))
        self.add_environment_path("MAYA_MODULE_PATH", self._check_path(render_man_maya_dir, "modules"))
        self.add_environment_path("PIXAR_LICENSE_FILE", self.license_path.get())

        sys.path.append(self._check_path(render_man_maya_dir, "scripts"))

    def _load_plugin(self, maya_version):
        self.load_plugin("RenderMan_for_Maya")

    def status(self, editor_version):
        rman_version = self.renderman_version.get()
        rman_dir = self.get_renderman_dir(editor_version)
        maya_dir = self.get_renderman_for_maya_dir(editor_version)

        if not rman_dir or not os.path.exists(rman_dir):
            return False, "Cannot find {}".format(rman_dir)
        if not maya_dir or not os.path.exists(maya_dir):
            return False, "Cannot find {}".format(maya_dir)

        lib_file = os.path.join(maya_dir, "lib", str(editor_version), "rfm.mll")
        if not os.path.isfile(lib_file):
            return False, "Cannot find {}".format(lib_file)

        return True, "Ready (Directory: {})".format(maya_dir)

    def copy(self, other_env):
        super(RenderManEnvironment, self).copy(other_env)
        self.renderman_version.set(other_env.renderman_version.get())


class VrayNextEnvironment(VrayEnvironment):
    vray_version = CustomizableParam("43000")

    def _install_plugin(self, maya_version):
        import maya.utils

        if self.vray_version.has_been_overridden():
            logging.getLogger('kabaret.organ.maya').warning("/!\\ You overrode Vray Environment/!\\ ")

            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ You overrode Vray Environment/!\\\\')"
            )

        vray_dir = self.get_vray_dir(maya_version)

        def get_vray_path(vray_filename):
            path = os.path.join(vray_dir, vray_filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        self.add_environment_path("MAYA_RENDER_DESC_PATH", get_vray_path("maya_root/bin/rendererDesc"))
        os.environ['VRAY_FOR_MAYA%s_MAIN' % (maya_version,)] = get_vray_path("maya_vray")
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,),
                                  get_vray_path("maya_vray/vrayplugins"))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,), self.custom_plugins_path.get())
        self.add_environment_path("VRAY_PLUGINS", get_vray_path("maya_vray/vrayplugins"))

        self.add_environment_path('VRAY_TOOLS_MAYA%s' % (maya_version,), get_vray_path("vray/bin"))
        self.add_environment_path('VRAY_OSL_PATH_MAYA%s' % (maya_version,), get_vray_path("vray/opensl"))
        self.add_environment_path("VRAY_AUTH_CLIENT_FILE_PATH", self.vray_root.get())

        self.add_environment_path("PATH", get_vray_path("maya_root/bin").replace('/', '\\') + ';' +
                                  get_vray_path("maya_vray/bin").replace('/', '\\'))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_vray_path('maya_vray/plug-ins'))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_vray_path("maya_vray/scripts"))
        self.add_environment_path("XBMLANGPATH", get_vray_path("maya_vray/icons"))
        self.add_environment_path("PYTHONPATH", get_vray_path("maya_vray/scripts"))
        # self.add_environment_path("MAYA_MODULE_PATH", get_vray_path("maya_root/modules"))
        os.environ["VRAY_PATH"] = get_vray_path("maya_vray/bin")
        self.add_environment_path('VRAY_TOOLS_MAYA%s' % (maya_version,), get_vray_path("maya_vray/bin"))

        sys.path.append(get_vray_path("maya_vray/scripts"))

    def _load_plugin(self, maya_version):
        self.load_plugin("vrayformaya")


class BCSEnvironment(PluginEnvironment):
    bcs_root = flow.Param('M:/fabLibrary/TD/Maya/PLUGINS/DPK_BCS')
    bcs_version = CustomizableParam('1.3.3')

    def _install_plugin(self, maya_version):
        bcs_version = self.bcs_version.get()
        bcs_root = os.path.join(self.bcs_root.get(), bcs_version)

        def get_bcs_path(filename):
            path = os.path.join(bcs_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.smks_studio.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        # self.add_environment_path("MAYA_MODULE_PATH", bcs_root)
        self.add_environment_path("MAYA_SCRIPT_PATH", get_bcs_path("DPK_bcs/scripts"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_bcs_path("DPK_bcs/plugin/%s/win64" % maya_version))

    def _load_plugin(self, maya_version):
        self.load_plugin("DPK_bcs.mll")

    def status(self, editor_version):
        bcs_version = self.bcs_version.get()
        bcs_root = os.path.join(self.bcs_root.get(), bcs_version)

        if not bcs_root or not os.path.exists(bcs_root):
            return False, "Cannot find {}".format(bcs_root)

        def get_bcs_path(filename):
            path = os.path.join(bcs_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_bcs_path("DPK_bcs"):
            return False, "Cannot find {}".format(get_bcs_path("DPK_bcs"))

        return True, "Ready (Directory: {})".format(bcs_root)

    def copy(self, other_env):
        super(BCSEnvironment, self).copy(other_env)
        self.bcs_root.set(other_env.bcs_root.get())
        self.bcs_version.set(other_env.bcs_version.get())


class SOuPEnvironment(PluginEnvironment):
    soup_root = CustomizableParam('M:/fabLibrary/TD/Maya/PLUGINS/SOuP')
    soup_version = CustomizableParam("2016")

    def _install_plugin(self, maya_version):
        soup_version = self.soup_version.get()
        soup_root = os.path.join(self.soup_root.get(), soup_version)

        def get_soup_path(filename):
            path = os.path.join(soup_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        # self.add_environment_path("MAYA_MODULE_PATH", soup_root)
        self.add_environment_path("MAYA_SCRIPT_PATH", get_soup_path("scripts"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_soup_path("plug-ins/maya%s_win" % maya_version))

    def _load_plugin(self, maya_version):
        self.load_plugin("SOuP.mll")

    def status(self, editor_version):
        soup_version = self.soup_version.get()
        soup_root = os.path.join(self.soup_root.get(), str(soup_version))

        if not soup_root or not os.path.exists(soup_root):
            return False, "Cannot find {}".format(soup_root)

        def get_soup_path(filename):
            path = os.path.join(soup_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_soup_path('plug-ins'):
            return False, "Cannot find {}".format(os.path.join(soup_root, 'plug-ins'))

        return True, "Ready (Directory: {})".format(soup_root)


class StickerFaceEnvironment(PluginEnvironment):
    _maya_env = flow.Parent(2)

    custom_root = CustomizableParam('')
    stickerface_root = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.stickerface_root:
            stickerface_root = self.custom_root.get()
            if not stickerface_root or not os.path.exists(stickerface_root):
                stickerface_root = os.path.join(self._maya_env.script_root_path.get(), "supa/third_party/stickerface")
            self.stickerface_root.set(stickerface_root)
        else:
            return super(StickerFaceEnvironment, self).compute_child_value(child_value)

    def _install_plugin(self, maya_version):
        stickerface_root = self.stickerface_root.get()

        def get_path(filename):
            path = os.path.join(stickerface_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        self.add_environment_path("MAYA_PLUG_IN_PATH", get_path("maya/stickerface/plugin"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_path("maya/stickerface/cgfx"))

    def _load_plugin(self, maya_version):
        pass

    def status(self, editor_version):
        stickerface_root = self.stickerface_root.get()

        if not stickerface_root or not os.path.exists(stickerface_root):
            return False, "Cannot find {}".format(stickerface_root)

        def get_path(filename):
            path = os.path.join(stickerface_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_path("maya"):
            return False, "Cannot find {}".format(os.path.join(stickerface_root, "maya"))

        return True, "Ready (Directory: {})".format(stickerface_root)


class GolaemEnvironment(PluginEnvironment):
    golaem_version = CustomizableParam('7.3.11')
    golaem_root = CustomizableParam("R:/third_party/Golaem/")
    license_server = CustomizableParam('4101@win-srv01')

    def get_golaem_dir(self, maya_version):
        return os.path.join(self.golaem_root.get(), self.golaem_version.get(), "Maya%s" % maya_version)

    def status(self, editor_version):
        plugin_dir = self.get_golaem_dir(editor_version)

        if not plugin_dir or not os.path.exists(plugin_dir):
            return False, "Cannot find {}".format(plugin_dir)

        def get_golaem_path(golaem_filename):
            path = os.path.join(plugin_dir, golaem_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_golaem_path("scripts"):
            return False, "Cannot find {}".format(get_golaem_path("scripts"))
        return True, "Ready (Directory: {})".format(plugin_dir)

    def _install_plugin(self, maya_version):

        golaem_dir = self.get_golaem_dir(maya_version)

        def get_golaem_path(golaem_filename):
            path = os.path.join(golaem_dir, golaem_filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.smks_studio.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            logging.getLogger('kabaret.smks_studio.maya').debug("Get path %r" % path)
            return path

        vray_maya_variable = 'VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,)

        self.add_environment_path("MAYA_MODULE_PATH", get_golaem_path(''))
        self.add_environment_path("PATH", get_golaem_path("bin"))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_golaem_path('plug-ins'))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_golaem_path("scripts"))
        self.add_environment_path("VRAY_PLUGINS", get_golaem_path("procedurals/vray/compatibility"))
        self.add_environment_path(vray_maya_variable, get_golaem_path("procedurals/vray"))
        self.add_environment_path(vray_maya_variable, get_golaem_path("procedurals/vray/compatibility"))
        self.add_environment_path("VRAY_FOR_MAYA_SHADERS", get_golaem_path("shaders"))
        self.add_environment_path("PYTHONPATH", get_golaem_path("bin"))
        self.add_environment_path("PYTHONPATH", get_golaem_path("scripts"))
        self.add_environment_path("XBMLANGPATH", get_golaem_path("icons"))
        self.add_environment_path("XBMLANGPATH", get_golaem_path("icons"))

        if not os.environ.get(Environment.SMKS_RENDER_ENV):
            os.environ["golaem_LICENSE"] = self.license_server.get()

    def _load_plugin(self, maya_version):
        self.load_plugin('glmCrowd.mll')


class YetiEnvironment(PluginEnvironment):
    yeti_root = CustomizableParam(r"R:\third_party\Yeti")
    yeti_version = CustomizableParam("2.0.25")
    license_server = CustomizableParam('4101@win-srv01')

    def _install_plugin(self, maya_version):
        import tempfile

        maya_version = str(maya_version)

        root = os.path.join(self.yeti_root.get(), 'v%s_Maya%s' % (self.yeti_version.get(), maya_version))

        def get_yeti_path(filename):
            path = os.path.join(root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        self.add_environment_path("PATH", get_yeti_path("bin").replace('/', '\\'))
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_yeti_path('plug-ins'))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_yeti_path("scripts"))
        # self.add_environment_path("MAYA_MODULE_PATH", get_yeti_path(''))
        self.add_environment_path("XBMLANGPATH", get_yeti_path("icons"))

        # Obsolete after vray 4
        # self.add_environment_path("VRAY_PLUGINS_x64", get_yeti_path("bin"))
        # self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS_x64' % (maya_version,), get_yeti_path("bin"))

        self.add_environment_path("VRAY_PLUGINS", get_yeti_path("bin"))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,), get_yeti_path("bin"))

        self.add_environment_path("ARNOLD_PLUGIN_PATH", get_yeti_path("bin"))
        self.add_environment_path("MTOA_EXTENSIONS_PATH", get_yeti_path('plug-ins'))

        self.add_environment_path("RFM_PLUGINS_PATH", get_yeti_path("bin"))

        self.add_environment_path("YETI_HOME", root)
        self.add_environment_path("YETI_DOCS", get_yeti_path("docs"))
        self.add_environment_path("YETI_BIN", get_yeti_path("bin"))
        self.add_environment_path("YETI_TMP", tempfile.mkdtemp())

        os.environ["PEREGRINEL_LICENSE"] = self.license_server.get()

    def _load_plugin(self, maya_version):
        self.load_plugin('pgYetiMaya.mll')
        self.load_plugin('pgYetiVRayMaya.mll')

    def status(self, editor_version):
        yeti_dir = os.path.join(self.yeti_root.get(), 'v%s_Maya%s' % (self.yeti_version.get(), editor_version))

        if not yeti_dir or not os.path.exists(yeti_dir):
            return False, "Cannot find {}".format(yeti_dir)

        def get_yeti_path(vray_filename):
            path = os.path.join(yeti_dir, vray_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_yeti_path("bin"):
            return False, "Cannot find {}".format(get_yeti_path("bin"))

        return True, "Ready (Directory: {})".format(yeti_dir)

    def copy(self, other_env):
        super(YetiEnvironment, self).copy(other_env)
        self.yeti_root.set(other_env.yeti_root.get())
        self.yeti_version.set(other_env.yeti_version.get())


class PluginChoices(flow.values.ChoiceValue):
    CHOICES = {
        "Vray": VrayEnvironment,
        "Arnold": ArnoldEnvironment,
        "MGear": MGearEnvironment,
        "Bifrost": BifrostEnvironment,
        'Vray Next': VrayNextEnvironment,
        "RenderMan": RenderManEnvironment,
        "Golaem": GolaemEnvironment,
        "BCS": BCSEnvironment,
        "Yeti": YetiEnvironment,
        "SOuP": SOuPEnvironment,
        "Stickerface": StickerFaceEnvironment,
        "MayaUSD": MayaUSDEnvironment,
        "Biomes": BiomesPlugin,
        "Custom": CustomPluginEnvironment
    }

    @classmethod
    def get_default(cls):
        return next(iter(cls.CHOICES.keys()))

    def choices(self):
        return self.CHOICES.keys()

    def get_plugin_environment_class(self):
        return self.CHOICES[self.get()]


class AddPluginEnvironment(SmksAction):
    _environments = flow.Parent()
    environment_name = flow.Param("")  # type: flow.values.Value
    plugin = flow.Param(PluginChoices.get_default(), PluginChoices)  # type: PluginChoices

    CANCEL, OK = 'Damn what am i doing here ? Sorry I made a mistake...', 'Let us do this bro'
    DEFAULT_MESSAGE = "Add a plugin environment to make it available into Maya"

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.environment_name.get() in self._environments.mapped_names():
            self.set_warning_message("The environment %r already exists !</font>")
            return self.get_result(close=False)
        self._environments.add(self.environment_name.get(), self.plugin.get_plugin_environment_class())
        self._environments.touch()


class MayaPlugins(PluginEnvironments):
    _maya_env = flow.Parent()
    add_plugin = flow.Child(AddPluginEnvironment)

    def __init__(self, parent, name):
        super(MayaPlugins, self).__init__(parent, name)

        # tweak to change old type namespace
        for key, value in self._mapped_types.get():
            self._mapped_types.set_key(key, value.replace("maya_env", "maya_plugin_env"))

    def columns(self):
        return ["Name", "Status"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        version = self._maya_env.get_value(self._maya_env.version)
        row["Status"] = '\n' + item.status(version)[1] + '\n'

    def _fill_row_style(self, style, item, row):
        version = self._maya_env.get_value(self._maya_env.version)
        style['background-color'] = (50, 45, 50)
        if not item.status(version)[0]:
            style['Status_background-color'] = (130, 85, 70)
            style['Status_foreground-color'] = (200, 200, 187)
            style["icon"] = ('icons.status', "WARN")
        else:
            style['Status_background-color'] = (80, 130, 75)
            style['Status_foreground-color'] = (200, 210, 208)
            style["icon"] = ('icons.status', "DONE")
