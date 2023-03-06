# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from .edit_action import ExtensionBasedEditAction, AbstractEditor
from smks_studio.flow.common.action.environment import AbstractEnvironment


class HoudiniEnvironment(AbstractEnvironment):

    @classmethod
    def install_folder_name(cls):
        return "Side Effects Software/Houdini"

    @classmethod
    def executable_name(cls):
        return "houdini"


class BlenderEnvironment(AbstractEnvironment):

    @classmethod
    def install_folder_name(cls):
        return "blender/VALID"

    @classmethod
    def executable_name(cls):
        return "blender"


@ExtensionBasedEditAction.add_editor
class HoudiniEdit(AbstractEditor):
    LABEL = 'Houdini'
    EDITOR_NAME = 'Houdini'
    ICON = 'houdini'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('hip', 'hic')

    def get_executable(self):
        return HoudiniEnvironment("").get_editor()


@ExtensionBasedEditAction.add_editor
class BlenderEdit(AbstractEditor):
    LABEL = 'Blender'
    EDITOR_NAME = 'Blender'
    ICON = 'blender'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('blend',)

    def get_executable(self):
        return BlenderEnvironment("").get_editor()
