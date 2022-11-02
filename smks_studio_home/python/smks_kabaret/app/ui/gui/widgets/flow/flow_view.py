import os
import six

from qtpy import QtWidgets, QtGui, QtCore  # those import are also to ease custom page dev

from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView, FlowPage, NavigationBar, CustomPageHost, FlowDialogView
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

    def receive_event(self, event, data):

        if event == "flow_touched":
            oid = data["oid"]
            self.custom_page_host.dispatch_touch_event(oid)
            self.form.dispatch_touch_event(oid)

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

    def sizeHint(self):
        if self.form.isVisible():
            size = self.form.sizeHint()
        else:
            size = self.custom_page_host.sizeHint()
        size.setHeight(size.height()+self.nav_bar.sizeHint().height())
        return size

    def run_action(self, action_oid, button):
        result = self.session.cmds.Flow.run_action(action_oid, button)
        result = result or {}

        if result.get('refresh', False):
            self.refresh()

        default_view_type = 'Flow'
        goto_oid = result.get('goto')
        if goto_oid is not None:
            target = result.get('goto_target', self._source_view_id)
            if target is None:
                target = self.view.view_id()
            view_type_name = result.get('goto_target_type', default_view_type)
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
            else:
                view.ensure_visible()
            view.goto_request(goto_oid)

        next_oid = result.get('next_action')
        if next_oid is not None:
            self.goto(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.view.on_action_result_close()

class DialogPage(SmksFlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(FlowPage, self).__init__(parent)

        self.view = view
        self.session = view.session

        self._navigator = Navigator(
            self.session, root_oid, start_oid
        )
        self._navigator.set_create_view_function(view.create_view)
        self.form = SmksFlowForm(self, self)
        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.buttons = QtWidgets.QDialogButtonBox()

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        lo.addWidget(self.form, 85)
        lo.addWidget(self.custom_page_host, 85)
        lo.addStretch(5)
        lo.addWidget(self.buttons, 10)

        self.setLayout(lo)

        self._navigator.add_on_current_changed(self.refresh)
        self._source_view_id = None

    def refresh(self):
        oid = self.current_oid()
        view_title = self.session.cmds.Flow.get_source_display(oid)
        self.view.set_view_title(view_title)

        self.clear()

        self.form.show()
        self.form.build_roots(oid)

        # build new buttons
        buttons = self.session.cmds.Flow.get_action_buttons(oid)
        self.buttons.clear()
        for button in buttons:
            b = self.buttons.addButton(button.title(), QtWidgets.QDialogButtonBox.ActionRole)
            b.clicked.connect(
                lambda checked=None, btn_text=button: self._on_button(btn_text)
            )
            icon = self._get_icon_for(button)
            if icon is not None:
                b.setIcon(icon)
        self.adjust_buttons_size()

    def _get_icon(self, icon_name, resource_folder='icons.flow'):
        from kabaret.app import resources
        if isinstance(icon_name, six.string_types):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get_icon(icon_ref, self)
        except resources.NotFoundError as err:
            return None
        return icon

    def _get_icon_for(self, text, resource_folder='icons.status'):
        if text is None:
            return None
        first_word = text.split(' ', 1)[0]
        return self._get_icon(first_word.upper(), resource_folder)

    def _on_button(self, button):
        self.form.apply_all_edits()
        self.run_action(self._navigator.current_oid(), button)

    def resizeEvent(self, event):
        super(DialogPage, self).resizeEvent(event)
        self.adjust_buttons_size()

    def adjust_buttons_size(self):
        btn_size = self.width() / len(self.buttons.buttons())
        btn_size /= 1.5
        for button in self.buttons.buttons():
            button.setMinimumWidth(btn_size)

    def sizeHint(self):
        if self.form.isVisible():
            size = self.form.sizeHint()
        else:
            size = self.custom_page_host.sizeHint()
        buttons_width = 0
        buttons_height = 0
        for button in self.buttons.buttons():
            btn_size = button.sizeHint()
            buttons_width += self.buttons.layout().spacing() + btn_size.width()
            buttons_height = max(buttons_height, btn_size.height())
        return QtCore.QSize(25+max(buttons_width, size.width()), 25+size.height()+buttons_height)


class SmksDialogView(FlowDialogView):

    def __init__(self, session, view_id, parent_widget, source_view_id, start_oid, root_oid, form_config):
        super(FlowDialogView, self).__init__(session, view_id, parent_widget)
        self._scripted_move = True  # for auto reposition
        self._position = QtCore.QPoint()

        self.setWindowTitle(root_oid)
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().setContentsMargins(0, 0, 0, 0)

        self.flow_page = DialogPage(self, self, start_oid, root_oid)
        self.flow_page.set_source_view_id(source_view_id)
        self.flow_page.form.configure(**form_config)

        self.layout().addWidget(self.flow_page)

        desktop = QtWidgets.QApplication.desktop()
        screen = desktop.screenGeometry(0)

        sg = QtWidgets.QSizeGrip(self)
        sg.setMinimumSize(5, 5)
        self.layout().addWidget(sg, 0, QtCore.Qt.AlignRight)
        self.setMinimumSize(400, 200)
        self.setMaximumSize(int(screen.width()*0.8), int(screen.height()*0.8))
        self.flow_page.form.form_building_ended.connect(self.fitSize)

    def fitSize(self):
        size = self.flow_page.sizeHint()
        desktop = QtWidgets.QApplication.desktop()
        height = desktop.screenGeometry(0).height()
        self.setMinimumHeight(int(min(size.height()*0.7, height*0.8)))
        self.setMinimumWidth(size.width()*0.8)
        self.resize(size)
        if self._position.isNull():
            width = desktop.screenGeometry(0).width()
            x = width/2 - self.width()/2
        else:
            x = self.x()
        self._scripted_move = True  # notify a scripted move
        self.move(x, height/2 - self.height()/2)  # automatic move to center the dialog
        self._scripted_move = False

    def showEvent(self, e):
        super(SmksDialogView, self).showEvent(e)
        self.fitSize()
        self._scripted_move = False

    def moveEvent(self, event):
        """
        if user move the window, do not reposition window automatically
        _scripted_move attribute define if the moveEvent has been triggered by the
        code or by the user
        """
        super(SmksDialogView, self).moveEvent(event)
        if not self._scripted_move:
            self._position = event.pos()


class SmksFlowView(FlowView):

    def __init__(self, session, view_id=None, hidden=False, area=None, oid=None, root_oid=None):
        self._cautioned = False
        super(SmksFlowView, self).__init__(session, view_id, hidden, area, oid, root_oid)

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

    def receive_event(self, event, data):
        # print('   --- FlowView got event', event, data)
        if event == 'flow_touched':
            try:
                self.flow_page.receive_event(event, data)
            except RuntimeError:
                if not self._cautioned:
                    QtWidgets.QMessageBox.critical(self, "Error while updating data",
                                                   "Kabaret met an error while updating data\n"
                                                   "You should restart Kabaret.")
                    self._cautioned = True
                else:
                    raise


class SmksFlowContextView(SmksFlowView):
    """
    Flow View for Kabaret Context in DCC, show a specific page specified
    by the environment variable KABARET_CONTEXT_OID
    """

    @classmethod
    def get_context_oid(cls):
        return os.environ.get('KABARET_CONTEXT_OID')

    @classmethod
    def view_type_name(cls):
        return FlowView.view_type_name()

    def __init__(
        self, session, view_id=None, hidden=False, area=None,
    ):
        self._context_oid = self.get_context_oid()
        super(SmksFlowContextView, self).__init__(
            session, view_id=view_id, hidden=hidden, area=area,
            oid=self._context_oid, root_oid=self._context_oid
        )

        self.set_view_title("Kabaret Context")

    def create_view(self, oid=None):
        if oid is None:
            oid = self.get_context_oid()
        self.duplicate_view(oid=oid)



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

    def sizeHint(self):
        if self.form.isVisible():
            size = self.form.sizeHint()
        else:
            size = self.custom_page_host.sizeHint()
        return size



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
