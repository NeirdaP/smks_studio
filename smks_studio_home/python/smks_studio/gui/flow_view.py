from qtpy import QtCore, QtWidgets
from kabaret.app.ui.gui.widgets.flow import flow_view


class SmksFlowPage(flow_view.FlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(SmksFlowPage, self).__init__(parent, view, start_oid, root_oid)


class SmksFlowView(flow_view.FlowView):

    def __init__(self, session, view_id=None, hidden=False, area=None, oid=None, root_oid=None):
        super(SmksFlowView, self).__init__(session, view_id, hidden, area, oid, root_oid)

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        super(SmksFlowView, self).build_top(top_parent, top_layout, header_parent, header_layout)
        self.menubar.setVisible(False)
        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.addActions(self.menubar.actions())
        self.show_menu_action = QtWidgets.QAction("Show Menu")
        self.show_menu_action.setCheckable(True)
        self.addAction(self.show_menu_action)
        self.show_menu_action.toggled[bool].connect(self.menubar.setVisible)

    def _build(self, top_parent, top_layout, main_parent, header_parent, header_layout):
        super(SmksFlowView, self)._build(top_parent, top_layout, main_parent, header_parent, header_layout)
        self.layout().setContentsMargins(10, 0, 10, 5)

    def build_page(self, main_parent):
        self.flow_page = SmksFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        main_parent.setLayout(lo)
        self.flow_page.refresh()
        self.flow_page.nav_bar.setMaximumHeight(45)


    def add_header_tool(self, tool_id, label, tooltip, f):
        pass

    def remove_header_tool(self, tool_id):
        pass
