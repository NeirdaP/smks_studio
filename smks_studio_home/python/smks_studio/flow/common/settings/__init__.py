# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow


class BaseSettings(flow.Object):
    ICON = 'settings'

    def set_settings(self, settings):
        raise NotImplementedError()

    def as_dict(self):
        return dict()
