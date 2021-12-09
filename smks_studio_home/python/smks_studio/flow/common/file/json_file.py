# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.common_resources_file import InitializeCommonResourceAction
from ..action.edit_action import TextEditorsAction
from .file import File


class JsonFile(File):

    edit = flow.Child(TextEditorsAction)

    def path_extension(self):
        return "json"


class JsonCommonResource(JsonFile):
    """
    Common Resource of type JsonFile
    """
    ICON = 'settings'

    init_resource = flow.Child(InitializeCommonResourceAction).ui(label='Initialize from base')
