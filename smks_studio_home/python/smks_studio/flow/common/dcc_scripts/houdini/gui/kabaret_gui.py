from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView, CustomPageHost
from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
from smks_kabaret.app.ui.gui.widgets.flow.flow_form import SmksFlowForm, SmksActionField
from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksDialogView
from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager

from qtpy import QtCore, QtWidgets

import hou

from smks_studio.resources import gui as _  # Import resources, Do not remove


class HoudiniWindowManager(SmksWindowManager):

    def __init__(self, session):
        SmksWindowManager.__init__(self, session, self.find_main_window(), True)

    def find_main_window(self):
        import hou

        main_window = hou.qt.mainWindow()

        return main_window

    def create_docked_view_dock(self, view, hidden=True, area=None):

        dock = HoudiniDock(view)
        dock.setParent(self.find_main_window(), QtCore.Qt.Window)

        dock.setObjectName('Kabaret_%i' % (len(self._docks),))
        dock.setWindowTitle("Kabaret Context")

        # Auto tabify views of matching type name:
        self._docks.append(dock)

        if hidden:
            dock.hide()
        return dock


class HoudiniDock(QtWidgets.QWidget):

    def __init__(self, view, parent=None):
        super(HoudiniDock, self).__init__(parent)
        self.setLayout(QtWidgets.QVBoxLayout())
        self.view = view
        self.setWidget(view)
        self.workspace_control = ""

    def setWidget(self, widget):
        child = self.layout().takeAt(0)
        while child:
            child.deleteLater()
            child = self.layout().takeAt(0)
        self.layout().addWidget(widget)

    def showRepr(self):
        return dict()


class HoudiniActionField(SmksActionField):
    def build(self):
        super(HoudiniActionField, self).build()
        tree = self.treeWidget()
        self.setItemWidget(0, tree.itemWidget(self, 1))


class HoudiniFlowForm(SmksFlowForm):
    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        session = self.page.session

        if is_action:
            return HoudiniActionField(parent_item, session, related_oid, ui_config)
        return super(HoudiniFlowForm, self).create_field(parent_item, related_oid, name,
                                                         relation_type, is_action, is_map, ui_config)


class HoudiniFlowPage(QtWidgets.QWidget):

    def __init__(self, parent, view, start_oid, root_oid):
        super(HoudiniFlowPage, self).__init__(parent)

        self._current_oid = start_oid
        self._current_oid = root_oid

        self.view = view
        self.session = view.session

        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = HoudiniFlowForm(self, self)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.setLayout(lo)
        lo.addWidget(self.form, 100)
        lo.addWidget(self.custom_page_host, 100)

        self._source_view_id = None

    def root_oid(self):
        return self._root_oid

    def current_oid(self):
        return self._current_oid

    def set_source_view_id(self, source_view_id):
        '''
        Used by run_action to find affected vie by stuffs like 'goto' request
        '''
        self._source_view_id = source_view_id

    def open(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def goto(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def goto_connected(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def show_action_dialog(self, action_oid):
        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self.run_action(action_oid, None)
            return

        dialog = SmksDialogView(
            self.session,
            view_id=None,
            source_view_id=self.view.view_id(),
            parent_widget=self.view,
            start_oid=action_oid,
            root_oid=action_oid,
            form_config=self.form.config()
        )
        dialog.show()

    def run_action(self, action_oid, button):

        result = self.session.cmds.Flow.run_action(action_oid, button)
        result = result or {}

        if result.get('refresh', False):
            self.refresh()

        goto_oid = result.get('goto')
        if goto_oid is not None:
            target = result.get('goto_target', self._source_view_id)
            if target is None:
                target = self.view.view_id()
            view_type_name = result.get('goto_target_type', 'Flow')
            view = self.session.find_view(
                view_type_name=view_type_name,
                view_id=target
            )
            if view is None:
                new_view_id = None
                if target != '_NEW_':
                    new_view_id = target
                view = self.session.add_view(
                    view_type_name=view_type_name,
                    view_id=new_view_id
                )
            view.goto_request(goto_oid)

        next_oid = result.get('next_action')
        if next_oid is not None:
            self.goto(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.view.on_action_result_close()

    def clear(self):
        self.form.clear()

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

    def receive_event(self, event, data):
        if event == 'flow_touched':
            oid = data['oid']
            self.custom_page_host.dispatch_touch_event(oid)
            root = self.form.invisibleRootItem()
            for i in range(root.childCount()):
                item = root.child(i)
                item.on_touch_event(oid=oid)


class HoudiniFlowContextView(FlowContextView):

    @classmethod
    def view_type_name(cls):
        return FlowView.view_type_name()

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        pass

    def build_page(self, main_parent):
        self.flow_page = HoudiniFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()

