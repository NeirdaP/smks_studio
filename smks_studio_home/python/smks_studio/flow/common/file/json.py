# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_studio.flow.common.file.file import File


class JsonFile(File):

    def path_extension(self):
        return "json"
