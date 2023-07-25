# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_kabaret.flow import SmksObject


class BaseSettings(SmksObject):
    ICON = 'settings'

    def set_settings(self, settings):
        raise NotImplementedError()

    def as_dict(self):
        return dict()
