from __future__ import print_function

import os

from qtpy import QtWidgets, QtCore, QtGui

try:
    from kabaret.app.ui.gui.widgets.widget_view import DockedView
except ImportError:
    raise RuntimeError('Your kabaret version is too old, for the JobView. Please update !')

from kabaret.app import resources
from ..resources import gui  # icon resources
from kabaret.app.ui.gui.widgets.flow.navigator import Navigator
from kabaret.app.ui.gui.widgets.flow.navigation_control import NavigationOIDControls, NavigationHistoryControls
from kabaret.app.ui.gui.widgets.flow.flow_view import FlowDialogView
from kabaret.app.ui.gui.widgets.editors import editor_factory


class SelectionBehavior(object):
    CLEAR = 2
    SELECT = 4
    SELECT_RANGE = 8
    CHANGE_CURRENT = 16


class Signal(object):

    def __init__(self):
        self.connected = set()

    def connect(self, callback):
        self.connected.add(callback)

    def disconnect(self, callback):
        self.connected.remove(callback)

    def emit(self):
        for callback in self.connected:
            callback()


class ScrollArea(QtWidgets.QScrollArea):
    def __init__(self, *args, **kwargs):
        QtWidgets.QScrollArea.__init__(self, *args, **kwargs)
        self.setMouseTracking(True)

        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        self.verticalScrollBar().valueChanged.connect(self.check_scroll_position)

    def check_scroll_position(self):
        slider = self.verticalScrollBar()
        if slider.value() > 0.9 * slider.maximum():
            self.bottom_reached()

    def bottom_reached(self):
        pass


class ItemButton(QtWidgets.QWidget):
    image_missing = None
    scaled_image_missing = None

    def __init__(self, parent, browser, category, file, tags):
        super(ItemButton, self).__init__(parent)

        file_dir, file_name = os.path.split(file)

        self.browser = browser
        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        self.thumb = QtWidgets.QLabel()
        self.thumb.setProperty("thumb", True)
        self.thumb.setAlignment(QtCore.Qt.AlignCenter)

        text = os.path.splitext(file_name)[0]
        if len(text) > 15:
            text = text[:15] + '...'
        self.label = QtWidgets.QLabel(text)
        self.label.setMargin(0)
        self.label.setIndent(2)
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setProperty("thumb", False)

        layout.addWidget(self.thumb)
        layout.addWidget(self.label)

        self.file = file
        self.category = category

        if not self.image_missing:
            image_path = resources.get('icons.gui', 'image_missing')
            self.image_missing = QtGui.QPixmap(image_path).scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding)
            self.scaled_image_missing = self.image_missing.scaled(200, 200, QtCore.Qt.KeepAspectRatioByExpanding)
        self.orgPix = self.image_missing
        self.pixmap = self.scaled_image_missing
        self.thumb.setPixmap(self.pixmap)

        if len(file) > 60:
            file_parts = file.replace('\\', '/').split('/')
            if len(file_parts) > 5:
                file = '/'.join(file_parts[:2] + ['...'] + file_parts[-3:])
        self.setToolTip("<font color='#FED0AF'><h4>Path:</h4></font><p>%s</p>"
                        "<font color='#AEA0FF'><h4>Tags:</h4></font><p><ul>%s</ul></p>" %
                        (file, ' '.join("<li>%s</li>" % tag for tag in tags.split(' '))))

        # Context Menu
        self.menu = QtWidgets.QMenu()

        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context_menu)
        self.setMouseTracking(True)

        self.installEventFilter(self)

        self.thumb.setAutoFillBackground(True)
        self.label.setAutoFillBackground(True)

    def update_thumbnail(self):
        # TODO: ask thumbnail to flow
        file_dir, file_name = os.path.split(self.file)

        image_file = os.path.join(file_dir, '.thumbs', file_name + '.png')
        if not os.path.isfile(image_file):
            image_file = os.path.join(file_dir, file_name + '.png')
            if not os.path.isfile(image_file):
                return
        if image_file is None:
            pixmap = QtGui.QPixmap(self.file)
        else:
            pixmap = QtGui.QPixmap(image_file)
        if pixmap and not pixmap.isNull() and pixmap != self.orgPix:
            self.orgPix = pixmap
            self.pixmap = self.orgPix.scaled(self.width(), self.width(), QtCore.Qt.KeepAspectRatioByExpanding)
            self.thumb.setPixmap(self.pixmap)

    def showEvent(self, event):
        super(ItemButton, self).showEvent(event)
        self.update_thumbnail()

    def enterEvent(self, event):
        self.thumb.setPixmap(self.orgPix)

    def leaveEvent(self, event):
        self.thumb.setPixmap(self.pixmap)

    def context_menu(self):
        self.build_menu()
        self.menu.popup(QtGui.QCursor.pos())
        position = self.menu.pos()
        self.menu.move(position.x() + 1, position.y() + 1)

    def build_menu(self):
        self.menu.clear()
        session = self.browser.view.session
        current_object = self.browser.view.current_object()
        file_object = current_object.get_file(self.category, self.file)
        actions = session.cmds.Flow.get_object_actions(file_object.oid())

        last_group = None

        for index, group, path, data in actions:
            enabled = data.get('ui', {}).get('enabled', True)
            icon_name = data.get('action_icon', 'action')
            if isinstance(icon_name, basestring):
                icon_ref = ('icons.flow', icon_name)
            else:
                icon_ref = icon_name
            label = data.get('ui', {}).get('label')
            if len(path) > 1 or label is None:
                label = ' > '.join(
                    name.strip('_').replace('_', ' ').title()
                    for name in path
                )
            if last_group != group:
                self.menu.addSeparator()
                last_group = group
            self.add_menu_action(label, data, enabled, icon_ref, self.run_action)

    def add_menu_action(self, label, data, enabled, icon_ref, action_callback):
        session = self.browser.view.session

        action_oid = data['oid']
        action = self.menu.addAction(label, lambda oid=action_oid: action_callback(oid))
        if not enabled:
            action.setEnabled(False)
        if icon_ref and icon_ref[1]:
            try:
                icon = resources.get_icon(icon_ref, self)
            except resources.NotFoundError as err:
                session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
            else:
                action.setIcon(icon)
        return action

    def run_action(self, action_oid):
        k_view = self.browser.view
        session = k_view.session

        if not session.cmds.Flow.action_needs_dialog(action_oid):
            result = session.cmds.Flow.run_action(action_oid, None)
            return

        k_view.show_action_dialog(action_oid)

    def mousePressEvent(self, event):
        self.browser.item_pressed(self)
        super(ItemButton, self).mousePressEvent(event)

    def eventFilter(self, target, event):
        handled = False
        if event.type() == QtCore.QEvent.MouseButtonRelease:
            if target is self:
                behavior = SelectionBehavior.CLEAR

                if event.modifiers() == QtCore.Qt.CTRL:
                    behavior = 0
                elif event.button() == QtCore.Qt.RightButton:
                    if self.browser.isSelected(self):
                        behavior = 0

                if event.button() == QtCore.Qt.LeftButton:
                    behavior = behavior | SelectionBehavior.CHANGE_CURRENT

                if event.modifiers() == QtCore.Qt.SHIFT:
                    behavior = SelectionBehavior.SELECT_RANGE
                else:
                    behavior = behavior | SelectionBehavior.SELECT
                self.browser.select(self, behavior)
                handled = True
        super(ItemButton, self).eventFilter(target, event)
        return handled

    def set_thumb_size(self, size):
        self.thumb.setFixedSize(size, size)
        self.label.setFixedSize(size, 25)
        self.pixmap = self.orgPix.scaled(size, size, QtCore.Qt.KeepAspectRatioByExpanding)
        self.thumb.setPixmap(self.pixmap)


class FileBrowser(ScrollArea):

    def __init__(self, parent, session, view):
        super(FileBrowser, self).__init__(parent)
        self.session = session
        self.view = view

        self.cbxList = []
        self.flowLayout = FlowLayout()
        self.flowLayout.setContentsMargins(5, 5, 5, 5)
        self.flowLayout.setContentsMargins(5, 5, 5, 5)
        self.setContentsMargins(6, 6, 6, 6)

        self.filter = ''

        self.category = 'M'

        self.files = []
        self._current_item = None
        self.pressed_item = None
        self._selected = set()

        self.loading_index = 0
        self.page_count = 20

        self.thumb_size = 150

        self.context_menu = QtWidgets.QMenu(self)
        self.context_menu.addAction('Refresh', self.refresh)

        mainWidget = QtWidgets.QWidget()
        mainWidget.setLayout(self.flowLayout)

        self.setWidgetResizable(True)
        self.setWidget(mainWidget)

        self.status_label = QtWidgets.QLabel("No result found")
        self.status_label.setAlignment(QtCore.Qt.AlignCenter)
        self.status_label.setStyleSheet("QLabel{background:none;border:none; color:white;font-size:14pt}")
        self.status_label.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)
        self.flowLayout.addWidget(self.status_label)
        self.status_label.hide()

        self.setAcceptDrops(True)
        self.setStyleSheet(
            "QToolTip { "
            " color: #DDDDDD; background-color: #1a1c1a;"
            " border: 1px solid #DDDDDD; margin: 2px;"
            " padding: 5px;"
            "}"
            "QLabel {"
            " background-color: rgb(230,220,220); color: #483335;"
            " border: 1px solid rgb(220,220,220);"
            " font: bold large 'New Century Schoolbook';"
            "}"
            "QLabel[thumb=\"true\"] {"
            " background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0.5, "
            " stop: 0 rgb(60,85,90), stop: 1.0 rgb(90,100,120));"
            "}"
            "QScrollArea {"
            "background-color: rgb(40, 45, 44);"
            "border: 1px solid white;"
            "margin: 2px"
            "}"
        )
        self.current_changed = Signal()

        self.drag_position = None
        self.drag_action = None

        self.installEventFilter(self)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.popup_context_menu)

    def set_filter(self, filter):
        if filter != self.filter:
            self.filter = filter
            self.refresh()

    def set_category(self, category):
        if category != self.category:
            self.category = category
            self.refresh()

    def refresh(self):
        self.clear()
        if not self.filter:
            return

        item = self.view.current_object()
        self.update_size(self.size())
        if not hasattr(item, 'path') or not hasattr(item, 'files'):
            return
        self.status_label.setText("Loading ...")
        self.status_label.show()

        self.files = item.find_files(self.category, self.filter)

        if self.files:
            self.status_label.hide()
            self.setCursor(QtCore.Qt.WaitCursor)
            QtCore.QTimer.singleShot(30, self.load_file_items)
        else:
            self.status_label.setText("No result found :(")
            self.status_label.show()

    def clear(self):
        if self.files:
            while self.flowLayout.count() > 1:
                w = self.flowLayout.takeAt(1)
                w.widget().deleteLater()
        self.files = []
        self._current_item = None
        self._selected = set()
        self.loading_index = 0

    def clear_and_refresh_buttons(self):
        self.clear()
        self.load_file_items()
        self.update_size(self.size())

    def load_file_items(self):
        files = self.files[self.loading_index:self.loading_index + self.page_count]
        for file in files:
            path = file[0]
            file = file[1]
            filePath = path

            # File Thumbnail
            imageBtn = ItemButton(self.widget(), self, self.category, filePath, file['tags'])
            imageBtn.set_thumb_size(self.thumb_size)

            self.flowLayout.addWidget(imageBtn)
            self.loading_index = self.loading_index + 1

        self.setCursor(QtCore.Qt.ArrowCursor)
        if self.loading_index < len(self.files):
            self.setCursor(QtCore.Qt.WaitCursor)
            QtCore.QTimer.singleShot(60, self.ensure_page_filled)

    def select(self, item, behavior=SelectionBehavior.CLEAR | SelectionBehavior.SELECT |
                                    SelectionBehavior.CHANGE_CURRENT):
        if behavior & SelectionBehavior.CLEAR:
            self.deselect()
        if behavior & SelectionBehavior.SELECT_RANGE and self._current_item:
            start = self.flowLayout.indexOf(self._current_item)
            end = self.flowLayout.indexOf(item)
            if start > end:
                tmp = end
                end = start
                start = tmp
            for i in range(start+1, end):
                self.select_item(self.flowLayout.itemAt(i).widget())

        self.select_item(item)

        if behavior & SelectionBehavior.CHANGE_CURRENT:
            self._current_item = item
            self.current_changed.emit()

    def select_item(self, item):
        self._selected.add(item)

        item.setStyleSheet(
            "QLabel[thumb=\"false\"] {"
            " background-color: palette(highlight);"
            "}"
            "QLabel{"
            " border: 1px solid palette(highlight);"
            " color: palette(highlighted-text);"
            "}"
        )

    def deselect(self):
        if self._selected:
            for item in self._selected:
                item.setStyleSheet("")
            self._selected = set()
            self._current_item = None
            self.current_changed.emit()

    def isSelected(self, item):
        return item in self._selected

    def selected_items(self):
        return self._selected

    def current_item(self):
        return self._current_item

    def popup_context_menu(self, pos):
        if not self._current_item:
            m = self.context_menu
            m.exec_(self.viewport().mapToGlobal(pos))
        else:
            self._current_item.context_menu()

    def ensure_page_filled(self):
        last_widget = self.flowLayout.itemAt(self.flowLayout.count() - 1).widget()
        if not last_widget.visibleRegion().isEmpty():
            self.load_file_items()
        else:
            self.setCursor(QtCore.Qt.ArrowCursor)

    def _unpause(self, item):
        self.session.cmds.Jobs.set_job_paused(item.jid(), False)

    def _delete(self, item):
        self.session.cmds.Jobs.delete_job(item.jid())

    def dragEnterEvent(self, event):
        md = {}
        mime_data = event.mimeData()
        for format in mime_data.formats():
            md[format] = mime_data.data(format).data()
        oids, urls = self.session.cmds.Flow.from_mime_data(md)

        if oids:
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.drag_action:
            self.drag_position = None
            self.drag_action = None
        md = {}
        mime_data = event.mimeData()
        for format in mime_data.formats():
            md[format] = mime_data.data(format).data()
        oids, urls = self.session.cmds.Flow.from_mime_data(md)

        if not oids:
            return super(FileBrowser, self).dropEvent(event)
        connection_targets = self.session.cmds.Flow.get_connection_targets(
            self.view.current_oid(), oids, urls
        )

        if not connection_targets:
            if self.view.current_oid() and self.view.current_oid() != '/Home':
                m = QtWidgets.QMenu(self)
                a = m.addAction('Show %r' % oids[0])
                a.triggered.connect(
                    lambda toggled=None: self.view.goto(oids[0])
                )
                m.exec_(QtGui.QCursor.pos())
            else:
                self.view.goto(oids[0])
            return

        m = QtWidgets.QMenu(self)
        for target_oid, label, icon_name in connection_targets:
            a = m.addAction(label)
            a.triggered.connect(
                lambda toggled=None, _target_oid=target_oid, _oids=oids, _urls=urls:
                    self.run_drop_action(_target_oid, _oids, _urls)
            )
            icon = self._get_icon(icon_name)
            if icon is not None:
                a.setIcon(icon)
        m.exec_(QtGui.QCursor.pos())

    def _get_icon(self, icon_name, resource_folder='icons.flow'):
        if isinstance(icon_name, basestring):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get_icon(icon_ref, self)
        except resources.NotFoundError:
            return None
        return icon

    def run_drop_action(self, action_oid, oids, urls):
        k_view = self.view
        session = k_view.session

        session.cmds.Flow.connect(action_oid, oids, urls)

    def bottom_reached(self):
        QtCore.QTimer.singleShot(30, self.load_file_items)

    def resizeEvent(self, event):
        self.update_size(event.size())
        super(FileBrowser, self).resizeEvent(event)

    def update_size(self, size):
        self.thumb_size = max(100, min(200, (size.width() - 50) / 5))
        if self.files:
            for i in range(1, self.flowLayout.count()):
                self.flowLayout.itemAt(i).widget().set_thumb_size(self.thumb_size)
        else:
            self.status_label.setMinimumSize(size)

    def item_pressed(self, item):
        self.pressed_item = item

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.drag_position = event.pos()
            self.drag_action = None
        super(FileBrowser, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and self.drag_action is None and self.pressed_item:
            if (event.pos() - self.drag_position).manhattanLength() > QtWidgets.QApplication.startDragDistance():
                self.start_drag()
        super(FileBrowser, self).mouseMoveEvent(event)

    def start_drag(self):
        if self.view.allow_drag:
            drag = QtGui.QDrag(self)
            data = QtCore.QMimeData()
            data.setText(self.pressed_item.file.replace('\\', '/'))
            selected = {self.pressed_item}
            selected.update(self._selected)
            data.setUrls([QtCore.QUrl.fromLocalFile(item.file) for item in selected])
            drag.setMimeData(data)
            if len(selected) > 5:
                _selected = []
                for i, item in enumerate(selected):
                    if i > 4:
                        break
                    _selected.append(item)
                selected = _selected
            drag.setPixmap(self.build_pixmap(selected))
            self.drag_action = drag.exec_(QtCore.Qt.CopyAction)

    def eventFilter(self, target, event):
        if event.type() == QtCore.QEvent.MouseButtonRelease:
            self.pressed_item = None
            if target is self:
                if event.button() == QtCore.Qt.LeftButton:
                    event.accept()
                    if self.drag_action is None:
                        self.deselect()
                    else:
                        self.drag_position = None
                        self.drag_action = None
                    return True
            else:
                return False
        return super(FileBrowser, self).eventFilter(target, event)

    @classmethod
    def build_pixmap(cls, files):
        surplus = 10 * len(files)-1
        pixmap_size = 0
        for item in files:
            pixmap_size = max(pixmap_size, item.pixmap.size().width())
        size = (pixmap_size+surplus) * 0.5
        pixmap = QtGui.QPixmap(QtCore.QSize(size, pixmap_size))
        pixmap.fill(QtGui.QColor(0, 0, 0, 0))
        painter = QtGui.QPainter()
        painter.begin(pixmap)
        x, y = 0, 0
        for item in files:
            pix = item.pixmap.scaled(item.pixmap.size() * 0.5)
            target_rect = pix.rect()
            painter.drawPixmap(QtCore.QRect(x, y, target_rect.width(), target_rect.height()), pix, target_rect)
            x += 10
            y += 10
        painter.end()
        return pixmap


class Form(QtWidgets.QFrame):

    def __init__(self, parent):
        super(Form, self).__init__(parent)

        self.form_layout = FlowLayout(self)
        # self.form_layout.setVerticalSpacing(10)
        # self.form_layout.setHorizontalSpacing(20)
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

        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self.main_layout)

        self.hide_button = QtWidgets.QPushButton("hide")
        self.hide_button.clicked.connect(self.hide)
        self.main_layout.addWidget(self.hide_button)

        layout = QtWidgets.QHBoxLayout(self)
        self.layout().addLayout(layout)

        self.image_lbl = QtWidgets.QLabel(self)
        self.image_lbl.setMinimumSize(256, 256)
        self.image_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self.image_lbl.setStyleSheet("QLabel {"
                                     " background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0.5, "
                                     " stop: 0 rgb(60,85,90), stop: 1.0 rgb(90,100,120));"
                                     " color: #080305;"
                                     " border: 2px solid rgb(200, 180, 170); margin: 0; "
                                     " padding: 2px;"
                                     " border-radius: 0;"
                                     "}")

        self.path_lbl = QtWidgets.QLabel(self)
        self.path_lbl.setMargin(8)

        self.form = Form(self)
        self.width_step = 350
        self.form.setMinimumWidth(self.width_step)
        self.form.setMaximumWidth(self.width_step*1.1)

        self.buttons_layout = QtWidgets.QHBoxLayout()

        v_layout = QtWidgets.QVBoxLayout(self)
        v_layout.addWidget(self.path_lbl, 10)
        v_layout.addWidget(self.form, 80)
        v_layout.addLayout(self.buttons_layout, 10)
        v_layout.addStretch()

        layout.addWidget(self.image_lbl, 30)
        layout.addLayout(v_layout, 60)
        layout.addStretch(10)

        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)

    def set_item(self, category, path):
        session = self.view.session
        current_object = self.view.current_object()

        self.file = current_object.get_file(category, path)
        self.file_path = self.file.path.get()
        oid = self.file.oid()
        self.image_lbl.setPixmap(QtGui.QPixmap(self.file.get_thumbnail_path()))

        self.form.clear()

        relations, mapped_names = session.cmds.Flow.ls(oid, context='Flow.details', show_hidden=False)

        action_btns = []

        self.reformat_path_label()

        for (relation_name, relation_type, is_action, is_map, ui_config) in relations:
            child_oid = oid + '/' + relation_name
            text = ui_config.get('label')
            if text is None:
                text = relation_name
            if is_action:
                editor = QtWidgets.QPushButton(text)
                editor.clicked.connect(lambda _oid=child_oid: self.run_action(_oid))
                action_btns.append(editor)
                continue
            if relation_type in ('Param', 'Computed'):
                widget = QtWidgets.QWidget(self)
                hl = QtWidgets.QHBoxLayout(widget)
                hl.setContentsMargins(0, 0, 0, 0)
                widget.setLayout(hl)
                if text:
                    label = QtWidgets.QLabel(widget)
                    label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                    label.setFixedHeight(30)
                    label.setMargin(5)
                    label.setText(text)

                    hl.addWidget(label, 20, QtCore.Qt.AlignTop)
                editor = self.Editor(widget, session, child_oid,
                                     ui_config.get('editor_type'), ui_config)
                hl.addWidget(editor, 80, QtCore.Qt.AlignTop)
                hl.addItem(QtWidgets.QSpacerItem(10, 10))
                widget.setMaximumWidth(self.width_step)
                widget.setMinimumWidth(self.width_step*0.95)

                self.form.addWidget(widget)

        while self.buttons_layout.count():
            item = self.buttons_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if action_btns:
            widget = QtWidgets.QWidget(self)
            vl = FlowLayout(widget)
            widget.setLayout(vl)
            vl.setSpacing(1)
            vl.setContentsMargins(10,10,10,10)

            for editor in action_btns:
                editor.setFixedWidth(150)
                vl.addWidget(editor)

            self.buttons_layout.addWidget(widget)
        self.update_size()

    def reset(self):
        self.image_lbl.setPixmap(QtGui.QPixmap())

    def resizeEvent(self, event):
        self.form.setMaximumWidth(self.width())
        super(FileViewer, self).resizeEvent(event)
        self.update_size()

    def update_size(self):
        if self.image_lbl.width() > self.image_lbl.height():
            width = min(350, self.image_lbl.width())
            self.image_lbl.setMaximumSize(width, width)

        self.reformat_path_label()

        width = self.form.width()
        leftover = float(width % self.width_step)
        if 0.1 < leftover/float(self.width_step) < 0.9:
            size = (int(width / self.width_step)) * self.width_step
            size = max(self.width_step, size)
            self.form.setMaximumWidth(size * 1.1)

    def reformat_path_label(self):
        path = self.file_path.split('/')
        self.path_lbl.setText("<h4 style='font-weight: bold; color: #EE88A0'>%s</h4>" % self.file_path)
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
            result = result or {}
            return

        k_view.show_action_dialog(action_oid)


class FlowLayout(QtWidgets.QLayout):

    def __init__(self, parent=None):
        super(FlowLayout, self).__init__(parent)
        self.itemList = []

    def __del__(self):
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

    def addItem(self, item):
        self.itemList.append(item)

    def count(self):
        return len(self.itemList)

    def itemAt(self, index):
        if index >= 0 and index < len(self.itemList):
            return self.itemList[index]
        return None

    def takeAt(self, index):
        if index >= 0 and index < len(self.itemList):
            return self.itemList.pop(index)
        return None

    def expandingDirections(self):
        return QtCore.Qt.Orientations(QtCore.Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        height = self.doLayout(QtCore.QRect(0, 0, width, 0), True)
        return height

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self.doLayout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())
        size += QtCore.QSize(2 * self.contentsMargins().top(), 2 * self.contentsMargins().top())
        return size

    def doLayout(self, rect, testOnly):
        x = rect.x() + self.contentsMargins().left()
        y = rect.y() + self.contentsMargins().top()
        lineHeight = 0

        for item in self.itemList:
            widget = item.widget()
            if widget:
                if widget.isHidden():
                    continue
                spaceX = self.spacing() + widget.style().layoutSpacing(QtWidgets.QSizePolicy.PushButton,
                                                                       QtWidgets.QSizePolicy.PushButton,
                                                                       QtCore.Qt.Horizontal)
                spaceY = self.spacing() + widget.style().layoutSpacing(QtWidgets.QSizePolicy.PushButton,
                                                                       QtWidgets.QSizePolicy.PushButton,
                                                                       QtCore.Qt.Vertical)
            else:
                spaceX = spaceY = 0
            nextX = x + item.sizeHint().width() + spaceX
            if nextX - spaceX > rect.right() and lineHeight > 0:
                x = rect.x() + self.contentsMargins().left()
                y = y + lineHeight + spaceY
                nextX = x + item.sizeHint().width() + spaceX
                lineHeight = 0

            if not testOnly:
                item.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), item.sizeHint()))

            x = nextX
            lineHeight = max(lineHeight, item.sizeHint().height())

        return y + lineHeight - rect.y()


class FilesView(DockedView):

    @classmethod
    def view_type_name(cls):
        return 'Files'

    def __init__(self, *args, **kwargs):
        self._filter_edit = None
        self._file_list = None
        self._viewer = None
        self.categories_buttons = None
        self._start_oid = ''
        self.categories = {}

        super(FilesView, self).__init__(*args, **kwargs)

    def _build(self, top_parent, top_layout, main_parent, header_parent, header_layout):
        self.categories_buttons = QtWidgets.QButtonGroup(self)
        buttons_box = QtWidgets.QWidget(main_parent)
        self.buttons_layout = QtWidgets.QHBoxLayout()
        buttons_box.setLayout(self.buttons_layout)

        self.categories_buttons.buttonClicked.connect(self.category_changed)

        self._filter_edit = QtWidgets.QLineEdit(main_parent)
        self._filter_edit.setMaximumWidth(500)
        self._filter_edit.setPlaceholderText('Filter assets...')
        self._filter_edit.editingFinished.connect(self._on_filter_change)

        self._file_list = FileBrowser(main_parent, self.session, self)
        self._viewer = FileViewer(main_parent, self.session, self)

        self._file_list.current_changed.connect(self.on_current_change)

        self._navigator = Navigator(
            self.session, None,
        )
        self._navigator.add_on_current_changed(self._on_nav_changed)

        self.nav_ctrl = NavigationHistoryControls(top_parent, self._navigator)
        self.nav_oid = NavigationOIDControls(top_parent, self._navigator)

        top_layout.addWidget(self.nav_ctrl)
        top_layout.addWidget(self.nav_oid, 100)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(15, 10, 15, 10)
        lo.setSpacing(5)
        ho = QtWidgets.QHBoxLayout()
        ho.setSpacing(3)
        ho.addStretch(10)
        ho.addWidget(self._filter_edit, 40)
        ho.addStretch(10)
        lo.addWidget(buttons_box, 10)
        lo.addLayout(ho, 10)
        lo.addWidget(self._file_list, 60)
        lo.addWidget(self._viewer, 20)
        self._viewer.hide()

        main_parent.setLayout(lo)

        self.view_menu.setTitle('Files')
        a = self.view_menu.addAction('Refresh', self.refresh)
        a.setShortcut(
            QtGui.QKeySequence(
                QtCore.Qt.Key_F5
            )
        )

        self.allow_drag = False

    def _on_filter_change(self):
        self._file_list.set_filter(self._filter_edit.text().lower())

    def refresh(self):
        self.update_categories()
        if self._file_list:
            self._file_list.refresh()

    def update_categories(self):
        flow_obj = self.current_object()
        try:
            self.categories = flow_obj.get_categories()
        except AttributeError:
            print("%r does not support this view" % flow_obj.__class__)
            self.categories = [
                {
                    'id': 'M',
                    'style': {'icon': resources.get('icons.gui', "model")},
                    'name': "Models"
                }
            ]

        while self.buttons_layout.count():
            item = self.buttons_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for button in self.categories_buttons.buttons():
            self.categories_buttons.removeButton(button)

        for i, category in enumerate(self.categories):
            icon = category.get('style', dict()).get('icon')
            if icon:
                btn = QtWidgets.QPushButton(QtGui.QIcon(icon), "")
            else:
                btn = QtWidgets.QPushButton()
                btn.setText(category['name'])
            btn.setToolTip(category['name'])
            self.categories_buttons.addButton(btn, i)

        self.buttons_layout.addStretch(10)
        for btn in self.categories_buttons.buttons():
            btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            btn.setMaximumSize(100, 100)
            if not btn.text():
                btn.setIconSize(btn.maximumSize() * 0.8)
            self.buttons_layout.addWidget(btn, 30)
            btn.setCheckable(True)
        self.buttons_layout.addStretch(10)
        self.categories_buttons.button(0).setChecked(True)

    def category_changed(self):
        self._file_list.set_category(self.categories[self.categories_buttons.checkedId()]['id'])

    def on_current_change(self):
        if self._file_list.current_item():
            self._viewer.set_item(self._file_list.current_item().category, self._file_list.current_item().file)
            self._viewer.show()
        else:
            self._viewer.reset()
            self._viewer.hide()

    def goto(self, oid):
        self._navigator.goto(oid, new_view=False)

    def _on_nav_changed(self):
        view_title = self._navigator.current_oid()
        self.set_view_title('Files @ %s' % (view_title,))
        self.nav_oid.update()
        self.refresh()

    def current_oid(self):
        return self._navigator.current_oid()

    def current_object(self):
        oid = self.current_oid()
        item = self.session.get_actor('Flow').get_object(oid)
        return item

    def on_show(self):
        self.refresh()

    def receive_event(self, event, data):
        if not self.isVisible():
            return

        if event == 'joblist_touched':
            self.refresh()

        elif event == 'job_touched':
            jid = data['jid']
            self.refresh_job(jid)

    # This func name is needed by actions created by self._mapped_action_manager
    def show_action_dialog(self, action_oid):
        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self.run_action(action_oid, None)
            return

        dialog = FlowDialogView(
            self.session,
            view_id=None,
            source_view_id=self.view_id(),
            parent_widget=self,
            start_oid=action_oid,
            root_oid=action_oid,
            form_config={},
        )

        dialog.show()
