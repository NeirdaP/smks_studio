# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from ..file.file import File


class Product(flow.Object):
    product = flow.Connection(File)
