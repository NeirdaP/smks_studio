# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import sys
import logging

from kabaret import flow

from smks_kabaret.values.user_value import CustomizableParam
from smks_kabaret.values.overridable import OverridableComputed

from smks_studio.flow.common.action.environment import EditorEnvironments, Environment, \
    PluginEnvironment, PluginEnvironments, MusterTemplate


class AddMayaEnvironment(flow.Action):
    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    maya_version = flow.SessionParam("Maya2018")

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
        env.version.set(str(version))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class CustomPluginEnvironment(PluginEnvironment):
    plugin_root = flow.Param('T:/TOOLZ/SCRIPT/Maya/PLUGINS/')
    plugin_version = flow.Param('')
    plugin_module = flow.Param('module.mll')

    def _install_plugin(self, maya_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        def get_path(filename):
            path = os.path.join(plugin_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path.replace('\\', '/')

        self.add_environment_path('PYTHONPATH', get_path('python'))
        self.add_environment_path('XBMLANGPATH', get_path('icons'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_path('scripts'))
        self.add_environment_path('PYTHONPATH', get_path('scripts'))
        sys.path.append(get_path('scripts'))

        paths = [
            get_path(self.plugin_module.get()),
            get_path("plugin/%s/win64/" % maya_version + self.plugin_module.get()),
            get_path("plugin/win64/%s/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/win64/%s/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/maya%s_win/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/" + self.plugin_module.get()),
            get_path("plugins/" + self.plugin_module.get()),
            get_path("plugin/" + self.plugin_module.get()),
        ]
        for path in paths:
            if path:
                logging.getLogger('kabaret.organ.maya').info("Plugin found: %r" % path)
                self.add_environment_path('MAYA_MODULE_PATH', os.path.dirname(path))
                self.add_environment_path('MAYA_PLUG_IN_PATH', os.path.dirname(path))

    def _load_plugin(self, maya_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        if self.plugin_module.get():
            self.load_plugin(self.plugin_module.get())

            userSetup = os.path.join(plugin_root, 'scripts/userSetup.py')
            if userSetup and os.path.isfile(userSetup):
                logging.getLogger('kabaret.organ.maya').debug("Execute %r" % userSetup)

                try:
                    exec (open(userSetup).read(), locals(), globals())
                except:
                    import traceback
                    traceback.print_exc()

    def status(self, maya_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        if not plugin_root or not os.path.exists(plugin_root):
            return False, "Cannot find %r" % plugin_root

        def get_path(filename):
            path = os.path.join(plugin_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        paths = [
            get_path(self.plugin_module.get()),
            get_path("plugin/%s/win64/" % maya_version + self.plugin_module.get()),
            get_path("plugin/win64/%s/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/win64/%s/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/maya%s_win/" % maya_version + self.plugin_module.get()),
            get_path("plug-ins/" + self.plugin_module.get()),
        ]
        ok = False
        path = ''
        for path in paths:
            if path:
                ok = True
                break
        if not path or not ok:
            return False, "Cannot find %r or scripts folder" % self.plugin_module.get()
        return True, "Ready (Directory: %s)" % path

    def copy(self, other_env):
        super(CustomPluginEnvironment, self).copy(other_env)
        self.plugin_root.set(other_env.plugin_root.get())
        self.plugin_version.set(other_env.plugin_version.get())
        self.plugin_module.set(other_env.plugin_module.get())


class VrayEnvironment(PluginEnvironment):
    vray_root = flow.Param('I:/bin/_OFFICIALVRAY')
    local_vray_root = flow.Param('C:/software/_OFFICIALVRAY')
    vray_version = CustomizableParam('43000')
    custom_plugins_path = flow.Param('T:/TOOLZ/vray/custom_plugins')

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

        self.add_environment_path('MAYA_RENDER_DESC_PATH', get_vray_path('maya_root/bin/rendererDesc'))
        prefix = '' if vray_version >= 40000 else '_x64'

        os.environ['VRAY_FOR_MAYA%s_MAIN%s' % (maya_version, prefix)] = get_vray_path('maya_vray')
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS%s' % (maya_version, prefix),
                                  get_vray_path('maya_vray/vrayplugins'))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS%s' % (maya_version, prefix), self.custom_plugins_path.get())
        self.add_environment_path('VRAY_TOOLS_MAYA%s%s' % (maya_version, prefix), get_vray_path('vray/bin'))
        self.add_environment_path('VRAY_OSL_PATH_MAYA%s%s' % (maya_version, prefix), get_vray_path('vray/opensl'))
        self.add_environment_path('VRAY_AUTH_CLIENT_FILE_PATH', self.vray_root.get())

        self.add_environment_path('PATH', get_vray_path('maya_root/bin').replace('/', '\\') + ';'
                                  + get_vray_path('maya_vray/bin').replace('/', '\\'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_vray_path('maya_vray/plug-ins'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_vray_path('maya_vray/scripts'))
        self.add_environment_path('XBMLANGPATH', get_vray_path('maya_vray/icons'))
        self.add_environment_path('PYTHONPATH', get_vray_path('maya_vray/scripts'))
        # self.add_environment_path('MAYA_MODULE_PATH', get_vray_path('maya_root/modules'))
        os.environ['VRAY_PATH'] = get_vray_path('maya_vray/bin')
        self.add_environment_path('VRAY_TOOLS_MAYA%s%s' % (maya_version, prefix), get_vray_path('maya_vray/bin'))
        self.add_environment_path('VRAY_PLUGINS', get_vray_path('maya_vray/vrayplugins'))

        sys.path.append(get_vray_path('maya_vray/scripts'))

    def _load_plugin(self, maya_version):
        self.load_plugin("vrayformaya")

    def status(self, editor_version):
        vray_build = self.vray_version.get()
        vray_dir = self.get_vray_dir(editor_version)

        if not vray_dir or not os.path.exists(vray_dir):
            return False, "Cannot find %r" % vray_dir

        def get_vray_path(vray_filename):
            path = os.path.join(vray_dir, vray_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_vray_path('maya_vray'):
            return False, "Cannot find %r" % get_vray_path('maya_vray')
        return True, "Ready (Directory: %s)" % vray_dir

    def copy(self, other_env):
        super(VrayEnvironment, self).copy(other_env)
        self.vray_root.set(other_env.vray_root.get())
        self.local_vray_root.set(other_env.local_vray_root.get())
        self.vray_version.set(other_env.vray_version.get())
        self.custom_plugins_path.set(other_env.custom_plugins_path.get())


class VrayNextEnvironment(VrayEnvironment):
    vray_version = CustomizableParam('43000')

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

        self.add_environment_path('MAYA_RENDER_DESC_PATH', get_vray_path('maya_root/bin/rendererDesc'))
        os.environ['VRAY_FOR_MAYA%s_MAIN' % (maya_version,)] = get_vray_path('maya_vray')
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,),
                                  get_vray_path('maya_vray/vrayplugins'))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,), self.custom_plugins_path.get())
        self.add_environment_path('VRAY_PLUGINS', get_vray_path('maya_vray/vrayplugins'))

        self.add_environment_path('VRAY_TOOLS_MAYA%s' % (maya_version,), get_vray_path('vray/bin'))
        self.add_environment_path('VRAY_OSL_PATH_MAYA%s' % (maya_version,), get_vray_path('vray/opensl'))
        self.add_environment_path('VRAY_AUTH_CLIENT_FILE_PATH', self.vray_root.get())

        self.add_environment_path('PATH', get_vray_path('maya_root/bin').replace('/', '\\') + ';' +
                                  get_vray_path('maya_vray/bin').replace('/', '\\'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_vray_path('maya_vray/plug-ins'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_vray_path('maya_vray/scripts'))
        self.add_environment_path('XBMLANGPATH', get_vray_path('maya_vray/icons'))
        self.add_environment_path('PYTHONPATH', get_vray_path('maya_vray/scripts'))
        # self.add_environment_path('MAYA_MODULE_PATH', get_vray_path('maya_root/modules'))
        os.environ['VRAY_PATH'] = get_vray_path('maya_vray/bin')
        self.add_environment_path('VRAY_TOOLS_MAYA%s' % (maya_version,), get_vray_path('maya_vray/bin'))

        import sys
        sys.path.append(get_vray_path('maya_vray/scripts'))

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

        # self.add_environment_path('MAYA_MODULE_PATH', bcs_root)
        self.add_environment_path('MAYA_SCRIPT_PATH', get_bcs_path('DPK_bcs/scripts'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_bcs_path("DPK_bcs/plugin/%s/win64" % maya_version))

    def _load_plugin(self, maya_version):
        self.load_plugin("DPK_bcs.mll")

    def status(self, editor_version):
        bcs_version = self.bcs_version.get()
        bcs_root = os.path.join(self.bcs_root.get(), bcs_version)

        if not bcs_root or not os.path.exists(bcs_root):
            return False, "Cannot find %r" % bcs_root

        def get_bcs_path(filename):
            path = os.path.join(bcs_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.maya').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_bcs_path('DPK_bcs'):
            return False, "Cannot find %r" % get_bcs_path('DPK_bcs')

        return True, "Ready (Directory: %s)" % bcs_root

    def copy(self, other_env):
        super(BCSEnvironment, self).copy(other_env)
        self.bcs_root.set(other_env.bcs_root.get())
        self.bcs_version.set(other_env.bcs_version.get())


class SOuPEnvironment(PluginEnvironment):
    soup_root = CustomizableParam('T:/TOOLZ/SCRIPT/Maya/PLUGINS/SOuP')
    soup_version = CustomizableParam('2016')

    def _install_plugin(self, maya_version):
        soup_version = self.soup_version.get()
        soup_root = os.path.join(self.soup_root.get(), soup_version)

        def get_soup_path(filename):
            path = os.path.join(soup_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        # self.add_environment_path('MAYA_MODULE_PATH', soup_root)
        self.add_environment_path('MAYA_SCRIPT_PATH', get_soup_path('scripts'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_soup_path("plug-ins/maya%s_win" % maya_version))

    def _load_plugin(self, maya_version):
        self.load_plugin("SOuP.mll")

    def status(self, editor_version):
        soup_version = self.soup_version.get()
        soup_root = os.path.join(self.soup_root.get(), str(soup_version))

        if not soup_root or not os.path.exists(soup_root):
            return False, "Cannot find %r" % soup_root

        def get_soup_path(filename):
            path = os.path.join(soup_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_soup_path('plug-ins'):
            return False, "Cannot find %r" % os.path.join(soup_root, 'plug-ins')

        return True, "Ready (Directory: %s)" % soup_root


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

        self.add_environment_path('MAYA_PLUG_IN_PATH', get_path("maya/stickerface/plugin"))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_path("maya/stickerface/cgfx"))

    def _load_plugin(self, maya_version):
        pass

    def status(self, editor_version):
        stickerface_root = self.stickerface_root.get()

        if not stickerface_root or not os.path.exists(stickerface_root):
            return False, "Cannot find %r" % stickerface_root

        def get_path(filename):
            path = os.path.join(stickerface_root, filename)
            if not os.path.exists(path):
                print("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        if not get_path('maya'):
            return False, "Cannot find %r" % os.path.join(stickerface_root, 'maya')

        return True, "Ready (Directory: %s)" % stickerface_root


class GolaemEnvironment(PluginEnvironment):
    golaem_version = CustomizableParam('7.3.11')
    golaem_root = CustomizableParam('I:/bin/Golaem/')
    license_server = CustomizableParam('4101@SUPAFARM01')

    def get_golaem_dir(self, maya_version):
        return os.path.join(self.golaem_root.get(), self.golaem_version.get(), "Maya%s" % maya_version)

    def status(self, editor_version):
        plugin_dir = self.get_golaem_dir(editor_version)

        if not plugin_dir or not os.path.exists(plugin_dir):
            return False, "Cannot find %r" % plugin_dir

        def get_golaem_path(golaem_filename):
            path = os.path.join(plugin_dir, golaem_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_golaem_path('scripts'):
            return False, "Cannot find %r" % get_golaem_path('scripts')
        return True, "Ready (Directory: %s)" % plugin_dir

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

        self.add_environment_path('MAYA_MODULE_PATH', get_golaem_path(''))
        self.add_environment_path('PATH', get_golaem_path('bin'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_golaem_path('plug-ins'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_golaem_path('scripts'))
        self.add_environment_path('VRAY_PLUGINS', get_golaem_path('procedurals/vray/compatibility'))
        self.add_environment_path(vray_maya_variable, get_golaem_path('procedurals/vray'))
        self.add_environment_path(vray_maya_variable, get_golaem_path('procedurals/vray/compatibility'))
        self.add_environment_path('VRAY_FOR_MAYA_SHADERS', get_golaem_path('shaders'))
        self.add_environment_path('PYTHONPATH', get_golaem_path('bin'))
        self.add_environment_path('PYTHONPATH', get_golaem_path('scripts'))
        self.add_environment_path('XBMLANGPATH', get_golaem_path('icons'))
        self.add_environment_path('XBMLANGPATH', get_golaem_path('icons'))

        if not os.environ.get(Environment.SMKS_RENDER_ENV):
            os.environ['golaem_LICENSE'] = self.license_server.get()

    def _load_plugin(self, maya_version):
        self.load_plugin('glmCrowd.mll')


class YetiEnvironment(PluginEnvironment):
    yeti_root = CustomizableParam('I:/bin/_TMP/Yeti')
    yeti_version = CustomizableParam("2.0.25")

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

        self.add_environment_path('PATH', get_yeti_path('bin').replace('/', '\\'))
        self.add_environment_path('MAYA_PLUG_IN_PATH', get_yeti_path('plug-ins'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_yeti_path('scripts'))
        # self.add_environment_path('MAYA_MODULE_PATH', get_yeti_path(''))
        self.add_environment_path('XBMLANGPATH', get_yeti_path('icons'))

        # Obsolete after vray 4
        # self.add_environment_path('VRAY_PLUGINS_x64', get_yeti_path('bin'))
        # self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS_x64' % (maya_version,), get_yeti_path('bin'))

        self.add_environment_path('VRAY_PLUGINS', get_yeti_path('bin'))
        self.add_environment_path('VRAY_FOR_MAYA%s_PLUGINS' % (maya_version,), get_yeti_path('bin'))

        self.add_environment_path('YETI_HOME', root)
        self.add_environment_path('YETI_DOCS', get_yeti_path('docs'))
        self.add_environment_path('YETI_BIN', get_yeti_path('bin'))
        self.add_environment_path('YETI_TMP', tempfile.mkdtemp())

        os.environ['PEREGRINEL_LICENSE'] = 'I:/bin/_TMP/Yeti/rlm/yeti.lic'

    def _load_plugin(self, maya_version):
        self.load_plugin('pgYetiMaya.mll')
        self.load_plugin('pgYetiVRayMaya.mll')

    def status(self, editor_version):
        yeti_dir = os.path.join(self.yeti_root.get(), 'v%s_Maya%s' % (self.yeti_version.get(), editor_version))

        if not yeti_dir or not os.path.exists(yeti_dir):
            return False, "Cannot find %r" % yeti_dir

        def get_yeti_path(vray_filename):
            path = os.path.join(yeti_dir, vray_filename)
            if not os.path.exists(path):
                return ''
            return path

        if not get_yeti_path('bin'):
            return False, "Cannot find %r" % get_yeti_path('bin')

        return True, "Ready (Directory: %s)" % yeti_dir

    def copy(self, other_env):
        super(YetiEnvironment, self).copy(other_env)
        self.yeti_root.set(other_env.yeti_root.get())
        self.yeti_version.set(other_env.yeti_version.get())


class PluginChoices(flow.values.ChoiceValue):
    CHOICES = {
        'Vray': VrayEnvironment,
        'Vray Next': VrayNextEnvironment,
        'Golaem': GolaemEnvironment,
        'BCS': BCSEnvironment,
        'Yeti': YetiEnvironment,
        'SOuP': SOuPEnvironment,
        'Stickerface': StickerFaceEnvironment,
        'Custom': CustomPluginEnvironment
    }

    @classmethod
    def get_default(cls):
        return next(iter(cls.CHOICES.keys()))

    def choices(self):
        return self.CHOICES.keys()

    def get_plugin_environment_class(self):
        return self.CHOICES[self.get()]


class AddPluginEnvironment(flow.Action):
    _environments = flow.Parent()
    environment_name = flow.Param("")
    plugin = flow.Param(PluginChoices.get_default(), PluginChoices)

    CANCEL, OK = 'Damn what am i doing here ? Sorry I made a mistake...', 'Let us do this bro'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to create an plugin environment for %s" % self._environments.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.environment_name.get() in self._environments.mapped_names():
            self.message.set("<font color='orange'>The environment %r already exists !</font>"
                             % self.environment_name.get())
            return self.get_result(close=False)
        self._environments.add(self.environment_name.get(), self.plugin.get_plugin_environment_class())
        self._environments.touch()


class MayaPlugins(PluginEnvironments):

    _maya_env = flow.Parent()
    add_plugin = flow.Child(AddPluginEnvironment)

    def mapped_items(self, page_num=0, page_size=None):
        for key, type in self._mapped_types.get():
            if "maya_plugin_env" in type:
                self._mapped_types.set_key(key, type.replace("maya_plugin_env", "maya_env"))
        return super(MayaPlugins, self).mapped_items(page_num, page_size)

    def columns(self):
        return ['Name', 'Status']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        version = self._maya_env.get_value(self._maya_env.version)
        row['Status'] = '\n' + item.status(version)[1] + '\n'

    def _fill_row_style(self, style, item, row):
        version = self._maya_env.get_value(self._maya_env.version)
        style['background-color'] = (50, 45, 50)
        if not item.status(version)[0]:
            style['Status_background-color'] = (130, 85, 70)
            style['Status_foreground-color'] = (200, 200, 187)
            style['icon'] = ('icons.status', 'WARN')
        else:
            style['Status_background-color'] = (80, 130, 75)
            style['Status_foreground-color'] = (200, 210, 208)
            style['icon'] = ('icons.status', 'DONE')


class MayaEnvironments(EditorEnvironments):

    NAMESPACE = "Maya"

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

    plugins = flow.Child(MayaPlugins)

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
            self.maya_project_path.set(os.path.join(project.get_away_path(), 'MayaProjects').replace('\\', '/'))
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
        return os.path.abspath(os.path.join(self.install_path.get(), 'bin', 'maya.exe'))

    def get_maya_batch(self):
        return os.path.abspath(os.path.join(self.install_path.get(), 'bin', 'mayabatch.exe'))

    def get_maya_render(self):
        return os.path.abspath(os.path.join(self.install_path.get(), 'bin', 'render.exe'))

    def get_mayapy(self):
        return os.path.abspath(os.path.join(self.install_path.get(), 'bin', 'mayapy.exe'))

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
        self._env['PYTHONPATH'] = str(';'.join(PYTHONPATH))

    def setup_editor_variable(self, for_rendering):
        super(MayaEnvironment, self).setup_editor_variable(for_rendering)
        self._env['MAYA'] = self.get_maya_exe()
        self._env['MAYABATCH'] = self.get_maya_batch()
        self._env['MAYAPY'] = self.get_mayapy()

        try:
            self._env['PROJECT_ASSETS_PATH'] = self.root().project().get_assets_path()
            self._env['PROJECT_SHOTS_PATH'] = self.root().project().get_shots_path()
        except (AttributeError, NotImplementedError):
            pass
        self._env['PROJECT_PATH'] = self.root().project().path()

        #
        # CONFIGURE MAYA ENV VARS
        script_root_path = self.get_value(self.script_root_path)
        self._env['MAYA_FILE_ICON_PATH'] = script_root_path + "/Icons"
        self._env['MAYA_PLUG_IN_PATH'] = script_root_path + "/Plugins"
        self._env['MAYA_MRFM_SHOW_CUSTOM_SHADERS'] = '1'
        self._env['MI_CUSTOM_SHADER_PATH'] = script_root_path + "/include"
        self._env['MI_LIBRARY_PATH'] = script_root_path + "/lib"
        self._env['XBMLANGPATH'] = script_root_path + "/Icons"

        self._env['MAYA_DISABLE_OPENCL'] = '1'
        self._env["MAYA_ENABLE_LEGACY_VIEWPORT"] = '1'

        self._env['MAYA_SCRIPT_PATH'] = ';'.join([
            script_root_path + "/Scripts",
            script_root_path + "/AE",
            script_root_path + "/Scripts/others",
        ])
        if int(self.get_value(self.version)) >= 2018:
            self._env['QT_API'] = 'pyside2'

    def setup(self, context, for_rendering):
        self.setup_python_path()

        self._env['SMKS_PROJECT_TOOLS_PATH'] = self.project_tools_path.get()
        self._env['SMKS_MAYA_PROJECT_PATH'] = self.maya_project_path.get()
        if self.users_scripts_path.get():
            self._env['SMKS_SCRIPTS_PATH'] = self.users_scripts_path.get()

        bank = self.root().project().get_default_bank()
        if bank:
            self._env['STUDIO_LIBRARY_WORKSPACE'] = bank.get_anim_bank_folder_path(create=True)

        # This is to let the TD install their shit. (see smks_studio.flow.common.dcc_scripts.maya.startup.generic_init())
        self._env['SUPA_TOOLS_ROOT'] = self.get_value(self.script_root_path)
        super(MayaEnvironment, self).setup(context, for_rendering)

    def install_supa_tools(self, tools=None):
        import sys

        if tools is None:
            tools = []

        logger = logging.getLogger('kabaret.smks_studio.maya')

        tools_root = os.environ.get('SUPA_TOOLS_ROOT')
        if tools_root is not None and tools_root not in sys.path:
            sys.path.append(tools_root)

        import supa_tools_install  # @UnresolvedImport
        logger.info('%r installation' % tools_root)
        supa_tools_install.install(self.root().session(), self.oid(), os.environ.get('KABARET_CONTEXT_OID'))
        logger.info('%r successfully installed' % tools_root)

    def install(self):
        import maya.cmds  # @UnresolvedImport
        import maya.mel  # @UnresolvedImport
        import maya.utils  # @UnresolvedImport

        logger = logging.getLogger('kabaret.smks_studio.maya')
        maya_project = self.maya_project_path.get()
        logger.info("Maya Project: %s" % maya_project)
        if os.path.isdir(maya_project):
            maya.mel.eval('setProject("%s")' % maya_project)

        maya_version = str(maya.cmds.about(version=True).split(' ', 1)[0])

        tools_root = os.environ.get('SUPA_TOOLS_ROOT')
        if tools_root:
            import sys
            import third_party

            # Force adding smks_core to sys.path, should be done before running maya by MayaEnvironment.setup
            # but the muster template does not call it
            # TODO: check this template and why this method is not called
            smks_core_path = self.smks_core_path.get()
            if not smks_core_path or not os.path.exists(smks_core_path):
                smks_core_path = os.path.dirname(third_party.__file__)
                smks_core_path = os.path.abspath(smks_core_path)

            sys.path.append(tools_root)
            sys.path.append(smks_core_path)

            logger.info("Installing Supa Tools")
            if os.path.exists(os.path.join(tools_root, 'supa_tools_install.py')):
                import supa_tools_install  # @UnresolvedImport
                if os.getenv(self.SMKS_RENDER_ENV) or maya.cmds.about(batch=True):
                    supa_tools_install.install_env(['render'])
                    logger.info("Render Supa Tools installed !")
                else:
                    supa_tools_install.install_env()
                    maya.utils.executeDeferred(self.install_supa_tools)
                    logger.info("Supa Tools installed !")
            else:
                logger.error('%r does not have supa_tools_install.py file' % tools_root)
        else:
            logger.warning('SUPA_TOOLS_ROOT not defined in environ')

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
            valid, status = plugin.status(self.get_value(self.version))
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
