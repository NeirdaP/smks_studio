# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow

from smks_studio.flow.common.action.environment import EditorEnvironments, Environment


class AddAfterEffectsEnvironment(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.SessionParam("")
    after_effects_version = flow.SessionParam("").ui(hidden=True)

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

        version = self.after_effects_version.get()
        if not version:
            self.message.set("Please define the version of After Effects")
            return self.get_result(close=False)
        env = self._environments.add(self.environment_name.get().replace(' ', "_"))
        env.version.set(version)
        self._environments.touch()
        return self.get_result(goto=env.oid())


class AfterEffectsEnvironments(EditorEnvironments):

    ICON = "after_effects"
    NAMESPACE = "AfterEffects"

    create_environment = flow.Child(AddAfterEffectsEnvironment)

    def environment_type(self):
        return AfterEffectsEnvironment


class PhotoshopEnvironments(EditorEnvironments):

    ICON = "photoshop"
    NAMESPACE = "Photoshop"

    create_environment = flow.Child(AddAfterEffectsEnvironment)

    def environment_type(self):
        return PhotoshopEnvironment


class AdobeEnvironment(Environment):
    DEFAULT_VERSION = ""
    _EXE = ""
    _LONG_NAME = "*"

    def install_folder_name(self):
        return os.path.join("Adobe", "Adobe %s" % self._LONG_NAME)

    def executable_name(self):
        if not self._EXE:
            raise NotImplementedError("Cannot find executable name")
        return self._EXE

    def install(self):
        logging.getLogger('kabaret.smks_studio.adobe').debug("Nothing to install")

    def empty_file_content(self, filename):
        import datetime
        file_content = \
            "//Name: %s\n" \
            "//Last modified: %s\n"
        file_content = file_content % (filename, datetime.datetime.now().isoformat().replace('T', ' '))
        return file_content


class AfterEffectsEnvironment(AdobeEnvironment):
    _EXE = "Support Files/AfterFX.exe"
    _LONG_NAME = "After Effects"


class PhotoshopEnvironment(AdobeEnvironment):
    _EXE = "Photoshop.exe"
    _LONG_NAME = "Photoshop"

