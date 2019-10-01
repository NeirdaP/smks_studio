# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from .constant import ERROR_COLOR


def error_message(message):
    return "<font color=%r>%s</font>" % (ERROR_COLOR, message)
