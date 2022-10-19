# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import site
import sys
import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.values.user_value import CustomizableParam, CustomizableValue
from smks_kabaret.values.overridable import OverridableComputed

from smks_studio.flow.common.action.environment import EditorEnvironments, Environment, \
    PluginEnvironment, PluginEnvironments, MusterTemplate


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


class CustomPluginEnvironment(PluginEnvironment):
    plugin_root = flow.Param('T:/TOOLZ/SCRIPT/Maya/PLUGINS/')  # type: flow.values.Value
    plugin_version = flow.Param('')  # type: flow.values.Value
    plugin_module = flow.Param('module.mll')  # type: flow.values.Value

    def __init__(self, parent, name):
        super(CustomPluginEnvironment, self).__init__(parent, name)
        self._plugin_version = str(self.plugin_version.get())
        self._plugin_root = os.path.join(self.plugin_root.get(), self._plugin_version)

    def get_path(self, filename):
        path = os.path.join(self._plugin_root, filename)
        if not os.path.exists(path):
            logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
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
                    exec (open(userSetup).read(), locals(), globals())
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
    vray_root = flow.Param('I:/bin/_OFFICIALVRAY')  # type: flow.values.Value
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


class RenderManEnvironment(PluginEnvironment):
    """
    Plugin to load Pixar render engine RenderMan

    RenderMan should be installed into two folders, one including core files
    "RenderManProServer" and another including maya plugin files "RenderManForMaya"
    It configure env variables to make the plugin available into Maya and make
    RenderMan renderer work
    """

    renderman_version = CustomizableParam('24.4')  # type: CustomizableValue
    license_path = CustomizableParam(r"I:\bin\Renderman\pixar.license")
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
        import maya.utils
        if self.renderman_version.has_been_overridden():
            logger = logging.getLogger('kabaret.smks_studio.maya')
            logger.warning("/!\\ You overrode Vray Environment/!\\ ")

            maya.utils.executeDeferred(
                "import maya.cmds as cmds\n"
                "cmds.confirmDialog(title='Confirm', icon='warning',"
                "message='/!\\\\ You overrode RenderMan Environment/!\\\\')"
            )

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

    def _install_plugin(self, maya_version):
        logger = logging.getLogger('kabaret.smks_studio.maya')

        self._check_override()

        render_man_dir = self.get_renderman_dir(maya_version)
        render_man_maya_dir = self.get_renderman_for_maya_dir(maya_version)

        def get_render_man_path(rman_filename):
            path = os.path.join(render_man_dir, rman_filename)
            if not os.path.exists(path):
                logger.debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return str(path)

        def get_render_man_maya_path(rman_filename):
            path = os.path.join(render_man_maya_dir, rman_filename)
            if not os.path.exists(path):
                logger.debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return str(path)

        os.environ["RMANTREE"] = get_render_man_path("")
        os.environ["RFMTREE"] = get_render_man_maya_path("")

        self._configure_python_libs(render_man_dir)

        self.add_environment_path(
            "PATH",
            get_render_man_path("bin") + ';'
            + get_render_man_path("lib") + ';'
            + get_render_man_maya_path("lib/{}".format(maya_version))
        )
        self.add_environment_path("MAYA_PLUG_IN_PATH", get_render_man_maya_path("plug-ins"))
        self.add_environment_path("MAYA_SCRIPT_PATH", get_render_man_maya_path("scripts"))
        self.add_environment_path("XBMLANGPATH", get_render_man_maya_path("icons"))
        self.add_environment_path("PYTHONPATH", get_render_man_maya_path("scripts"))
        self.add_environment_path("MAYA_MODULE_PATH", get_render_man_maya_path("modules"))
        self.add_environment_path("PIXAR_LICENSE_FILE", self.license_path.get())

        sys.path.append(get_render_man_maya_path("scripts"))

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
    bcs_root = flow.Param('T:/TOOLZ/SCRIPT/Maya/PLUGINS/DPK_BCS')
    bcs_version = flow.Param('1.3.3')

    def _install_plugin(self, maya_version):
        bcs_version = self.bcs_version.get()
        bcs_root = os.path.join(self.bcs_root.get(), bcs_version)

        def get_bcs_path(filename):
            path = os.path.join(bcs_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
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
    soup_root = CustomizableParam('T:/TOOLZ/SCRIPT/Maya/PLUGINS/SOuP')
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
    golaem_root = CustomizableParam('I:/bin/Golaem/')
    license_server = CustomizableParam('4101@SUPAFARM01')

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
    yeti_root = CustomizableParam('I:/bin/_TMP/Yeti')
    yeti_version = CustomizableParam("2.0.25")
    license_server = CustomizableParam('4101@SUPAFARM01')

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
        'Vray Next': VrayNextEnvironment,
        "RenderMan": RenderManEnvironment,
        "Golaem": GolaemEnvironment,
        "BCS": BCSEnvironment,
        "Yeti": YetiEnvironment,
        "SOuP": SOuPEnvironment,
        "Stickerface": StickerFaceEnvironment,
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


class MayaEnvironments(EditorEnvironments):

    NAMESPACE = "Maya"
    ICON = "maya"

    create_environment = flow.Child(AddMayaEnvironment)

    def environment_type(self):
        return MayaEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        env.add_plugin("BCS", BCSEnvironment)
        env.add_plugin("Yeti", YetiEnvironment)
        env.add_plugin("Vray", VrayEnvironment)
        env.is_default.set(True)

        env = self.add("Anim")
        env.add_plugin("BCS", BCSEnvironment)

        env = self.add("Lighting")
        env.add_plugin("Yeti", YetiEnvironment)
        plug = env.add_plugin("Vray", VrayEnvironment)
        plug.active.set(True)
        self.touch()


class MayaEnvironment(Environment):

    ICON = "maya"

    _environments = flow.Parent(2)

    DEFAULT_VERSION = "2018"
    version = flow.Param("", value_type=Environment.version.related_type).watched()
    script_root_path = CustomizableParam(r"P:\DEV\dev\maya_tools")
    users_scripts_path = flow.Param("")
    smks_core_path = CustomizableParam(None)
    muster_template = flow.Param("Maya VRay", MusterTemplate)
    additionnal_python_path = CustomizableParam("")
    project_tools_path = OverridableComputed()
    maya_project_path = flow.Computed()
    user_away_path = flow.Computed()

    plugins = flow.Child(MayaPlugins)  # type: MayaPlugins

    def __init__(self, parent, name):
        super(MayaEnvironment, self).__init__(parent, name)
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
            if int(self.version.get()) == 2018:
                self.muster_template.set('Maya 2018 VRay')
            else:
                self.muster_template.set('Maya VRay')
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
        import sys
        import socket  # socket is imported from native Lib

        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__)))
        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path)
               and "maya" not in path.lower()  # carry maya autocompletion pseudo-lib
        ]

        # This will let maya exec the userSetup.py in smks_sutdio\organ\maya\startup\
        import smks_studio.flow.common.dcc_scripts.maya.process.startup as maya_startup
        userSetup_path = os.path.dirname(maya_startup.__file__)
        PYTHONPATH.append(os.path.abspath(userSetup_path))

        smks_core_path = self.smks_core_path.get()
        if not smks_core_path or not os.path.exists(smks_core_path):
            import third_party
            smks_core_path = os.path.dirname(third_party.__file__)
            smks_core_path = os.path.abspath(smks_core_path)

        for path in smks_core_path.split(';'):
            PYTHONPATH.append(os.path.abspath(path))

        additionnal_path = self.additionnal_python_path.get()
        if not isinstance(additionnal_path, list):
            additionnal_path = additionnal_path.split(';')
        for path in additionnal_path:
            PYTHONPATH.append(os.path.abspath(path))
        self._env["PYTHONPATH"] = str(';'.join(PYTHONPATH))

    def setup_editor_variable(self, for_rendering):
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

        self._env["MAYA_SCRIPT_PATH"] = ';'.join([
            script_root_path + "/Scripts",
            script_root_path + "/AE",
            script_root_path + "/Scripts/others",
        ])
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
        import supa_tools_install  # @UnresolvedImport

        logger = logging.getLogger('kabaret.smks_studio.maya')
        logger.info('Install %r' % supa_tools_install.__file__)
        supa_tools_install.install(self.root().session(), self.oid(),
                                   os.environ.get("KABARET_CONTEXT_OID"))
        logger.info('%r successfully installed' % supa_tools_install.__file__)

    def prepare_supa_tools(self, tools=None):
        import sys
        import maya.cmds  # @UnresolvedImport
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

        import supa_tools_install  # @UnresolvedImport

        if os.getenv(self.SMKS_RENDER_ENV) or maya.cmds.about(batch=True):
            supa_tools_install.install_env(["render"])
        else:
            supa_tools_install.install_env()
            maya.utils.executeDeferred(self.install_supa_tools)

    def install(self):
        import maya.cmds  # @UnresolvedImport
        import maya.mel  # @UnresolvedImport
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
        for plugin in self.plugins.mapped_items():
            logger.info("Install plugin: %s" % plugin.name())
            plugin.install(maya_version) # We get the maya version

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Maya ASCII %(version)s scene\n" \
            "//Name: %(name)s\n" \
            "//Last modified: %(date)s\n" \
            "//Codeset: 1252\n" \
            "requires maya \"%(version)s\";\n" \
            "currentUnit -l centimeter -a degree -t pal;\n"\
            "fileInfo \"application\" \"maya\";\n"\
            "fileInfo \"product\" \"Maya %(version)s\";\n"\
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
        self.muster_template.set(other_env.muster_template.get())
        self.additionnal_python_path.set(other_env.additionnal_python_path.get())
        self.plugins.clear()
        for plugin in other_env.plugins.mapped_items():
            self_plugin = self.plugins.add(plugin.name(), plugin.__class__)
            self_plugin.copy(plugin)
