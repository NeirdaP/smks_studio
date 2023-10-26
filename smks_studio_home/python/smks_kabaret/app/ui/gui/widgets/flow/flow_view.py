import cProfile
import io
import logging
import os
import functools

import six
from kabaret.app import resources
from six import string_types as basestring

from qtpy import QtWidgets, QtGui, QtCore  # those import are also to ease custom page dev

from kabaret import flow
from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView, FlowPage, NavigationBar, CustomPageHost, FlowDialogView
from kabaret.app.ui.gui.widgets.flow.navigator import Navigator

from smks_studio.resources import gui as _  # Import resources, Do not remove
from smks_studio.resources import flow as _  # Import resources, Do not remove


from .flow_form import (
    SmksFlowForm
)


class SmksFlowPage(FlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(FlowPage, self).__init__(parent)

        self.view = view
        self.session = view.session

        self._navigator = Navigator(
            self.session, root_oid, start_oid
        )
        self._start_oid = start_oid
        self._navigator.set_create_view_function(view.create_view)

        self.nav_bar = NavigationBar(self, self._navigator)
        self.nav_ctrl = self.nav_bar.nav_ctrl

        try:
            self.nav_oid = self.nav_bar.nav_oid_bar.nav_oid
        except AttributeError:
            self.nav_oid = self.nav_bar.nav_oid
            
        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = SmksFlowForm(self, self)
        self.settings = QtCore.QSettings(self)

        lo = QtWidgets.QVBoxLayout()
        lo.addWidget(self.nav_bar)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.setLayout(lo)
        lo.addWidget(self.form, 100)
        lo.addWidget(self.custom_page_host, 100)

        self._navigator.add_on_current_changed(self.refresh)

        self._source_view_id = None
        self._load_last_page = False
        self.destroyed.connect(self.store_current_oid)

    def refresh(self):
        from smks_studio.gui.map_browser_widget import MapBrowserPage
        oid = self.current_oid()
        view_title = self.session.cmds.Flow.get_source_display(oid)
        self.view.set_view_title(view_title)

        self.clear()

        self.nav_oid.update_controls()
        self.nav_ctrl.update_controls()

        ui = self.session.cmds.Flow.get_object_ui(oid)
        self.view.set_show_navigation_bar(ui.get('navigation_bar', True))
        custom_page = ui.get('custom_page')
        if custom_page:
            self.custom_page_host.host(oid, custom_page)
            self.form.hide()
        elif self.session.cmds.Flow.is_map(oid):
            custom_page = MapBrowserPage.__module__ + '.' + MapBrowserPage.__name__
            self.custom_page_host.host(oid, custom_page)
            self.form.hide()
        else:
            self.custom_page_host.unhost()
            self.form.show()
            self.form.build_roots(oid)


    def store_current_oid(self):
        self.settings.setValue("page.oid", self.current_oid())

    def closeEvent(self, event):
        self.store_current_oid()
        super(SmksFlowPage, self).closeEvent(event)

    def show_action_dialog(self, action_oid):
        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self.run_action(action_oid, None)
            return

        form_config = self.form.config()
        ui = self.session.cmds.Flow.get_object_ui(action_oid)
        size = ui.get('dialog_size')
        min_size = ui.get('dialog_min_size')
        max_size = ui.get('dialog_max_size')

        if size is not None:
            form_config['dialog_size'] = size
        if min_size is not None:
            form_config['dialog_min_size'] = min_size
        if max_size is not None:
            form_config['dialog_max_size'] = max_size

        dialog = SmksDialogView(
            self.session,
            view_id=None,
            source_view_id=self.view.view_id(),
            parent_widget=self.view,
            start_oid=action_oid,
            root_oid=action_oid,
            form_config=form_config
        )

        dialog.show()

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
            if self.current_oid() == action_oid:
                self.goto(next_oid)
            else:
                self.show_action_dialog(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.view.on_action_result_close()

    def activate_load_last_page(self, active=True):
        """
        If active is True, at the opening of the FlowPage, it load automatically
        the last visited page from the last session.
        """
        self._load_last_page = active

    def showEvent(self, event):
        super().showEvent(event)
        if self._load_last_page and (not self._start_oid or self.current_oid() != self._start_oid):
            oid = self.settings.value("page.oid", "")
            if oid:
                try:
                    self._navigator.goto(oid)
                except (ImportError, KeyError, TypeError) as e:
                    logging.getLogger("kabaret.smks_studio.gui").debug(
                        "GOTO: {}".format(e)
                    )
                    self._navigator.goto(self.root_oid())
            self._load_last_page = False

    def receive_event(self, event, data):
        if event == "flow_touched":
            oid = data["oid"]
            self.custom_page_host.dispatch_touch_event(oid)
            self.form.dispatch_touch_event(oid)

    def sizeHint(self):
        if self.form.isVisible():
            size = self.form.sizeHint()
        else:
            size = self.custom_page_host.sizeHint()
        size.setHeight(size.height()+self.nav_bar.sizeHint().height())
        return size


class DialogForm(SmksFlowForm):

    def __init__(self, page, parent):
        super(DialogForm, self).__init__(page, parent)
        self.setIndentation(5)
        self.setAlternatingRowColors(False)

    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        from smks_kabaret.app.ui.gui.widgets.flow.flow_field import SmksSpaceField

        if name == "message":
            return None

        if relation_type == 'Child':
            self.setIndentation(15)
            SmksSpaceField(parent_item, 5)

        field = super(DialogForm, self).create_field(
            parent_item, related_oid, name,
            relation_type, is_action, is_map, ui_config
        )

        for i in range(self.columnCount()):
            if relation_type == 'Child':
                field.setBackground(i, self.palette().color(QtGui.QPalette.Window).lighter(125))
            else:
                field.setBackground(i, self.palette().color(QtGui.QPalette.Window))


class SmksDialogPage(SmksFlowPage):

    def __init__(self, parent, view, start_oid, root_oid):
        super(FlowPage, self).__init__(parent)

        self._source_view_id = None
        self._load_last_page = False
        self._color_regex = None  # type: None|re.Pattern

        self.view = view  # type: SmksDialogView
        self.session = view.session
        self._update_timer = QtCore.QTimer(self)
        self._update_timer.setInterval(60)
        self._update_timer.setSingleShot(True)

        self._navigator = Navigator(
            self.session, root_oid, start_oid
        )
        self._navigator.set_create_view_function(view.create_view)
        self.form = DialogForm(self, self)
        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()

        self.message_label = QtWidgets.QLabel(self)
        self.post_action_label = QtWidgets.QLabel(self)

        for label in (self.message_label, self.post_action_label):
            label.setTextInteractionFlags(
                QtCore.Qt.TextSelectableByMouse
                | QtCore.Qt.TextSelectableByKeyboard
                | QtCore.Qt.LinksAccessibleByMouse
            )
            label.setOpenExternalLinks(True)

        self.post_action_label.setAlignment(QtCore.Qt.AlignCenter)
        self.post_action_label.setStyleSheet(
            """
            border: 2px solid black;
            """
        )
        self.post_action_label.setWordWrap(True)
        self.post_action_label.hide()

        self.buttons = QtWidgets.QWidget()
        self.buttons.setLayout(QtWidgets.QHBoxLayout())
        self._actions_buttons = []

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(20, 15, 10, 10)
        lo.setSpacing(0)

        info = QtWidgets.QHBoxLayout()
        info.addWidget(self.message_label)
        info.addSpacerItem(QtWidgets.QSpacerItem(30, 0, hData=QtWidgets.QSizePolicy.MinimumExpanding))
        self.help_button = QtWidgets.QPushButton(resources.get_icon(('icons.flow', 'help')), '', self)
        self.help_button.setFixedSize(QtCore.QSize(40, 30))
        self.help_button.clicked.connect(self.execute_help)
        info.addWidget(self.help_button)

        lo.addLayout(info)
        lo.addSpacerItem(QtWidgets.QSpacerItem(0, 30, hData=QtWidgets.QSizePolicy.MinimumExpanding))
        lo.addWidget(self.form)
        lo.addWidget(self.custom_page_host)
        lo.addSpacerItem(QtWidgets.QSpacerItem(0, 10, hData=QtWidgets.QSizePolicy.MinimumExpanding))
        lo.addWidget(self.post_action_label)
        lo.addWidget(self.buttons)

        self.setLayout(lo)

        self._update_timer.timeout.connect(self.update_content)
        self._navigator.add_on_current_changed(self.refresh)

    def receive_event(self, event, data):
        if event == 'flow_touched':
            oid = data['oid']
            if oid.startswith(self.root_oid()):
                self._update_timer.start(60)
                super().receive_event(event, data)

    def handle_action_goto(self, oid, view_target_id, target_type_name):
        if view_target_id is None:
            view_target_id = self.view.view_id()
        view = self.session.find_view(
            view_type_name=target_type_name,
            view_id=view_target_id
        )
        if view is None:
            new_view_id = None
            if view_target_id != '_NEW_':
                new_view_id = view_target_id
            view = self.session.add_view(
                view_type_name=target_type_name,
                view_id=new_view_id, oid=oid
            )
        else:
            view.ensure_visible()
            view.goto_request(oid)

    def handle_error(self, exception, oid):
        """
        function called when the action failed
        :param Exception exception: exception thrown by the action execution
        """
        import traceback
        import logging
        import sys
        import socket

        exc_type, exc_value, exc_traceback = sys.exc_info()
        d = {
            'traceback': ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback)),
            'oid': oid,
            'executable': sys.executable,
            'machine': socket.gethostname(),
        }
        d = "\n".join("{}:\n{}\n".format(key, value) for key, value in d.items())
        exception_content = [str(arg) for arg in exception.args]
        logging.getLogger('kabaret.smks_studio').error("Error when running {}:\n\n<b>{}</b>".format(
            oid, ' '.join(exception_content)
        ), extra=dict(details=d))
        traceback.print_exc()

    def run_action_method(self, action_oid, method_name, button_text):
        """
        Callback for dialog buttons triggering
        """
        try:
            result = self.session.cmds.Flow.call(action_oid, method_name, [button_text], dict())
        except Exception as e:
            self.handle_error(e, action_oid)
            return
        result = result or {}

        # Default result management
        default_view_type = 'Flow'
        goto_oid = result.get('goto')
        if goto_oid is not None:
            target_id = result.get('goto_target')
            target_type = result.get('goto_target_type', default_view_type)
            self.handle_action_goto(goto_oid, target_id, target_type)

        next_oid = result.get('next_action')
        if next_oid is not None:
            self.goto(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.view.on_action_result_close()
            if result.get("refresh", False):
                view = self.session.find_view(
                    view_id=self._source_view_id
                )
                if view:
                    view.ensure_visible()
                    view.refresh()
        elif result.get("refresh", False):
            self.refresh()
        else:
            self.update_content()

    def minimumSizeHint(self):
        return super(SmksDialogPage, self).minimumSizeHint() * 1.1

    def _on_custom_button(self, object_oid, method_name, button):
        self.form.apply_all_edits()
        self.run_action_method(object_oid, method_name, button)

    def find_colored_message(self, message):
        import re
        if not self._color_regex:
            self._color_regex = re.compile(r"<font color=([^>\s]+)>([^\n]+)</font>")
        match = self._color_regex.search(message)
        if match:
            return match.group(1), match.group(2)
        return "", message

    def refresh(self):
        oid = self.current_oid()
        window = self.window()

        ui = self.session.cmds.Flow.get_object_ui(oid)
        label = ui.get("label") or oid.rsplit('/', 1)[-1].title()
        icon = ui.get("icon")
        window.setWindowTitle(label)

        if icon:
            if isinstance(icon, str):
                icon = self._get_icon(icon)
            else:
                icon = self._get_icon(icon[1], icon[0])
            window.setWindowIcon(icon)

        self.clear()

        self.form.show()
        self.form.build_roots(oid)

        # build new buttons
        self._actions_buttons = self.session.cmds.Flow.get_action_buttons(oid)

        self.update_content()

    def execute_help(self):
        oid = self.current_oid()
        result = self.session.cmds.Flow.call(oid + "/help__", "run", [""], dict())

    def update_content(self):
        from kabaret.app import resources as kabaret_resources
        oid = self.current_oid()

        while self.buttons.layout().count():
            btn_widget = self.buttons.layout().takeAt(0)
            w = btn_widget.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

            if not self.session.cmds.Flow.call(oid + "/help__", "allow_context", [""], dict()):
                self.help_button.setVisible(False)

        self.buttons.layout().addStretch(5)
        for button in self._actions_buttons:
            if isinstance(button, basestring):
                btn_widget = QtWidgets.QPushButton(button.title())
                btn_widget.clicked.connect(
                    lambda checked=None, btn_text=button: self._on_button(btn_text)
                )
                icon = self._get_icon_for(button)
                if icon is not None:
                    btn_widget.setIcon(icon)
            else:
                run_oid = button.get('run_oid')
                btn_widget = QtWidgets.QPushButton(
                    button['text'].title().replace("&", "&&"),
                )
                if run_oid:
                    if '/' not in run_oid:
                        object_oid, method_name = oid, run_oid
                    else:
                        object_oid, method_name = run_oid.rsplit('/', 1)
                    btn_widget.clicked.connect(functools.partial(
                        self._on_custom_button, object_oid, method_name, button['text']
                    ))
                else:
                    btn_widget.clicked.connect(self.window().close)
                icon = button.get('icon')
                if icon:
                    if isinstance(icon, tuple):
                        icon = kabaret_resources.get_icon(icon)
                    elif isinstance(icon, str):
                        try:
                            icon = kabaret_resources.get_icon(("icons.gui", icon))
                        except kabaret_resources.ResourcesError:
                            icon = kabaret_resources.get_icon(("icons.flow", icon))
                    btn_widget.setIcon(icon)

                stylesheet = ["QAbstractButton {"]

                background = button.get('background')
                if background:
                    stylesheet.append("background: {};".format(background))
                foreground = button.get('foreground')
                if foreground:
                    stylesheet.append("color: {};".format(foreground))

                stylesheet.append("}")
                btn_widget.setStyleSheet("\n".join(stylesheet))
            self.buttons.layout().addWidget(btn_widget)

        # refresh message label
        message = self.session.cmds.Flow.get_value(oid + '/message')
        self.message_label.setText(message)

        try:
            message = self.session.cmds.Flow.get_value(oid + '/_post_action_message')
        except (flow.MissingChildError, flow.MissingRelationError):
            message = ""

        self.post_action_label.setStyleSheet("")

        if message.strip():
            self.post_action_label.show()
            color_text, message = self.find_colored_message(message)
            color = QtGui.QColor(color_text.strip("'\""))
            if color and color.isValid():
                message = message.replace(color_text, "white")
                self.post_action_label.setStyleSheet(
                    """
                    QLabel {{
                        font-weight: bold;
                        background: {};
                        color: white;
                        border-color: {};
                        border-width: 2px;
                        border-style: solid;
                    }}
                    """.format(color.darker().name(), color.name())
                )
            self.post_action_label.setText(message)
        else:
            self.post_action_label.hide()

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
        super(SmksDialogPage, self).resizeEvent(event)
        self.adjust_buttons_size()

    def get_buttons_list(self):
        return [b for b in self.buttons.children() if isinstance(b, QtWidgets.QAbstractButton)]

    def adjust_buttons_size(self):
        buttons = [b for b in self.get_buttons_list() if b.text()]
        if not buttons:
            return
        btn_size = self.width() / len(buttons)
        btn_size /= 1.5
        height = 30
        for button in buttons:
            button.setMinimumWidth(btn_size)
            height = max(button.sizeHint().height(), height)
        for button in buttons:
            button.setMinimumHeight(height)
        self.buttons.setMinimumHeight(height+10)

    def sizeHint(self):
        from qt_utils.utils import sum_of_margins
        label_size = self.message_label.sizeHint()
        post_action_size = self.post_action_label.sizeHint()
        if self.form.isVisible():
            form_size = self.form.sizeHint()
        else:
            form_size = self.custom_page_host.sizeHint()
        form_size.setHeight(
            form_size.height()+label_size.height()
            + (post_action_size.height() if self.post_action_label.isVisible() else 0)
        )

        margin = sum_of_margins(self.contentsMargins(), self.layout().contentsMargins())

        buttons_width = 0
        buttons_height = 0
        btn_space = self.buttons.layout().spacing()
        for button in self.get_buttons_list():
            btn_size = button.sizeHint()
            buttons_width += btn_space + btn_size.width()
            buttons_height = max(buttons_height, btn_size.height())
        return QtCore.QSize(
            50 + max(buttons_width, form_size.width(), label_size.width())
            + margin.right() + margin.left(),
            form_size.height() + buttons_height + margin.top() + margin.bottom()
        )


class SmksDialogView(FlowDialogView):

    def __init__(
            self, session, view_id, parent_widget,
            source_view_id, start_oid, root_oid, form_config
    ):
        super(FlowDialogView, self).__init__(session, view_id, parent_widget)
        self._scripted_move = True  # for auto reposition
        self._position = QtCore.QPoint()

        self.setWindowFlag(QtCore.Qt.WindowContextHelpButtonHint, False)

        self.setWindowTitle(root_oid.rsplit('/', 1)[-1])
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().setContentsMargins(10, 0, 10, 0)

        self.flow_page = SmksDialogPage(self, self, start_oid, root_oid)
        self.flow_page.set_source_view_id(source_view_id)
        self.flow_page.form.configure(**form_config)

        self.layout().addWidget(self.flow_page)

        desktop = QtWidgets.QApplication.desktop()
        screen = desktop.screenGeometry(self)

        self.setMinimumWidth(int(screen.width()*0.25))
        self.setMaximumSize(int(screen.width()*0.5), int(screen.height()*0.6))
        self.flow_page.form.form_building_ended.connect(self.fitSize)

    def fitSize(self):
        if not self.flow_page.form.invisibleRootItem().childCount():
            self.flow_page.form.hide()
        else:
            self.flow_page.form.show()
            self.flow_page.form.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
            self.flow_page.form.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)

        size = self.flow_page.sizeHint()  # type: QtCore.QSize
        desktop = QtWidgets.QApplication.desktop()
        screen = desktop.screenGeometry(self)
        desktop_height = screen.height()
        desktop_width = screen.width()

        margins = self.layout().contentsMargins()
        size.setWidth(min(size.width()+margins.left()+margins.right(), desktop_width*0.5))
        size.setHeight(min(size.height()+margins.top()+margins.bottom()+20, desktop_height*0.7))

        self.resize(size)
        if self._position.isNull():
            parent = self.parentWidget().window()
            parent_width = parent.width()
            parent_pos = parent.pos()
            x = parent_pos.x() + parent_width/2 - self.width()/2
        else:
            x = self.x()
        self._scripted_move = True  # notify a scripted move
        self.move(x, desktop_height/2 - self.height()/2)  # automatic move to center the dialog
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

    def refresh(self):
        self.flow_page.form.refresh()


class SmksFlowView(FlowView):

    def __init__(self, session, view_id=None, hidden=False, area=None, oid=None, root_oid=None):
        self._cautioned = False
        super(SmksFlowView, self).__init__(session, view_id, hidden, area, oid, root_oid)
        self.flow_page.form.form_building_ended.connect(self.fitSize)

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        super(SmksFlowView, self).build_top(top_parent, top_layout, header_parent, header_layout)
        self.menubar.setVisible(False)
        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.addActions(self.menubar.actions())
        self.show_menu_action = QtWidgets.QAction("Show Menu", self)
        self.show_menu_action.setCheckable(True)
        self.addAction(self.show_menu_action)
        self.show_menu_action.toggled[bool].connect(self.menubar.setVisible)

    def fitSize(self):
        if not self.flow_page.form.invisibleRootItem().childCount():
            self.flow_page.form.hide()
        else:
            self.flow_page.form.show()

        self.flow_page.form.resizeColumnToContents(1)
        self.flow_page.form.resizeColumnToContents(0)

    def add_header_tool(self, tool_id, label, tooltip, f):
        pass

    def remove_header_tool(self, tool_id):
        pass

    def delete_view(self):
        self.about_to_delete()
        self.flow_page.close()
        self.close()
        dock = self.dock_widget()
        self.session.main_window_manager.main_window.removeDockWidget(dock)
        dock.deleteLater()
        self.deleteLater()

    def build_page(self, main_parent):
        self.flow_page = SmksFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )
        self.flow_page.activate_load_last_page()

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
