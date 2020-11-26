# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow

from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.action.environment import EditorEnvironments, Environment


class AddSubstanceEnvironment(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.SessionParam("Substance")
    substance_version = flow.SessionParam("2019.1.0.3020")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new After Effects environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("Please define the environment name")
            return self.get_result(close=False)

        version = self.substance_version.get()
        if not version:
            self.message.set("Please define the version of Maya")
            return self.get_result(close=False)
        try:
            version = int(version)
        except ValueError:
            version = int(version.lower().replace("maya", "").strip())
            
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        self._environments.touch()
        env.version.set(str(version))
        return self.get_result(goto=env.oid())


class SubstanceEnvironments(EditorEnvironments):
    create_environment = flow.Child(AddSubstanceEnvironment)

    def environment_type(self):
        return SubstanceEnvironment


class OpenShelfAction(ExploreEditAction):

    ICON = 'folder'

    _env = flow.Parent()

    def _get_edited_path(self, button):
        path = self._env.shelf_path.get()
        try:
            os.makedirs(path)
        except:
            pass
        return path


class SmksSubstancePlugins(flow.values.MultiChoiceValue):

    def choices(self):
        from smks_studio.flow.common.dcc_scripts.substance_painter import plugins
        plugins_dir = os.path.dirname(plugins.__file__)
        return [plugin for plugin in os.listdir(plugins_dir) if os.path.isdir(os.path.join(plugins_dir, plugin))]

    def get_folders(self):
        from smks_studio.flow.common.dcc_scripts.substance_painter import plugins
        plugins_dir = os.path.dirname(plugins.__file__)
        return [os.path.join(plugins_dir, plugin) for plugin in self.get()]


class SubstanceEnvironment(Environment):

    DEFAULT_VERSION = "6.1.1"

    shelf_name = flow.Param("SupaShelf")
    shelf_path = flow.Computed()
    open_shelf = flow.Child(OpenShelfAction)
    plugins = flow.Param([], SmksSubstancePlugins)

    def __init__(self, parent, name):
        super(SubstanceEnvironment, self).__init__(parent, name)

    def compute_child_value(self, child_value):
        if child_value is self.shelf_path:
            try:
                default_bank = self.root().project().banks.get_default_bank()
            except AttributeError:
                substance_path = os.path.join(self.root().project().get_tools_path(), 'Substance', 'Shelf')
                self.shelf_path.set(substance_path)
            else:
                self.shelf_path.set(default_bank.sources.path())
        else:
            return super(SubstanceEnvironment, self).compute_child_value(child_value)

    def executable_name(self):
        return "Substance Painter"

    def install_folder_name(self):
        return "Allegorithmic/SubstancePainter"

    def install(self):
        logging.getLogger('kabaret.organ.substance').debug("Nothing to install")

    def setup_plugins(self):
        import shutil
        for plugin in self.plugins.get_folders():
            dst_path = os.path.join(os.path.expanduser('~'), "Documents", "Allegorithmic",
                                    "Substance Painter", "plugins", os.path.basename(plugin))
            try:
                shutil.copytree(plugin, dst_path, dirs_exist_ok=True)
            except TypeError:  # python < 3.8
                try:
                    shutil.rmtree(dst_path, ignore_errors=True)
                except OSError:
                    pass
                shutil.copytree(plugin, dst_path)

    def setup_editor_variable(self, for_rendering):
        try:
            import _winreg as winreg
        except ImportError:
            try:
                import winreg
            except:
                raise NotImplementedError("setup_editor_variable: Only implemented for Windows")

        super(SubstanceEnvironment, self).setup_editor_variable(for_rendering)
        self.setup_plugins()
        # Use this to run a startup script
        # self._env["SUBSTANCE_PAINTER_PLUGINS_PATH"] = r"E:\system\profiles\firegreen\Desktop\tmp\substance_script"
        self._env["PYTHONPATH"] = ''  # remove python path because substance does not like P: in PythonPath

        ShelfPath = self.shelf_path.get()

        if not ShelfPath:
            return

        if not os.path.exists(ShelfPath):
            os.makedirs(ShelfPath)

        shelf_key_name = "Software\\Allegorithmic\\Substance Painter\\Shelf"
        paths_key_name = os.path.join(shelf_key_name, "pathInfos")

        ShelfStatus = "false"  # false = not disabled

        supa_shelf_key = ''
        shelf_name = self.shelf_name.get().lower()

        try:
            RegConnection = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)

            # Open registry key
            shelf_key = winreg.CreateKeyEx(RegConnection, shelf_key_name, 0, winreg.KEY_SET_VALUE)
            paths_key = winreg.CreateKeyEx(RegConnection, paths_key_name, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
        except OSError:
            import traceback
            traceback.print_exc()
            return

        try:
            path_size = int(winreg.QueryValueEx(paths_key, "size")[0])
        except OSError:
            path_size = 0

        # Iterate over each sub-key to find the biggest Shelf number
        for x in range(path_size):
            sub_key_name = winreg.EnumKey(paths_key, x)

            sub_key = winreg.OpenKey(RegConnection, os.path.join(paths_key_name, sub_key_name), 0, winreg.KEY_READ)
            name = winreg.QueryValueEx(sub_key, "name")[0].lower()
            sub_key.Close()

            if name == shelf_name:
                supa_shelf_key = sub_key_name
                break

        if supa_shelf_key:
            supa_shelf_key = winreg.OpenKey(RegConnection, os.path.join(paths_key_name, supa_shelf_key), 0, winreg.KEY_SET_VALUE)
        else:
            # Create the new Key and add its values
            path_size = path_size + 1
            supa_shelf_key = winreg.CreateKey(paths_key, str(path_size))
            winreg.SetValueEx(paths_key, "size", 0, winreg.REG_DWORD, path_size)

        winreg.SetValueEx(supa_shelf_key, "disabled", 0, winreg.REG_SZ, ShelfStatus)
        winreg.SetValueEx(supa_shelf_key, "name", 0, winreg.REG_SZ, shelf_name)
        winreg.SetValueEx(supa_shelf_key, "path", 0, winreg.REG_SZ, ShelfPath)

        winreg.SetValueEx(shelf_key, "writableShelf", 0, winreg.REG_SZ, shelf_name)

        # Finish
        supa_shelf_key.Close()
        paths_key.Close()
        shelf_key.Close()

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Name: %s\n" \
            "//Last modified: %s\n"
        file_content = file_content % (filename, datetime.datetime.now().isoformat().replace('T', ' '))
        return file_content

    def setup(self, context, for_rendering):
        super(SubstanceEnvironment, self).setup(context, for_rendering)
