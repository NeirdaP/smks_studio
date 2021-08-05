# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction

from smks_studio.flow.common.action.video import ConversionPreset, ConvertVideo


class ProdTrackerError(RuntimeError):
    pass


class InvalidIDError(ProdTrackerError):
    pass


class ProdTrackerClient(flow.Object):

    def __init__(self, parent, name):
        super(ProdTrackerClient, self).__init__(parent, name)

    def connect(self):
        """
        Connect to the ProdTracker api
        :param server_url: api root with protocol e.g. "https://api-company.fatfish.app"
        :param email: login
        :param password: password
        """
        raise NotImplementedError()

    def is_connected(self):
        raise NotImplementedError()

