# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from ..action.edit_action import TextEditorsAction
from .file import File


class JsonFile(File):

    edit = flow.Child(TextEditorsAction)

    def path_extension(self):
        return "json"
