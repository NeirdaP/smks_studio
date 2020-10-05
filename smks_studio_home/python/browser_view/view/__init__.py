from __future__ import print_function

import os

from six import string_types as basestring
from qtpy import QtWidgets, QtCore, QtGui

try:
    from kabaret.app.ui.gui.widgets.widget_view import DockedView
except ImportError:
    raise RuntimeError('Your kabaret version is too old, for the JobView. Please update !')

from kabaret.app import resources
from ..resources import gui  # icon resources
from kabaret.app.ui.gui.widgets.flow.navigator import Navigator
from kabaret.app.ui.gui.widgets.flow.navigation_control import NavigationOIDControls
from kabaret.app.ui.gui.widgets.flow.flow_view import FlowDialogView

from .layout import FlowLayout
from .file_viewer import FileViewer


def _add_menu_action(menu, session, label, data, enabled, icon_ref, action_callback):
    action_oid = data['oid']
    action = menu.addAction(label, lambda oid=action_oid: action_callback(oid))
    if not enabled:
        action.setEnabled(False)
    if icon_ref and icon_ref[1]:
        try:
            icon = resources.get_icon(icon_ref)
        except resources.NotFoundError as err:
            session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
        else:
            action.setIcon(icon)
    return action


def _build_menu_from_flow_object(menu, session, flow_object, run_action):
        actions = session.cmds.Flow.get_object_actions(flow_object.oid())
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
                menu.addSeparator()
                last_group = group
            _add_menu_action(menu, session, label, data, enabled, icon_ref, run_action)


def _get_icon(icon_name, resource_folder, for_widget=None):
    if isinstance(icon_name, basestring):
        icon_ref = (resource_folder, icon_name)
    else:
        icon_ref = icon_name
    try:
        icon = resources.get_icon(icon_ref, for_widget)
    except resources.NotFoundError:
        return None
    return icon


def get_html_from_value(value):
    if not value:
        return ''
    if isinstance(value, list):
        html = ['<ul>']
        for item in value:
            html.append('<li>%s</li>' % get_html_from_value(item))
        html.append('</ul>')
        return ' '.join(html)
    return str(value)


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


class FileItem(QtWidgets.QWidget):
    image_missing = None
    scaled_image_missing = None

    COLORS = {
        'tags': '#A8B2C8',
    }

    def __init__(self, parent, browser, category, file_path, data):
        super(FileItem, self).__init__(parent)

        self.file = file_path
        self.category = category
        file_dir, file_name = os.path.split(file_path)

        self.browser = browser

        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)

        self.thumb = QtWidgets.QLabel()
        self.thumb.setProperty("thumb", True)
        self.thumb.setAlignment(QtCore.Qt.AlignCenter)

        text = data.get('name') or data.get('filename') or file_name
        text = os.path.splitext(text)[0]
        if len(text) > 15:
            text = text[:15] + '...'
        self.label = QtWidgets.QLabel(text)
        self.label.setMargin(0)
        self.label.setIndent(2)
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setProperty("thumb", False)

        layout.addWidget(self.thumb)
        layout.addWidget(self.label)

        self.orgPix = self.get_missing_pixmap()
        self.pixmap = self.scaled_image_missing
        self.thumb.setPixmap(self.pixmap)

        tooltip_file_path = file_path
        if len(file_path) > 60:
            file_parts = file_path.replace('\\', '/').split('/')
            if len(file_parts) > 5:
                tooltip_file_path = '/'.join(file_parts[:2] + ['...'] + file_parts[-3:])
        tooltip = ["<p><font color='#FED0AF' style='font-weight:bold;'>%s</font></p>" % tooltip_file_path]
        for key, value in data.items():
            if key[0].isalpha():
                value_text = get_html_from_value(value)
                if value_text:
                    tooltip.append("<font color='%s' style='font-weight:bold;'>%s:</font>"
                                   % (self.COLORS.get(key, '#A89685'), key.title()))
                    tooltip.append(value_text+"\n<br/>")

        self.setToolTip('\n'.join(tooltip))

        # Context Menu
        self.menu = QtWidgets.QMenu()

        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context_menu)
        self.setMouseTracking(True)

        self.installEventFilter(self)

        self.thumb.setAutoFillBackground(True)
        self.label.setAutoFillBackground(True)

    @classmethod
    def get_missing_pixmap(cls):
        if not cls.image_missing:
            image_path = resources.get('icons.gui', 'image_missing')
            cls.image_missing = QtGui.QPixmap(image_path).scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding)
            cls.scaled_image_missing = cls.image_missing.scaled(200, 200, QtCore.Qt.KeepAspectRatioByExpanding)
        return cls.image_missing

    def update_thumbnail(self):
        current_object = self.browser.view.current_context()
        thumbnail_path = current_object.get_file_thumbnail(self.category, self.file)

        pixmap = QtGui.QPixmap(thumbnail_path)
        if pixmap and not pixmap.isNull() and pixmap != self.orgPix:
            self.orgPix = pixmap
            self.pixmap = self.orgPix.scaled(self.width(), self.width(), QtCore.Qt.KeepAspectRatioByExpanding)
            self.thumb.setPixmap(self.pixmap)

    def showEvent(self, event):
        super(FileItem, self).showEvent(event)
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
        current_object = self.browser.view.current_context()
        file_object = current_object.get_file(self.category, self.file)
        _build_menu_from_flow_object(self.menu, session, file_object, self.run_action)

    def run_action(self, action_oid):
        k_view = self.browser.view
        session = k_view.session

        if not session.cmds.Flow.action_needs_dialog(action_oid):
            session.cmds.Flow.run_action(action_oid, None)
            return

        k_view.show_action_dialog(action_oid)

    def mousePressEvent(self, event):
        self.browser.item_pressed(self)
        super(FileItem, self).mousePressEvent(event)

    def eventFilter(self, target, event):
        handled = False
        if event.type() == QtCore.QEvent.MouseButtonRelease:
            if target is self:
                behavior = SelectionBehavior.CLEAR

                if event.modifiers() == QtCore.Qt.CTRL:
                    behavior = 0
                elif event.button() == QtCore.Qt.RightButton:
                    if self.browser.is_selected(self):
                        behavior = 0

                if event.button() == QtCore.Qt.LeftButton:
                    behavior = behavior | SelectionBehavior.CHANGE_CURRENT

                if event.modifiers() == QtCore.Qt.SHIFT:
                    behavior = SelectionBehavior.SELECT_RANGE
                else:
                    behavior = behavior | SelectionBehavior.SELECT
                self.browser.select(self, behavior)
                handled = True
        super(FileItem, self).eventFilter(target, event)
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
        self.flowLayout.setSpacing(5)

        self.filter = ''
        self.category = 'M'

        self._current_lib = None
        self.files = []
        self._current_item = None
        self._pressed_item = None
        self._selected = set()

        self._loading_index = 0
        self.page_count = 20

        screen_geometry = self.parent().geometry()
        self.thumb_size = screen_geometry.height() * 0.2

        self.context_menu = QtWidgets.QMenu(self)
        self.context_menu.addAction('Refresh', self.refresh)

        main_widget = QtWidgets.QWidget()
        main_widget.setObjectName("browser")
        main_widget.setLayout(self.flowLayout)

        self.setWidgetResizable(True)
        self.setWidget(main_widget)

        self.status_label = QtWidgets.QLabel("No result found")
        self.status_label.setAlignment(QtCore.Qt.AlignCenter)
        self.status_label.setStyleSheet("QLabel{background:none;border:none;font-size:14pt}")
        self.flowLayout.addWidget(self.status_label)
        self.status_label.hide()

        self.setAcceptDrops(True)

        self.setStyleSheet(
            "QFrame {"
            " background-color: rgb(40, 45, 44);"
            " border: 1px solid white;"
            "}"
            "QWidget#browser {"
            " background-color: rgb(40, 45, 44);"
            " margin: 2px;"
            "}"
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
            " stop: 0 rgb(60,65,70), stop: 1.0 rgb(90,95,110));"
            " border: none;"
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

        current_lib = self.view.current_context()
        if current_lib != self._current_lib:
            self._current_lib = current_lib
        if not hasattr(current_lib, 'find_files'):
            return
        self.status_label.setText("Loading ...")
        self.status_label.show()

        self.files = current_lib.find_files(self.category, self.filter)
        if self.files:
            self.status_label.hide()
            self.setCursor(QtCore.Qt.WaitCursor)
            QtCore.QTimer.singleShot(30, self.load_file_items)
        else:
            self.status_label.setText("No result found :(")
            self.status_label.show()
        self.update_size(self.size())
        self.update()

    def set_status(self, message):
        if message:
            self.status_label.setText(message)
            self.status_label.show()
        else:
            self.status_label.hide()

    def clear(self):
        if self.files:
            while self.flowLayout.count() > 1:
                w = self.flowLayout.takeAt(1)
                w.widget().deleteLater()
        self.files = []
        self._current_item = None
        self._selected = set()
        self._loading_index = 0

    def clear_and_refresh_buttons(self):
        self.clear()
        self.load_file_items()
        self.update_size(self.size())

    def load_file_items(self):
        files = self.files[self._loading_index:self._loading_index + self.page_count]
        for score, path, data in files:
            # File Thumbnail
            imageBtn = FileItem(self.widget(), self, self.category, path, data)
            imageBtn.set_thumb_size(self.thumb_size)

            self.flowLayout.addWidget(imageBtn)
            self.flowLayout.update()

        self.setCursor(QtCore.Qt.ArrowCursor)
        self._loading_index = self._loading_index + self.page_count
        if self._loading_index < len(self.files):
            self.setCursor(QtCore.Qt.WaitCursor)
            QtCore.QTimer.singleShot(60, self.ensure_page_filled)
        self.update_size(self.size())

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

    def is_selected(self, item):
        return item in self._selected

    def selected_items(self):
        return self._selected

    def current_item(self):
        return self._current_item

    def rebuild_menu(self):
        self.context_menu.clear()
        self.context_menu.addAction('Refresh', self.refresh)
        self.context_menu.addMenu(self.view.object_menu)

    def popup_context_menu(self, pos):
        self.rebuild_menu()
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

    def dragEnterEvent(self, event):
        md = {}
        mime_data = event.mimeData()
        for format in mime_data.formats():
            md[format] = mime_data.data(format).data()
        oids, urls = self.session.cmds.Flow.from_mime_data(md)

        if oids or urls:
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

        if not oids and not urls:
            return super(FileBrowser, self).dropEvent(event)
        connection_targets = self.session.cmds.Flow.get_connection_targets(
            self.view.current_context().oid(), oids, urls
        )

        if not connection_targets and oids:
            if self.view.can_goto(oids[0]):
                if self.view.current_context().oid() and self.view.current_context().oid() != '/Home':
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
            icon = _get_icon(icon_name ,'icons.flow', self)
            if icon is not None:
                a.setIcon(icon)
        m.exec_(QtGui.QCursor.pos())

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
        self.thumb_size = max(75, min(200, size.height()*0.2))
        if self.files:
            for i in range(1, self.flowLayout.count()):
                self.flowLayout.itemAt(i).widget().set_thumb_size(self.thumb_size)
        else:
            self.status_label.setMinimumSize(size)

    def item_pressed(self, item):
        self._pressed_item = item

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.drag_position = event.pos()
            self.drag_action = None
        super(FileBrowser, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and self.drag_action is None and self._pressed_item:
            if (event.pos() - self.drag_position).manhattanLength() > QtWidgets.QApplication.startDragDistance():
                self.start_drag()
        super(FileBrowser, self).mouseMoveEvent(event)

    def start_drag(self):
        if self.view.allow_drag:
            drag = QtGui.QDrag(self)
            data = QtCore.QMimeData()
            data.setText(self._pressed_item.file.replace('\\', '/'))
            selected = {self._pressed_item}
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
            self._pressed_item = None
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


class FilterLineEdit(QtWidgets.QLineEdit):

    def __init__(self, parent=None, icon_ref=None):
        super(FilterLineEdit, self).__init__(parent)
        self._filter_button = None
        if icon_ref:
            self._layout = QtWidgets.QHBoxLayout(self)
            self._filter_button = QtWidgets.QToolButton(self)
            self._filter_button.setStyleSheet('border: 0px; padding: 0px;')
            self._filter_button.setCursor(QtCore.Qt.ArrowCursor)
            self._filter_button.setIcon(QtGui.QIcon(resources.get_pixmap(*icon_ref)))
            self._layout.addStretch()
            self._layout.addWidget(self._filter_button)
        self.show()

    def resizeEvent(self, event):
        super(FilterLineEdit, self).resizeEvent(event)
        self.update_button_size()

    def showEvent(self, event):
        super(FilterLineEdit, self).showEvent(event)
        self.update_button_size()

    def update_button_size(self):
        if self._filter_button:
            frameWidth = self.style().pixelMetric(QtWidgets.QStyle.PM_DefaultFrameWidth)
            self._filter_button.resize(self.height()*0.9, self.height()*0.9)
            self._filter_button.setIconSize(QtCore.QSize(self.height()*0.7, self.height()*0.7))
            buttonSize = self._filter_button.size()
            self._filter_button.move(self.width() - frameWidth * 2 - buttonSize.width(),
                                     (self.height() - self._filter_button.height()) / 2)


class BrowserView(DockedView):

    @classmethod
    def view_type_name(cls):
        return 'LibraryBrowserView'

    @classmethod
    def get_context_oid(cls):
        return os.environ.get('KABARET_CONTEXT_OID')

    def __init__(self, session, view_id=None, hidden=False, area=None, oid=None):
        self._filter_edit = None
        self._file_list = None
        self._viewer = None
        self.categories_buttons = None
        self._start_oid = oid
        self.categories = {}
        self._oid_navigation_enabled = False
        self._block_refresh = False

        super(BrowserView, self).__init__(session, view_id, hidden, area)

    def _build(self, top_parent, top_layout, main_parent, header_parent, header_layout):
        screen_geometry = top_parent.geometry()

        self.categories_buttons = QtWidgets.QButtonGroup(self)
        buttons_box = QtWidgets.QWidget(main_parent)
        self.buttons_layout = QtWidgets.QHBoxLayout()
        self.buttons_layout.setContentsMargins(0,0,0,0)
        buttons_box.setLayout(self.buttons_layout)

        self.categories_buttons.buttonClicked.connect(self.category_changed)

        self.object_menu = QtWidgets.QMenu(title="*", parent=self.menubar)
        self.menubar.addMenu(self.object_menu)
        self.object_toolbar = QtWidgets.QToolBar()
        height = 25+screen_geometry.height()*0.05
        self.object_toolbar.setMinimumHeight(height*0.7)
        self.object_toolbar.setIconSize(QtCore.QSize(height*0.6, height*0.6))
        self.object_toolbar.setContentsMargins(2, 2, 2, 2)
        # self.object_toolbar.setStyleSheet("QToolBar{border-bottom: 1px solid #555555;}")

        self._filter_edit = FilterLineEdit(main_parent, ('icons.gui', 'search'))
        self._filter_edit.setMaximumWidth(500)
        self._filter_edit.setMinimumHeight(height*0.8)
        self._filter_edit.setPlaceholderText('Search...')
        self._filter_edit.setText("*")
        self._filter_edit.editingFinished.connect(self._on_filter_change)

        self._file_list = FileBrowser(main_parent, self.session, self)
        self._viewer = FileViewer(main_parent, self.session, self)

        self._file_list.current_changed.connect(self.on_current_change)

        self._navigator = Navigator(self.session, self._start_oid)
        self._navigator.add_on_current_changed(self._on_nav_changed)

        self.nav_oid = NavigationOIDControls(top_parent, self._navigator)
        self.nav_oid.setStyleSheet(
            "QToolButton:disabled {"
            "   font: lighter 9px;"
            "   text-decoration: none;"
            "}"
        )
        top_layout.addStretch(5)
        top_layout.addWidget(self.nav_oid, 95)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(10, 5, 10, 5)
        lo.setSpacing(5)
        lo.addWidget(self.object_toolbar)
        lo.addStretch(2)
        ho = QtWidgets.QHBoxLayout()
        ho.setSpacing(3)
        ho.addStretch(10)
        ho.addWidget(self._filter_edit, 40)
        ho.addStretch(10)
        lo.addWidget(buttons_box, 10)
        lo.addLayout(ho, 10)
        lo.addSpacerItem(QtWidgets.QSpacerItem(10,10))
        lo.addWidget(self._file_list, 60)

        main_parent.setLayout(lo)

        self.view_menu.setTitle('Browser')
        a = self.view_menu.addAction('Refresh', self.refresh)
        a.setShortcut(
            QtGui.QKeySequence(
                QtCore.Qt.Key_F5
            )
        )

        a = self.view_menu.addAction('Enable Navigation')
        a.setCheckable(True)
        a.setChecked(False)
        a.toggled.connect(self.enable_oid_navigation)

        self.allow_drag = False
        self.enable_oid_navigation(False)

        buttons_box.setAttribute(QtCore.Qt.WA_StyledBackground)
        buttons_box.setObjectName("categories")
        buttons_box.setContentsMargins(5, 2, 5, 2)
        buttons_box.setStyleSheet("QWidget#categories{"
                                  "background-color:#282828;"
                                  "}"
                                  "QPushButton{"
                                  "margin:0;border:0;border-radius:0;"
                                  "background-color:#3B3B3B;"
                                  "}"
                                  "QPushButton:checked{"
                                  "border:2px solid #FF888B;"
                                  "background-color:#404540;"
                                  "}"
                                  )
        buttons_box.setMaximumHeight(height)
        self._filter_edit.update_button_size()

    def _on_filter_change(self):
        self._file_list.set_filter(self._filter_edit.text().lower())

    def enable_oid_navigation(self, enabled=True):
        self._oid_navigation_enabled = enabled
        self.nav_oid.setVisible(enabled)

    def refresh(self):
        if self._block_refresh:
            return
        self._block_refresh = False

        self.update_categories()
        self.update_object_actions()
        self._file_list.set_filter(self._filter_edit.text().lower())
        if self._file_list:
            self._file_list.refresh()
        self._block_refresh = False

        self._block_refresh = False

    def update_categories(self):
        flow_obj = self.current_context()

        try:
            categories = flow_obj.get_browser_categories()
        except AttributeError:
            categories = [
                {
                    'id': 'M',
                    'style': {'icon': resources.get('icons.gui', "model")},
                    'name': "Models"
                }
            ]

        categories_id = set([category['id'] for category in categories])
        current_categories = set([category['id'] for category in self.categories])
        if not categories_id.difference(current_categories):
            return
        self.categories = categories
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
            self.buttons_layout.addWidget(btn, 30)
            btn.setCheckable(True)
        self.buttons_layout.addStretch(10)
        self.categories_buttons.button(0).setChecked(True)
        self._file_list.set_category(self.categories[0]['id'])

    def update_object_actions(self):
        flow_obj = self.current_context()
        self.object_menu.setTitle(flow_obj.name())

        self.object_menu.clear()
        session = self.session
        _build_menu_from_flow_object(self.object_menu, session, flow_obj, self.run_action)
        self.object_menu.menuAction().setVisible(True)
        self.object_toolbar.clear()
        for action in self.object_menu.actions():
            self.object_toolbar.addAction(action)

    def category_changed(self):
        self._file_list.set_category(self.categories[self.categories_buttons.checkedId()]['id'])

    def on_current_change(self):
        if self._file_list.current_item():
            self._viewer.set_item(self._file_list.current_item().category, self._file_list.current_item().file)
            if not self._viewer.isVisible():
                pos = self._viewer.pos()
                self._viewer.setVisible(True)
                if not pos.isNull():
                    self._viewer.move(pos)
        else:
            self._viewer.reset()

    def can_goto(self, oid):
        return self._oid_navigation_enabled

    def goto(self, oid):
        if self.can_goto(oid):
            self._navigator.goto(oid, new_view=False)

    def goto_request(self, oid):
        self._navigator.goto(oid, new_view=False)

    def _on_nav_changed(self):
        self.nav_oid.update()
        view_title = self._navigator.current_oid()
        self.set_view_title('Browser @ %s' % (view_title,))
        self.check_current_object()
        self.refresh()

    def current_context(self):
        oid = self._navigator.current_oid()
        return self.session.get_actor('Flow').get_object(oid)

    def check_current_object(self):
        flow_obj = self.current_context()
        for attribute in ['get_browser_categories', 'get_file', 'find_files']:
            if not hasattr(flow_obj, attribute):
                raise RuntimeError('%r does not support this view\n'
                                   '%r method is not defined' % (flow_obj, attribute))

    def on_show(self):
        self.check_current_object()
        # self._on_nav_changed()
        self.refresh()

    def resizeEvent(self, event):
        for button in self.categories_buttons.buttons():
            height = button.parent().height()
            button.setMaximumSize(height, height)
            if not button.text():
                button.setIconSize(button.maximumSize() * 0.8)

    def receive_event(self, event, data):
        if not self.isVisible() or not self.current_context():
            return
        if not self.current_context().oid() or event != "flow_touched":
            return
        if self._viewer.current_oid() and self._viewer.current_oid() in data['oid']:
            self._viewer.refresh()
        if self._file_list and self.current_context().oid() in data['oid']:
            self._file_list.refresh()

    def run_action(self, action_oid):
        k_view = self
        session = k_view.session

        if not session.cmds.Flow.action_needs_dialog(action_oid):
            result = session.cmds.Flow.run_action(action_oid, None)
            if result:
                if result.get('goto'):
                    self._filter_edit.setText(result.get('goto'))
                    self.refresh()
            return

        self.show_action_dialog(action_oid)

    def show_action_dialog(self, action_oid):
        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self.run_action(action_oid)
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
