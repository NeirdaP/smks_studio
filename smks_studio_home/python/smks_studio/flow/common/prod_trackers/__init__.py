# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction

from smks_studio.flow.common.action.video import ConversionPreset, ConvertVideo

from smks_kabaret.flow import SmksAction

class ProdTrackerError(RuntimeError):
    pass


class InvalidIDError(ProdTrackerError):
    pass

class ProdTrackerAction(SmksAction):

    _task = flow.Parent()

    def allow_context(self, context):
        try:
            self.root().project().production_tracker_client().ICON
        except:
            return bool(self._task._prod_tracker_id.get())
        return super(ProdTrackerAction, self).allow_context(context)

    def _fill_ui(self, ui):
        super(ProdTrackerAction, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON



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

