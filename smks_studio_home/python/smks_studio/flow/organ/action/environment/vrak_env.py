import os
import logging

from kabaret import flow

from . import EditorEnvironments, Environment, PluginEnvironment, PluginEnvironments


class AddVrakEnvironment(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.SessionParam("Vrak")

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

        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        self._environments.touch()
        return self.get_result(goto=env.oid())


class VrakEnvironments(EditorEnvironments):
    create_environment = flow.Child(AddVrakEnvironment)

    def environment_type(self):
        return VrakEnvironment

    def add_default_environment(self):
        self.add("Default")
        self.touch()


class VrakEnvironment(Environment):

    project_name = flow.Computed()
    project_source_path = flow.Computed()

    def __init__(self, parent, name):
        super(VrakEnvironment, self).__init__(parent, name)

    def compute_child_value(self, child_value):
        if child_value is self.project_name:
            self.project_name.set(self.root().project().name())
        elif child_value is self.project_source_path:
            self.project_source_path.set(self.root().project().get_tools_path())
        else:
            super(VrakEnvironment, self).compute_child_value(child_value)

    def executable_name(self):
        import sys
        return os.path.basename(sys.executable)

    def install_folder_name(self):
        import sys
        return os.path.dirname(sys.executable)

    def install(self):
        logging.getLogger('kabaret.organ.vrak').debug("Nothing to install")

    def setup_smks_studio_home(self):
        import smks_studio
        self._env['SMKS_STUDIO_HOME'] = os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        )
        smks_python_home = self._env['SMKS_STUDIO_HOME']
        python_path = self._env.get('PYTHONPATH', '').split(';')
        if smks_python_home not in python_path:
            python_path.append(smks_python_home)
            self._env['PYTHONPATH'] = ';'.join(python_path)

    def setup_editor_variable(self, for_rendering):
        super(VrakEnvironment, self).setup_editor_variable(for_rendering)

        import vrak
        vrak_path = os.path.dirname(vrak.__file__)

        import smks_studio.vrak
        smks_studio_vrak_path = os.path.dirname(smks_studio.vrak.__file__)

        # smks_studio.vrak needs an env var to find the in-project factory code:
        self._env['SMKS_PROJ_PYTHON_PATH'] = self.project_source_path.get()
        self._env['SMKS_PROJ'] = self.project_name.get()

        plugin_paths = [vrak_path, smks_studio_vrak_path]

        self._env['SLOP_PLUGIN_PATH'] = ';'.join(plugin_paths)
        self._env['python_exe'] = self.find_exe()

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Name: %s\n" \
            "//Last modified: %s\n"
        file_content = file_content % (filename, datetime.datetime.now().isoformat().replace('T', ' '))
        return file_content

    def setup(self, context, for_rendering):
        self.setup_smks_studio_home()
        self.setup_python_path()
        super(VrakEnvironment, self).setup(context, for_rendering)
