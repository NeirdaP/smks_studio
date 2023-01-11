from kabaret.app import resources
from qtpy import QtWidgets, QtCore
from kabaret.app.ui.gui.widgets.flow.flow_view import CustomPageHost
from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksDialogView

from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksFlowContextView
from smks_kabaret.app.ui.gui.widgets.flow.flow_form import SmksFlowForm, SmksActionField


class ResolveActionField(SmksActionField):
    def build(self):
        tree = self.treeWidget()
        self.button = QtWidgets.QPushButton('%s' % (self._label,), tree)
        self.setItemWidget(0, self.button)
        self.button.clicked.connect(self.show_action_dialog)
        icon = self._get_config_icon()
        if icon is not None:
            self.button.setIcon(icon)

        if self.ui_config.get('tooltip'):
            self.button.setToolTip(self.ui_config.get('tooltip'))
            self.button.setStatusTip(self.ui_config.get('tooltip'))
        self.setSizeHint(0, QtCore.QSize(100, 50))
        self.button.setMaximumHeight(40)
        self.button.setStyleSheet(
            "border-radius: 20px;"
        )


class ResolveFlowForm(SmksFlowForm):

    def __init__(self, page, parent):
        super(ResolveFlowForm, self).__init__(page, parent)
        self.setIndentation(0)
        self.form_building_ended.connect(self._update_dialog_size)
        self.setSelectionMode(self.NoSelection)

    def _update_dialog_size(self):
        margins = self.window().contentsMargins()
        size = self.sizeHint()
        size.setHeight(size.height()*1.1+margins.bottom()*4+10)
        self.window().resize(size)

    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        session = self.page.session
        if is_action:
            return ResolveActionField(parent_item, session, related_oid, ui_config)
        return super(ResolveFlowForm, self).create_field(parent_item, related_oid, name,
                                                      relation_type, is_action, is_map, ui_config)


class ResolveFlowPage(QtWidgets.QWidget):

    def __init__(self, parent, view, start_oid, root_oid):
        super(ResolveFlowPage, self).__init__(parent)

        self._current_oid = start_oid
        self._current_oid = root_oid

        self.view = view
        self.session = view.session

        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = ResolveFlowForm(self, self)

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
        dialog.setStyleSheet("""
        QAbstractButton {
            height: 30px;
            border-radius: 15px;
        }
        """)
        dialog.show()
        dialog.resize(dialog.sizeHint()*1.1)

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

        self.window().raise_()
        self.window().show()
        self.window().activateWindow()
        print("Action {} Ended !".format(action_oid))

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


class ResolveFlowView(SmksFlowContextView):

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        self.menubar.setVisible(False)

    def apply_skin(self):
        from qtpy import QtGui

        from .utils import get_resolve_stylesheet
        from smks_studio.resources import font as _  # mandatory for getting lexend

        self.flow_page.form.setStyleSheet(get_resolve_stylesheet())
        font = QtGui.QFont("lexend", 9)
        self.setFont(font)

    def build_page(self, main_parent):

        self.flow_page = ResolveFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()
        self.apply_skin()
