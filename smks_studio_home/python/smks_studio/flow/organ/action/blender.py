import logging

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

    def _get_edited_path(self, button):
        return self._scene.filename.get()

    def _get_edited_object(self):
        return self._scene


@ExtensionBasedEditAction.add_editor
class BlenderEditor(AbstractEditor):
    LABEL = 'Blender'
    EDITOR_NAME = 'Blender'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ("blend", )

    def get_default_executable(self):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"
