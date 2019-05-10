import os
import logging

from kabaret import flow

from . import EditorEnvironments, Environment, PluginEnvironment, PluginEnvironments


class AddAfterFXEnvironment(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    afterfx_version = flow.SessionParam("CS6")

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

        version = self.afterfx_version.get()
        if not version:
            self.message.set("Please define the version of After Effects")
            return self.get_result(close=False)
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.maya_version.set(version)
        self._environments.touch()
        return self.get_result(goto=env.oid())


class AfterFXEnvironments(EditorEnvironments):
    create_environment = flow.Child(AddAfterFXEnvironment)

    def environment_type(self):
        return AfterFXEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        env.version.set("CS6")
        self.touch()


class AfterFXEnvironment(Environment):

    version = flow.Param("CS6", value_type=Environment.version.related_type)

    def __init__(self, parent, name):
        super(AfterFXEnvironment, self).__init__(parent, name)

    def install_folder_name(self):
        return os.path.join("Adobe\Adobe After Effects")

    def executable_name(self):
        return os.path.join('Support Files', 'AfterFX.exe')

    def setup_editor_variable(self):
        pass

    def setup(self, context):
        super(AfterFXEnvironment, self).setup(context)

    def install(self):
        print "Nothing to install"

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Name: %s\n" \
            "//Last modified: %s\n"
        file_content = file_content % (filename, datetime.datetime.now().isoformat().replace('T', ' '))
        return file_content
