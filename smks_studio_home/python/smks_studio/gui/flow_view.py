from qtpy import QtCore, QtWidgets
from kabaret.app.ui.gui.widgets.flow import flow_view


class SmksFlowView(flow_view.FlowView):

    def __init__(self, session, view_id=None, hidden=False, area=None, oid=None, root_oid=None):
        super(SmksFlowView, self).__init__(session, view_id, hidden, area, oid, root_oid)

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        super(SmksFlowView, self).build_top(top_parent, top_layout, header_parent, header_layout)
        policy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Maximum)
        policy.setHorizontalStretch(200)
        policy.setVerticalStretch(0)
        self.menubar.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.menubar.setAutoFillBackground(True)
        self.menubar.setSizePolicy(policy)

    def _build(self, top_parent, top_layout, main_parent, header_parent, header_layout):
        super(SmksFlowView, self)._build(top_parent, top_layout, main_parent, header_parent, header_layout)
        self.layout().setContentsMargins(10, 10, 0, 10)

    def add_header_tool(self, tool_id, label, tooltip, f):
        pass

    def remove_header_tool(self, tool_id):
        pass
