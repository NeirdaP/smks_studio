# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import sys
import logging

from kabaret import flow

from smks_kabaret.values.user_value import CustomizableParam

from smks_studio.flow.common.action.environment import EditorEnvironments, Environment, \
    PluginEnvironment, PluginEnvironments, MusterTemplate


class AddBlenderEnvironment(flow.Action):
    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    blender_version = flow.SessionParam("Blender2018")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new blender environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("Please define the environment name")
            return self.get_result(close=False)

        version = self.blender_version.get()
        if not version:
            self.message.set("Please define the version of Blender")
            return self.get_result(close=False)
        try:
            version = int(version)
        except ValueError:
            version = int(version.lower().replace("blender", "").strip())
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.version.set(str(version))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class CustomPluginEnvironment(PluginEnvironment):
    plugin_root = flow.Param('T:/TOOLZ/SCRIPT/Blender/PLUGINS/')
    plugin_version = flow.Param('')
    plugin_module = flow.Param('module.mll')

    def _install_plugin(self, blender_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        def get_path(filename):
            path = os.path.join(plugin_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.blender').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path.replace('\\', '/')

        self.add_environment_path('PYTHONPATH', get_path('python'))
        self.add_environment_path('XBMLANGPATH', get_path('icons'))
        self.add_environment_path('MAYA_SCRIPT_PATH', get_path('scripts'))
        self.add_environment_path('PYTHONPATH', get_path('scripts'))
        sys.path.append(get_path('scripts'))

        paths = [
            get_path(self.plugin_module.get()),
            get_path("plugin/%s/win64/" % blender_version + self.plugin_module.get()),
            get_path("plugin/win64/%s/" % blender_version + self.plugin_module.get()),
            get_path("plug-ins/win64/%s/" % blender_version + self.plugin_module.get()),
            get_path("plug-ins/blender%s_win/" % blender_version + self.plugin_module.get()),
            get_path("plug-ins/" + self.plugin_module.get()),
        ]
        for path in paths:
            if path:
                logging.getLogger('kabaret.organ.blender').debug("Plugin found: %r" % path)
                self.add_environment_path('MAYA_MODULE_PATH', os.path.dirname(path))
                self.add_environment_path('MAYA_PLUG_IN_PATH', os.path.dirname(path))

    def _load_plugin(self, blender_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        if self.plugin_module.get():
            self.load_plugin(self.plugin_module.get())

            userSetup = os.path.join(plugin_root, 'scripts/userSetup.py')
            if userSetup and os.path.isfile(userSetup):
                logging.getLogger('kabaret.organ.blender').debug("Execute %r" % userSetup)

                try:
                    exec (open(userSetup).read(), locals(), globals())
                except:
                    import traceback
                    traceback.print_exc()

    def status(self, blender_version):
        plugin_version = str(self.plugin_version.get())
        plugin_root = os.path.join(self.plugin_root.get(), plugin_version)

        if not plugin_root or not os.path.exists(plugin_root):
            return False, "Cannot find %r" % plugin_root

        def get_path(filename):
            path = os.path.join(plugin_root, filename)
            if not os.path.exists(path):
                logging.getLogger('kabaret.organ.blender').debug("/!\\ The path %r does not exist /!\\ " % path)
                return ''
            return path

        paths = [
            get_path(self.plugin_module.get()),
            get_path("plugin/%s/win64/" % blender_version + self.plugin_module.get()),
            get_path("plugin/win64/%s/" % blender_version + self.plugin_module.get()),
            get_path("plug-ins/win64/%s/" % blender_version + self.plugin_module.get()),
            get_path("plug-ins/blender%s_win/" % blender_version + self.plugin_module.get()),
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


class PluginChoices(flow.values.ChoiceValue):
    CHOICES = {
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


class BlenderPlugins(PluginEnvironments):

    _blender_env = flow.Parent()
    add_plugin = flow.Child(AddPluginEnvironment)

    def columns(self):
        return ['Name', 'Status']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        version = self._blender_env.get_value(self._blender_env.version)
        row['Status'] = '\n' + item.status(version)[1] + '\n'

    def _fill_row_style(self, style, item, row):
        version = self._blender_env.get_value(self._blender_env.version)
        style['background-color'] = (50, 45, 50)
        if not item.status(version)[0]:
            style['Status_background-color'] = (130, 85, 70)
            style['Status_foreground-color'] = (200, 200, 187)
            style['icon'] = ('icons.status', 'WARN')
        else:
            style['Status_background-color'] = (80, 130, 75)
            style['Status_foreground-color'] = (200, 210, 208)
            style['icon'] = ('icons.status', 'DONE')


class BlenderEnvironments(EditorEnvironments):

    NAMESPACE = "Blender"

    create_environment = flow.Child(AddBlenderEnvironment)

    def __init__(self, parent, name):
        super(BlenderEnvironments, self).__init__(parent, name)
        qualified_type_name = self._mng.get_qualified_type_name(BlenderEnvironment)
        for name in self.environments.mapped_names():
            self.environments._mapped_types.set_key(name, qualified_type_name)

    def environment_type(self):
        return BlenderEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        self.touch()


class BlenderEnvironment(Environment):

    _environments = flow.Parent(2)

    DEFAULT_VERSION = "Blender 2.90"
    DEFAULT_INSTALL_PATH = r"I:\bin\blender\VALID"

    version = flow.Param("", value_type=Environment.version.related_type).watched()
    smks_core_path = CustomizableParam(None)
    additionnal_python_path = CustomizableParam("")
    project_tools_path = flow.Computed()
    blender_project_path = flow.Computed()
    user_away_path = flow.Computed()

    plugins = flow.Child(BlenderPlugins)

    def __init__(self, parent, name):
        super(BlenderEnvironment, self).__init__(parent, name)

    def compute_child_value(self, child_value):
        if child_value is self.project_tools_path:
            project = self.root().project()
            self.project_tools_path.set(project.get_tools_path().replace('\\', '/'))
        elif child_value is self.blender_project_path:
            project = self.root().project()
            self.blender_project_path.set(os.path.join(project.get_away_path(), 'BlenderProjects').replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(BlenderEnvironment, self).compute_child_value(child_value)

    def get_install_paths(self):
        install_disks = ["C:\\software", "D:\\", "C:\\", "C:\\Program Files", "E:\\", "I:\\bin"]
        paths = []
        version = str(self.get_value(self.version))
        for folder_name in ["Blender Foundation", "blender"]:
            for disk in install_disks:
                disk_path = os.path.join(disk, folder_name)
                paths += [
                    disk_path + version,
                    disk_path + ' ' + version,
                    os.path.join(disk_path, version)
                ]
        return paths

    def install_folder_name(self):
        return "Blender Foundation"

    def executable_name(self):
        return 'blender.exe'

    def get_blender_exe(self):
        return os.path.abspath(os.path.join(self.install_path.get(), 'blender.exe'))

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

        additionnal_path = self.additionnal_python_path.get()
        if not isinstance(additionnal_path, list):
            additionnal_path = additionnal_path.split(';')
        for path in additionnal_path:
            PYTHONPATH.append(os.path.abspath(path))
        self._env['PYTHONPATH'] = ';'.join(PYTHONPATH)

    def setup_editor_variable(self, for_rendering):
        super(BlenderEnvironment, self).setup_editor_variable(for_rendering)
        self._env['BLENDER'] = self.get_blender_exe()

    def setup(self, context, for_rendering):
        self.setup_python_path()

        self._env['SMKS_PROJECT_TOOLS_PATH'] = os.path.abspath(str(self.project_tools_path.get()))
        self._env['SMKS_MAYA_PROJECT_PATH'] = os.path.abspath(str(self.blender_project_path.get()))

        bank = self.root().project().get_default_bank()
        if bank:
            self._env['STUDIO_LIBRARY_WORKSPACE'] = bank.get_anim_bank_folder_path(True)
        super(BlenderEnvironment, self).setup(context, for_rendering)

    def install_supa_tools(self, tools=None):
        import sys

        tools_root = os.environ.get('SUPA_TOOLS_ROOT')
        if tools_root is not None and tools_root not in sys.path:
            sys.path.append(tools_root)

    def install(self):
        logger = logging.getLogger('kabaret.smks_studio.blender')
        blender_project = self.blender_project_path.get()
        logger.info("Blender Project: %s" % blender_project)

        tools_root = os.environ.get('SUPA_TOOLS_ROOT')
        if tools_root:
            import sys
            sys.path.append(tools_root)
        else:
            logger.warning('SUPA_TOOLS_ROOT not defined in environ')

        for plugin in self.plugins.mapped_items():
            logger.info("Install plugin: %s" % plugin.name())

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Blender ASCII %(version)s scene\n" \
            "//Name: %(name)s\n" \
            "//Last modified: %(date)s\n" \
            "//Codeset: 1252\n" \
            "requires blender \"%(version)s\";\n" \
            "currentUnit -l centimeter -a degree -t pal;\n"\
            "fileInfo \"application\" \"blender\";\n"\
            "fileInfo \"product\" \"Blender %(version)s\";\n"\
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
        ok, status_message = super(BlenderEnvironment, self).status()
        return (ok and all(plugins_valid)), '\n'.join(["Blender: " + status_message] + plugins_status)

    def copy(self, other_env):
        super(BlenderEnvironment, self).copy(other_env)
        self.additionnal_python_path.set(other_env.additionnal_python_path.get())
        self.plugins.clear()
        for plugin in other_env.plugins.mapped_items():
            self_plugin = self.plugins.add(plugin.name(), plugin.__class__)
            self_plugin.copy(plugin)

