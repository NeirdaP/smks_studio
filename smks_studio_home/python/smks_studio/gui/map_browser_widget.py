import os
import functools

from six import string_types as basestring

from collections import OrderedDict

from qtpy import QtWidgets, QtCore, QtGui

from kabaret.flow_button_pages.button_home import IconChoice, ColorChoice
from kabaret.app.ui.gui.widgets.flow.flow_view import CustomPageWidget, QtWidgets, QtCore, QtGui
from kabaret.app.ui.gui.widgets.flow_layout import FlowLayout
from kabaret.app import resources


class Cache(object):

    SETTINGS_KEY = "smks_map/cache"
    PATH = None

    @classmethod
    def get(cls, filename):
        if not cls.PATH:
            cls.init()
        return os.path.join(cls.PATH, filename)

    @classmethod
    def init(cls):
        import tempfile

        settings = QtCore.QSettings()

        cls.PATH = settings.value(cls.SETTINGS_KEY)
        if not cls.PATH or not os.path.isdir(cls.PATH):
            cls.PATH = tempfile.mkdtemp(suffix="SMKS_HOME_CACHE")
            settings.setValue(cls.SETTINGS_KEY, cls.PATH)


class StatusLabel(QtWidgets.QLabel):

    clicked = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        super(StatusLabel, self).__init__(*args, **kwargs)

    def mouseReleaseEvent(self, event):
        self.clicked.emit()


class _WithMenu(object):

    def __init__(self):
        super(_WithMenu, self).__init__()
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.on_context_menu)
        self._menu = None

    def get_session(self):
        raise NotImplementedError()

    def _update_menu(self, actions):
        last_group = None

        if not self._menu:
            self._menu = QtWidgets.QMenu(self)

        self._menu.clear()
        for group, label, data, enabled, icon_ref in actions:
            if last_group != group:
                self._menu.addSeparator()
            last_group = group
            action_oid = data['oid']
            menu_callback = lambda oid=action_oid: self.show_action_dialog(oid)  # noqa
            action = self._menu.addAction(label, menu_callback)
            if not enabled:
                action.setEnabled(False)
            if icon_ref and icon_ref[1]:
                try:
                    icon = resources.get_icon(icon_ref, self)
                except resources.NotFoundError as err:
                    self.get_session().log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
                else:
                    action.setIcon(icon)

    def on_context_menu(self):
        actions_info = self.get_session().cmds.Flow.get_object_actions(self.oid, "Flow")

        actions = []
        for index, group, path, data in actions_info:
            enabled = data.get('ui', {}).get('enabled', True)
            icon_name = data.get('action_icon') or 'action'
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
            actions.append((
                group,
                label,
                data,
                enabled,
                icon_ref
            ))
        self._update_menu(actions)
        self._menu.exec_(QtGui.QCursor.pos())


class ItemButton(QtWidgets.QPushButton, _WithMenu):
    image_missing = None

    @classmethod
    def get_default_thumbnail(cls):
        return resources.get(
            'icons.fbp', '{}-{}'.format(
                IconChoice.default(),
                ColorChoice.default(),
            )
        )

    @classmethod
    def get_missing_pixmap(cls):
        if not cls.image_missing:
            image_path = cls.get_default_thumbnail()
            cls.image_missing = QtGui.QPixmap(image_path).scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding)
            cls.scaled_image_missing = cls.image_missing.scaled(200, 200, QtCore.Qt.KeepAspectRatioByExpanding)
        return cls.image_missing

    def __init__(self, page, oid, info, button_height=100):
        super(ItemButton, self).__init__(page)
        _WithMenu.__init__(self)  # ugly but QObject does not call super.__init__ so cannot auto call all super __init__

        self.page = page
        self.oid = oid
        self.info = info

        layout = QtWidgets.QVBoxLayout()
        self.setLayout(layout)

        style = info.get('_style', {})
        icon = style.get('icon')
        thumbnail = None

        if icon:
            if isinstance(icon, basestring):
                icon_ref = ('icons.flow', icon)
            else:
                icon_ref = icon
            try:
                thumbnail = resources.get(*icon_ref)
            except resources.NotFoundError:
                thumbnail = icon
                # self.setIcon(0, icon)

        color = "palette(dark)"
        for property in ('background-color', 'background_color'):
            background = style.get(property)
            if background:
                if isinstance(background, basestring):
                    color = background
                else:
                    color = "rgb(%s,%s,%s)" % background
                break

        if not thumbnail or not os.path.isfile(thumbnail):
            self.thumbnail = self.get_missing_pixmap()
        else:
            cached = Cache.get(os.path.basename(thumbnail))
            if os.path.isfile(cached):
                self.thumbnail = QtGui.QPixmap(cached)
            else:
                self.thumbnail = QtGui.QPixmap(thumbnail)
                self.thumbnail.scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding,
                                      QtCore.Qt.SmoothTransformation).save(cached)
        self.scaled_thumbnail = self.thumbnail.scaled(100, 100, QtCore.Qt.KeepAspectRatioByExpanding,
                                                      QtCore.Qt.SmoothTransformation)

        self.thumbnail_lbl = QtWidgets.QLabel(self)
        self.separator = QtWidgets.QFrame(self)
        self.title_lbl = QtWidgets.QLabel(self)

        self.thumbnail_lbl.setPixmap(self.scaled_thumbnail)
        self.thumbnail_lbl.setFixedSize(100, 100)

        self.separator.setLineWidth(1)
        self.separator.setMidLineWidth(3)
        self.separator.setFrameStyle(QtWidgets.QFrame.HLine | QtWidgets.QFrame.Plain)
        self.separator.setMinimumSize(100, 3)

        text = ''
        for column in self.page.table_data[0]:
            text += '<h3>%s</h3>' % info.get(column, '?')

        tooltip = "<font color='#FED0AF' style='font-weight:bold;'>%s</font>" % text
        self.setToolTip(tooltip)
        self.title_lbl.setText(text)
        font = self.font()
        font.setPointSize(int(font.pointSize() * 1.5))
        font.setBold(True)
        self.title_lbl.setFont(font)

        layout.addWidget(self.thumbnail_lbl, 80, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.separator, 5, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.title_lbl, 20, alignment=QtCore.Qt.AlignCenter)
        layout.addStretch(5)

        self.clicked.connect(self.goto)
        self.setMinimumSize(layout.minimumSize())
        self.setStyleSheet("QPushButton {border-bottom: 5px solid %s;"
                           "border-bottom-right-radius:0; border-bottom-left-radius:0;} " % color)

    def resizeEvent(self, event):
        orig_size = self.thumbnail.size()
        w = min(orig_size.width(), self.width()*0.8)
        h = w * orig_size.height() / orig_size.width()
        if h > self.height() * 0.5:
            h = self.height() * 0.5
            w = h * orig_size.width() / orig_size.height()
        self.scaled_thumbnail = self.thumbnail.scaled(w, h,  QtCore.Qt.IgnoreAspectRatio,
                                                      QtCore.Qt.SmoothTransformation)
        self.thumbnail_lbl.setPixmap(self.scaled_thumbnail)
        self.thumbnail_lbl.setFixedSize(self.scaled_thumbnail.size())
        super(ItemButton, self).resizeEvent(event)

    def show_action_dialog(self, action_oid):
        self.page.show_action_dialog(action_oid)

    def get_session(self):
        return self.page.session

    def goto(self):
        self.page.page.goto(self.oid)


class MapBrowserPage(CustomPageWidget, _WithMenu):

    def __init__(self, host, session):
        super(MapBrowserPage, self).__init__(host, session)
        _WithMenu.__init__(self)  # ugly but QObject does not call super.__init__ so cannot auto call all super __init__
        self.shadow = None
        self.current_status = None
        self.setLayout(QtWidgets.QHBoxLayout())

        self.items_list = QtWidgets.QWidget(self)

        layout = FlowLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.items_list.setLayout(layout)

        self.types_menu = QtWidgets.QFrame()
        self.types_menu.setObjectName("ProjectMenu")
        menu_layout = QtWidgets.QVBoxLayout()
        self.types_menu.setLayout(menu_layout)

        self.types_menu.setMinimumWidth(150)
        self.types_menu.setMaximumWidth(350)
        self.types_menu.setStyleSheet("QFrame#ProjectMenu {"
                                      "background: rgb(25,30,30);"
                                      " margin-right:6px; "
                                      "border: 1px solid black; border-left: none;"
                                      "}")
        self.shadow = QtWidgets.QGraphicsDropShadowEffect()
        self.shadow.setOffset(4, 0)
        self.shadow.setBlurRadius(3)
        self.shadow.setColor(QtGui.QColor(10,10,10,150))
        self.types_menu.setGraphicsEffect(self.shadow)
        self.types_menu.setAutoFillBackground(True)
        self.types_menu.setAttribute(QtCore.Qt.WA_StyledBackground)

        self.table_data = [], []
        self._buttons = dict()
        self.normal_font = QtGui.QFont(self.font())
        self.normal_font.setPointSize(int(self.normal_font.pointSize() * 1.25))

        self.highlithed_font = QtGui.QFont(self.normal_font)
        self.highlithed_font.setBold(True)
        self.setMinimumSize(layout.minimumSize())

        self.drag_position = None
        self.drag_action = None
        self._pressed_item = None

    def resizeEvent(self, event):
        super(MapBrowserPage, self).resizeEvent(event)

        # Remove Stretch
        if self.parentWidget():
            self.parentWidget().layout().setContentsMargins(0,0,0,0)
            while self.parentWidget().layout().count() > 1:
                self.parentWidget().layout().takeAt(self.parentWidget().layout().count()-1)

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and self.drag_action is None and self._pressed_item:
            if (event.pos() - self.drag_position).manhattanLength() > QtWidgets.QApplication.startDragDistance():
                self.start_drag()
        super(MapBrowserPage, self).mouseMoveEvent(event)

    def start_drag(self):
        drag = QtGui.QDrag(self)
        data = QtCore.QMimeData()
        data.setText(self._pressed_item.oid)
        data.setData("kabaret/flow_oid", self._pressed_item.oid.encode())
        drag.setMimeData(data)
        self.drag_action = drag.exec_(QtCore.Qt.CopyAction)

    def eventFilter(self, target, event):
        if event.type() == QtCore.QEvent.MouseButtonRelease:
            self._pressed_item = None
        elif event.type() == QtCore.QEvent.MouseButtonPress:
            if event.button() == QtCore.Qt.LeftButton:
                if isinstance(target, ItemButton):
                    self._pressed_item = target
                    self.drag_position = event.pos()
                    self.drag_action = None

        return super(MapBrowserPage, self).eventFilter(target, event)

    def get_session(self):
        return self.session

    def _get_table_data(self):
        return self.session.cmds.Flow.get_mapped_columns(self.oid),\
               self.session.cmds.Flow.get_mapped_rows(self.oid)

    def _build_all(self):
        main_layout = self.layout()
        main_layout.setContentsMargins(5, 5, 15, 5)
        main_layout.setSpacing(10)

        area = QtWidgets.QScrollArea(self)
        area.setWidgetResizable(True)
        area.setWidget(self.items_list)

        vlo = QtWidgets.QVBoxLayout(self)
        vlo.addWidget(area)

        self.refresh_content()

        main_layout.addWidget(self.types_menu, 25)
        main_layout.addLayout(vlo, 70)

    def change_current_status(self, label):
        if self.current_status:
            self.current_status.setStyleSheet("")
            self.current_status.setFont(self.normal_font)
        self.current_status = label
        self.refresh_content()

    def refresh_content(self):
        if not self.oid:
            return

        self.table_data = self._get_table_data()

        if not self._buttons or len(self.table_data[1]) != len(self._buttons['All']):
            self.table_data = self._get_table_data()
            self._buttons = OrderedDict()

            self._buttons['All'] = []
            for row in self.table_data[1]:
                oid, row = row
                b = ItemButton(self, oid, row, 200)
                b.setFixedWidth(200)
                b.setVisible(False)
                type = row.get("_type")
                if type:
                    if type not in self._buttons:
                        self._buttons[type] = []
                    self._buttons[type].append(b)
                self._buttons['All'].append(b)
                b.installEventFilter(self)

            labels = []
            if len(self._buttons.keys()) > 2:
                m_layout = self.types_menu.layout()
                while m_layout.takeAt(0):
                    pass
                title_label = QtWidgets.QLabel(self.oid.rsplit('/', 1)[-1].title())
                font = QtGui.QFont(self.font())
                font.setPointSize(int(font.pointSize() * 1.75))
                title_label.setFont(font)
                m_layout.addWidget(title_label)

                for type in self._buttons:
                    label = StatusLabel(type)
                    label.setIndent(40)
                    label.setFont(self.normal_font)
                    m_layout.addWidget(label)
                    label.clicked.connect(functools.partial(self.change_current_status, label))
                    labels.append(label)

                m_layout.addStretch()
                self.current_status = labels[0]
            else:
                self.types_menu.setVisible(False)

            self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(self.on_context_menu)

        if self.current_status:
            self.current_status.setFont(self.highlithed_font)
            self.current_status.setStyleSheet('color:palette(highlight)')

        layout = self.items_list.layout()
        # Clear all layout items (including spacing stuff)
        li = layout.takeAt(0)
        while li is not None:
            w = li.widget()
            if w:
                w.setVisible(False)
            li = layout.takeAt(0)

        if not self.current_status or self.current_status.text() == "All":
            for status, buttons in self._buttons.items():
                for button in buttons:
                    layout.addWidget(button)
                    button.setVisible(True)
        else:
            for button in self._buttons[self.current_status.text()]:
                layout.addWidget(button)
                button.setVisible(True)

    def build(self):
        self._build_all()

    def show_action_dialog(self, action_oid):
        self.page.show_action_dialog(action_oid)

    def on_touch_event(self, oid):
        if self.oid.startswith(oid):
            self.refresh_content()
