# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# TODO: remove it or make something useful from this
print("Hey This thing is not useful anymore %s" % __file__)
raise Exception("Do not use it !")

from kabaret import flow

from ..file.file import File


class Product(flow.Object):
    product = flow.Connection(File)
