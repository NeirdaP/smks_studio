import logging
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class BlenderEdit(EditAction):

    ICON = 'blender'

    EDITOR_NAME = 'Blender'

    _scene = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"

    def initialize_blender_template(self, button):
        """
        Initialize blender template by copying the template folder into blender folder,
        if there is no blender template, do nothing
        :return: the name of the template
        """
        return ""

    def _get_edited_path(self, button):
        return self._get_edited_object().filename.get()

    def _get_edited_object(self):
        return self._scene

    def get_blender(self, button):
        executable = self._get_executable(button)

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2."):
                blender_dir = os.path.join(blender_dir, element)
                break
        return executable, blender_dir

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.blender import run_startup, run_worker

        executable, blender_dir = self.get_blender(button)
        template = self.initialize_blender_template(button)

        args = [executable]
        blender_object = self._get_edited_object()

        if template:
            args += ["--app-template", template]

        if blender_object and blender_object.exists.get():
            args.append(blender_object.filename.get())

        return args


@ExtensionBasedEditAction.add_editor
class BlenderEditor(AbstractEditor):
    LABEL = 'Blender'
    EDITOR_NAME = 'Blender'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ("blend", )

    def get_default_executable(self):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"
