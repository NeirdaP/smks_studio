from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app.ui.gui.widgets.editors import editor_factory
from kabaret.app.resources import get_icon, get_pixmap

from .layout import FlowLayout


class Form(QtWidgets.QFrame):

    def __init__(self, parent):
        super(Form, self).__init__(parent)

        self.form_layout = FlowLayout(self)
        self.setLayout(self.form_layout)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)

    def clear(self):
        while self.form_layout.count():
            item = self.form_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def addWidget(self, widget):
        self.form_layout.addWidget(widget)

    def addItem(self, item):
        self.form_layout.addItem(item)


class FileViewer(QtWidgets.QFrame):

    class Editor(QtWidgets.QWidget):

        def __init__(self, parent, session, oid, editor_type, ui_config):
            super(FileViewer.Editor, self).__init__(parent)
            # self.setFlags(QtCore.Qt.ItemIsEnabled)  # not selectable

            self.ui_config = ui_config
            self.session = session
            self.oid = oid

            lo = QtWidgets.QHBoxLayout()
            self.setLayout(lo)
            lo.setSpacing(0)
            lo.setContentsMargins(0,0,0,0)

            self._editor = editor_factory().create(
                self, editor_type, self.ui_config
            )

            getter = self._get_value
            if self._editor.needs_choices():
                getter = self._get_value_and_choices
            self._editor.configure(getter, self._set_value)

            self._editor.set_editable(self.ui_config.get('editable', True))

            self._editor.setToolTip(self.ui_config.get('tooltip', None))

            self.layout().addWidget(self._editor, stretch=100)
            self.layout().addStretch()

            self._editor.update()

        def _get_value_and_choices(self):
            value = self._get_value()
            choices = self.session.cmds.Flow.get_value_choices(self.oid)
            return value, choices

        def _get_value(self):
            return self.session.cmds.Flow.get_value(self.oid)

        def _set_value(self, new_value):
            self.session.cmds.Flow.set_value(self.oid, new_value)
            self._editor.update()

    def __init__(self, parent, session, view):
        super(FileViewer, self).__init__(parent)
        self.session = session
        self.view = view
        self.file = None
        self.file_path = ''
        self.width_step = 300
        self._current_oid = ''

        self.main_layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.main_layout)

        self.hide_button = QtWidgets.QPushButton("hide")
        self.hide_button.clicked.connect(self.hide)
        self.main_layout.addWidget(self.hide_button)

        self.thumbnail_label = QtWidgets.QLabel(self)
        self.thumbnail_label.setMinimumSize(self.width_step * 0.8, self.width_step * 0.8)
        self.thumbnail_label.setMaximumSize(self.width_step, self.width_step)
        self.thumbnail_label.setAlignment(QtCore.Qt.AlignCenter)
        self.thumbnail_label.setStyleSheet("QLabel {"
                                     " background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0.5, "
                                     " stop: 0 rgb(60,85,90), stop: 1.0 rgb(90,100,120));"
                                     " color: #080305;"
                                     " border: 2px solid rgb(200, 180, 170); margin: 0; "
                                     " padding: 2px;"
                                     " border-radius: 0;"
                                     "}")

        self.thumbnail_edit_btn = QtWidgets.QLabel(self.thumbnail_label)
        self.submenu_pixmap = get_pixmap('icons.gui', 'options').scaled(32, 32)
        self.thumbnail_edit_btn.setPixmap(self.submenu_pixmap)
        self.thumbnail_edit_btn.setMaximumSize(40, 40)
        self.thumbnail_edit_btn.setAlignment(QtCore.Qt.AlignRight)
        self.thumbnail_edit_btn.setStyleSheet("border: none; background: none;")
        self.thumbnail_edit_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.thumbnail_edit_btn.installEventFilter(self)

        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.thumbnail_actions = []

        layout = QtWidgets.QVBoxLayout()
        layout.addStretch(70)
        layout.addWidget(self.thumbnail_edit_btn, 30, alignment=QtCore.Qt.AlignRight)
        self.thumbnail_label.setLayout(layout)

        self.path_lbl = QtWidgets.QLabel(self)
        self.path_lbl.setMargin(8)

        self.form = Form(self)
        self.form.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)
        self.form.layout().setSpacing(2)
        self.form.setMinimumWidth(self.width_step)
        self.form.setMaximumWidth(self.width_step*1.1)

        self.buttons_layout = QtWidgets.QHBoxLayout()

        v_layout = QtWidgets.QVBoxLayout(self)
        v_layout.addWidget(self.path_lbl, 10)
        v_layout.addWidget(self.form, 80)
        v_layout.addLayout(self.buttons_layout, 10)
        v_layout.addStretch()

        layout = QtWidgets.QHBoxLayout()
        self.layout().addLayout(layout)
        layout.addWidget(self.thumbnail_label, 20)
        layout.addLayout(v_layout, 70)
        layout.addStretch(10)

        self.setStyleSheet(
            "QAbstractButton {"
            " border: 1px solid palette(light);"
            "} "
            "QAbstractButton:hover {"
            " border: 1px solid palette(mid);"
            "} "
            "QAbstractButton:pressed {"
            " border: 1px solid palette(dark);"
            "}"
        )

        self.setAutoFillBackground(True)
        self.thumbnail_edit_btn.setAutoFillBackground(True)

        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)

    def current_oid(self):
        return self._current_oid

    def set_item(self, category, path):
        current_object = self.view.current_object()

        self.file = current_object.get_file(category, path)
        self.file_path = self.file.path.get()
        self._current_oid = self.file.oid()
        self.rebuild_form()

    def rebuild_form(self):
        session = self.view.session
        self.form.clear()
        if not self._current_oid:
            return

        self.thumbnail_label.setPixmap(QtGui.QPixmap(self.file.get_thumbnail_path()))

        relations, mapped_names = session.cmds.Flow.ls(self._current_oid, context='Flow.details', show_hidden=False)

        self.reformat_path_label()

        for (relation_name, relation_type, is_action, is_map, ui_config) in relations:
            child_oid = self._current_oid + '/' + relation_name
            text = ui_config.get('label')
            if text is None:
                text = ' '.join(relation_name.split('_'))
                text = text.title()
            self.make_field(child_oid, relation_type, ui_config, text, session)

        actions = session.cmds.Flow.get_object_actions(self._current_oid)
        action_btns = []
        actions_path = []
        for index, group, path, data in actions:
            ui_data = data.get('ui', {})
            text = ui_data.get('label')
            if text is None:
                text = ' '.join(path[-1].split('_'))
                text = text.title()
            editor = QtWidgets.QPushButton()
            icon = data.get('action_icon')
            if icon:
                if not isinstance(icon, tuple):
                    icon = ('icons.flow', icon)
                editor.setIcon(get_icon(icon))
            else:
                editor.setText(text)
            editor.setToolTip(text)
            if ui_data.get('hidden', False):
                editor.setHidden(True)
            editor.clicked.connect(lambda _oid=data['oid']: self.run_action(_oid))
            action_btns.append(editor)
            actions_path.append(path)

        self.update_actions(action_btns)

        for action in self.thumbnail_actions:
            self.removeAction(action)
        self.thumbnail_actions = []
        thumb_actions = session.cmds.Flow.get_object_actions(self._current_oid, 'thumbnail')
        for index, group, path, data in thumb_actions:
            if path in actions_path:
                continue
            ui_data = data.get('ui', {})
            text = ui_data.get('label')
            if text is None:
                text = ' '.join(path[-1].split('_'))
                text = text.title()
            action = QtWidgets.QAction(text, self.thumbnail_edit_btn)
            icon = data.get('action_icon')
            if icon:
                if not isinstance(icon, tuple):
                    icon = ('icons.flow', icon)
                action.setIcon(get_icon(icon))
            action.triggered.connect(lambda _oid=data['oid']: self.run_action(_oid))
            self.thumbnail_actions.append(action)
        for action in self.thumbnail_actions:
            self.addAction(action)
        self.thumbnail_edit_btn.update()

    def make_field(self, oid, relation_type, ui_config, text, session):
        if relation_type in ('Param', 'Computed'):
            widget = QtWidgets.QWidget(self)
            hl = QtWidgets.QHBoxLayout(widget)
            hl.setContentsMargins(0, 0, 0, 0)
            widget.setLayout(hl)
            if text:
                label = QtWidgets.QLabel(widget)
                label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                label.setMinimumHeight(20)
                label.setMinimumWidth(100)
                label.setMargin(5)
                label.setText(text)

                hl.addWidget(label, 20, QtCore.Qt.AlignTop)
            editor = self.Editor(widget, session, oid,
                                 ui_config.get('editor_type'), ui_config)
            editor.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)
            hl.addWidget(editor, 80, QtCore.Qt.AlignTop)
            hl.addItem(QtWidgets.QSpacerItem(20, 20))
            widget.setMinimumWidth(self.width_step)
            self.form.addWidget(widget)

    def update_actions(self, actions_buttons):
        while self.buttons_layout.count():
            item = self.buttons_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if actions_buttons:
            widget = QtWidgets.QWidget(self)
            vl = FlowLayout()
            widget.setLayout(vl)
            vl.setSpacing(4)
            vl.setContentsMargins(10,10,10,10)

            for button in actions_buttons:
                # button.setFixedWidth(self.width_step/2)
                button.setMinimumSize(QtCore.QSize(40, 40))
                vl.addWidget(button)

            self.buttons_layout.addWidget(widget)

    def refresh(self):
        self.rebuild_form()

    def reset(self):
        self.thumbnail_label.setPixmap(QtGui.QPixmap())

    def resizeEvent(self, event):
        super(FileViewer, self).resizeEvent(event)
        self.update_size()

    def update_size(self):
        self.reformat_path_label()

        width = self.width() - self.thumbnail_label.width()
        leftover = float(width % self.width_step)
        if 0.05 < leftover/float(self.width_step) < 0.95:
            size = (int(width / self.width_step)) * self.width_step
            size = max(self.width_step, size)
            self.form.setMaximumWidth(size * 1.1)

    def reformat_path_label(self):
        self.path_lbl.setMaximumWidth(self.width())
        path = self.file_path.split('/')
        self.path_lbl.setText("<h4 style='font-weight: bold; color: #EE88A0'>%s</h4>" % self.file_path)
        self.path_lbl.setToolTip(self.file_path)
        if len(path) > 4 and self.path_lbl.sizeHint().width() > self.width() * 0.6:
            path = path[:2] + [folder if len(folder) < 8 else '...' for folder in path[2:-2]] + path[-2:]
            squeezed = False
            new_path = []
            for p in path:
                if p == '...':
                    if not squeezed:
                        new_path.append(p)
                    squeezed = True
                else:
                    new_path.append(p)
                    squeezed = False
            self.path_lbl.setText("<h4 style='font-weight: bold; color: #EE88A0'>%s</h4>" % '/'.join(new_path))

    def run_action(self, action_oid):
        k_view = self.view
        session = k_view.session

        if not session.cmds.Flow.action_needs_dialog(action_oid):
            result = session.cmds.Flow.run_action(action_oid, None)
            return

        k_view.show_action_dialog(action_oid)

    def eventFilter(self, source, event):
        if source is self.thumbnail_edit_btn:
            if isinstance(event, QtGui.QMouseEvent):
                if event.type() == QtGui.QMouseEvent.MouseButtonRelease:
                    menu = QtWidgets.QMenu(self.thumbnail_label)
                    menu.addActions(self.actions())
                    menu.exec_(event.globalPos())
                    return False
        return super(FileViewer, self).eventFilter(source, event)
