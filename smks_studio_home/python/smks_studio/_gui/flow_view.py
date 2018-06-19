from qtpy import QtWidgets
from kabaret.app.ui.gui.widgets.flow import flow_view


class SmksFlowView(flow_view.FlowView):

    def __init__(self, session, main_window_manager, parent, oid=None, root_oid=None):
        super(SmksFlowView, self).__init__(session, main_window_manager, parent, oid, root_oid)

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        super(SmksFlowView, self).build_top(top_parent, top_layout, header_parent, header_layout)
        policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Maximum)
        policy.setHorizontalStretch(200)
        policy.setVerticalStretch(0)
        self.menubar.setSizePolicy(policy)

    def add_header_tool(self, tool_id, label, tooltip, f):
        pass
