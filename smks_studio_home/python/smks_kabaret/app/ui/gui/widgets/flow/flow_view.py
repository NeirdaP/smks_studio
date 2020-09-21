import os
import traceback
import six

from qtpy import QtWidgets, QtGui, QtCore # those import are also to ease custom page dev

from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView, FlowPage, NavigationBar, CustomPageHost
from kabaret.app.ui.gui.widgets.flow.navigator import Navigator


from .flow_form import SmksFlowForm


class SmksFlowPage(FlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(FlowPage, self).__init__(parent)

        self.view = view
        self.session = view.session

        self._navigator = Navigator(
            self.session, root_oid, start_oid
        )
        self._navigator.set_create_view_function(view.create_view)

        self.nav_bar = NavigationBar(self, self._navigator)
        self.nav_ctrl = self.nav_bar.nav_ctrl
        self.nav_oid = self.nav_bar.nav_oid

        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = SmksFlowForm(self, self)

        lo = QtWidgets.QVBoxLayout()
        lo.addWidget(self.nav_bar)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.setLayout(lo)
        lo.addWidget(self.form, 100)
        lo.addWidget(self.custom_page_host, 100)

        self._navigator.add_on_current_changed(self.refresh)

        self._source_view_id = None


class SmksFlowView(FlowView):

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        super(SmksFlowView, self).build_top(top_parent, top_layout, header_parent, header_layout)
        self.menubar.setVisible(False)
        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.addActions(self.menubar.actions())
        self.show_menu_action = QtWidgets.QAction("Show Menu", self)
        self.show_menu_action.setCheckable(True)
        self.addAction(self.show_menu_action)
        self.show_menu_action.toggled[bool].connect(self.menubar.setVisible)

    def add_header_tool(self, tool_id, label, tooltip, f):
        pass

    def remove_header_tool(self, tool_id):
        pass

    def build_page(self, main_parent):
        self.flow_page = SmksFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()
        self.layout().setContentsMargins(10, 0, 10, 5)


class SmksFlowOnePage(FlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(FlowPage, self).__init__(parent)

        self.view = view
        self.session = view.session

        self._oid = start_oid
        self._root_oid = root_oid

        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = SmksFlowForm(self, self)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.setLayout(lo)
        lo.addWidget(self.form, 100)
        lo.addWidget(self.custom_page_host, 100)

        self._source_view_id = None

    def refresh(self):
        oid = self.current_oid()
        view_title = self.session.cmds.Flow.get_source_display(oid)
        self.view.set_view_title(view_title)

        self.clear()

        ui = self.session.cmds.Flow.get_object_ui(oid)
        custom_page = ui.get('custom_page')
        if custom_page:
            self.custom_page_host.host(oid, custom_page)
            self.form.hide()
        else:
            self.custom_page_host.unhost()
            self.form.show()
            self.form.build_roots(oid)

    def goto(self, oid):
        if oid == self.current_oid():
            self.refresh()
        else:
            if not self._oid and not self._root_oid:
                self._root_oid = oid
                self._oid = oid
                self.refresh()
            else:
                views = self.session.find_views(SmksFlowView.view_type_name())
                if not views:
                    target_view = self.session.find_view(
                        SmksFlowView.view_type_name(),
                        create=True
                    )
                else:
                    target_view = None
                    for view in views:
                        if view != self.view:
                            target_view = view
                            break
                if target_view:
                    target_view.goto_request(oid)

    def goto_connected(self, oid):
        self.goto(oid)

    def root_oid(self):
        return self._root_oid

    def current_oid(self):
        return self.session.cmds.Flow.resolve_path(self._oid or self._root_oid)


class SmksFlowOnePageView(SmksFlowView):

    @classmethod
    def view_type_name(cls):
        return "FlowOnePage"

    def build_page(self, main_parent):
        self.flow_page = SmksFlowOnePage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()
        self.layout().setContentsMargins(10, 0, 10, 5)

    def minimumSizeHint(self):
        return self.minimumSize()

    def sizeHint(self):
        return (self.minimumSize() + self.maximumSize()) / 2
