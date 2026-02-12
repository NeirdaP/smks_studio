import hashlib
import functools
import logging
import os

import six
from kabaret.app import resources
from six import string_types as basestring

from qtpy import QtWidgets, QtGui, QtCore

from kabaret.app.ui.gui.widgets.flow.map_field import MapField, MapFieldFilterLineEdit, MapFieldTree, MapFieldTreeItem
from kabaret.app.ui.gui.widgets.flow.flow_field import FormField, ObjectSummary
from kabaret.app.ui.gui.widgets import event_filters

from .flow_field import ActionsMenu, SmksActionsMenuButton, SmksSpaceField


def make_color(name):
    name = name.encode()
    max = (2 ** 32)
    part_size = int(len(name) / 3)

    r = int(hashlib.sha1(name[:part_size]).hexdigest(), 16) % max
    g = int(hashlib.sha224(name[part_size:-part_size]).hexdigest(), 16) % max
    b = int(hashlib.sha256(name[-part_size:]).hexdigest(), 16) % max
    max = float(max - 1)
    return int(255 * r / max), int(150 * g / max), int(150 * b / max)


class HtmlMapItemDelegate(QtWidgets.QStyledItemDelegate):

    def __init__(self, *args, **kwargs):
        super(HtmlMapItemDelegate, self).__init__(*args, **kwargs)
        self._margins = dict()  # stores icons margin

    def initStyleOption(self, option, index):
        super(HtmlMapItemDelegate, self).initStyleOption(option, index)
        option.text = index.data().replace('\n', '<br/>')

    def paint(self, painter, option, index):
        item_option = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(item_option, index)
        style = item_option.widget.style() if item_option.widget else QtWidgets.QApplication.style()
        pen = index.data(QtCore.Qt.ForegroundRole)
        if not pen:
            color = item_option.palette.color(option.palette.Text)
        else:
            color = pen.color()
            item_option.palette.setColor(option.palette.Text, color)

        brush = index.data(QtCore.Qt.BackgroundRole)
        if not brush:
            background = item_option.palette.color(option.palette.Background)
        else:
            background = brush.color()
            item_option.palette.setColor(option.palette.Background, background)

        # init html text
        doc = QtGui.QTextDocument()
        text = item_option.text
        text = "<font color=\"#%s\">%s</font>" % (hex(color.rgb())[2:], text)
        doc.setHtml(text)
        item_option.text = ''

        # process and store margins involved by icons
        margin_x, margin_y = 2, (option.rect.height() - doc.size().height()) * 0.5
        if item_option.icon and not item_option.icon.isNull():
            margin_x += style.pixelMetric(QtWidgets.QStyle.PM_ListViewIconSize)
        self._margins[index.row()] = max(margin_x, self._margins.get(index.row(), 0))

        # draw cell
        painter.fillRect(item_option.rect, background)
        style.drawControl(QtWidgets.QStyle.CE_ItemViewItem, item_option, painter, item_option.widget)

        # draw text
        painter.save()  # push current transform state
        painter.translate(item_option.rect.left() + margin_x, item_option.rect.top() + margin_y)
        doc.drawContents(painter,
                         QtCore.QRect(0, 0, item_option.rect.width() - margin_x, item_option.rect.height() - margin_y))
        painter.restore()  # pop/restore transform state

    def sizeHint(self, option, index):
        item_option = QtWidgets.QStyleOptionViewItem(option)
        doc = QtGui.QTextDocument()
        doc.setHtml(index.data().replace('\n', '<br/>'))

        margin_x = self._margins.get(index.row(), 2)

        doc_size = doc.size().toSize()
        doc_size.setWidth(margin_x + doc_size.width())
        doc_size.setHeight(max(item_option.rect.height(), doc_size.height()))

        return doc_size

class SmksMapItem(MapFieldTreeItem):

    def update_row(self, row):
        tree = self.treeWidget()
        columns = tree.columns
        self._row = row

        style = row.get('_style', {})

        for i, col in enumerate(columns):
            icon = style.get(col + '_icon')
            if icon:
                if isinstance(icon, six.string_types):
                    icon_ref = ('icons.flow', icon)
                else:
                    icon_ref = icon
                try:
                    icon = resources.get_icon(icon_ref, tree)
                except resources.NotFoundError as err:
                    logging.getLogger('kabaret.ui').debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
                    # remove any previously set icon
                    self.setIcon(i, QtGui.QIcon())
                else:
                    self.setIcon(i, icon)

            for suffix in ('_background-color', '_background_color'):
                background = style.get(col + suffix)
                if background:
                    if isinstance(background, six.string_types):
                        brush = QtGui.QBrush(QtGui.QColor(background))
                    else:
                        brush = QtGui.QBrush(QtGui.QColor(*background))
                    self.setBackground(i, brush)
                    break

            for suffix in ('_foreground-color', '_foreground_color'):
                foreground = style.get(col + suffix)
                if foreground:
                    if isinstance(foreground, six.string_types):
                        brush = QtGui.QBrush(QtGui.QColor(foreground))
                    else:
                        brush = QtGui.QBrush(QtGui.QColor(*foreground))
                    self.setForeground(i, brush)
                    break

            self.setText(i, str(row.get(col, '!')))

        icon = style.get('icon')
        if icon:
            if isinstance(icon, six.string_types):
                icon_ref = ('icons.flow', icon)
            else:
                icon_ref = icon
            try:
                icon = resources.get_icon(icon_ref, tree)
            except resources.NotFoundError as err:
                logging.getLogger('kabaret.smks_studio.ui').debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
                self.setIcon(0, QtGui.QIcon())
            else:
                self.setIcon(0, icon)

        for name in ('background-color', 'background_color'):
            background = style.get(name)
            if background:
                if isinstance(background, six.string_types):
                    brush = QtGui.QBrush(QtGui.QColor(background))
                else:
                    brush = QtGui.QBrush(QtGui.QColor(*background))

                for i in range(self.columnCount()):
                    self.setBackground(i, brush)
                break

        for name in ('foreground-color', 'foreground_color'):
            foreground = style.get(name)
            if foreground:
                if isinstance(foreground, six.string_types):
                    brush = QtGui.QBrush(QtGui.QColor(foreground))
                else:
                    brush = QtGui.QBrush(QtGui.QColor(*foreground))
                for i in range(self.columnCount()):
                    self.setForeground(i, brush)
                break


class SmksMapFieldTree(MapFieldTree):

    def __init__(self, field, parent):
        super(SmksMapFieldTree, self).__init__(field, parent)
        self._size_hint = QtCore.QSize()
        self._items = set()
        self._delegate = HtmlMapItemDelegate()
        self.setItemDelegate(self._delegate)

    def setSizeHint(self, *args):
        if isinstance(args[0], QtCore.QSize):
            self._size_hint = args[0]
        elif len(args) >= 2:
            self._size_hint = QtCore.QSize(args[0], args[1])

    def sizeHint(self):
        return self._size_hint if self._size_hint.isValid() else super(SmksMapFieldTree, self).sizeHint()

    def apply_options(self, ui_config):
        super().apply_options(ui_config)
        height = ui_config.get("default_height")
        if height:
            self.setSizeHint(-1, height)

    def set_items(self, items):
        for oid, row in items:
            if not oid or not row:
                yield None
            else:
                self._items.add(oid)
                yield SmksMapItem(self, oid, row)

        self.update_column_width()

        if isinstance(self.sort_by, int):
            self.sortItems(self.sort_by, self.sort_order)
        elif isinstance(self.sort_by, str):
            self.sortItems(self.column_id(self.sort_by), self.sort_order)


class SmksMapInlineItem(QtWidgets.QPushButton):
    PROXY_FOLDER = "_K_MAP_PROXY"

    def __init__(self, oid, row, map_field, parent=None):
        super(SmksMapInlineItem, self).__init__(parent)
        self.oid = oid
        self._row = dict()
        style = self._row.get('_style', {})
        self.style = style
        self.color = style.get("color")
        if not self.color:
            self.color = QtGui.QColor(*make_color(self.oid.rsplit('/', 1)[-1]))
            self.color = QtGui.QColor.fromHsl(self.color.hue(), 75, 100)
        self.thumbnail = None
        thumbnail = map_field.session.cmds.Flow.get_thumbnail_info(self.oid)

        if thumbnail and thumbnail.get("is_image") and thumbnail["path"]:
            if os.path.isfile(thumbnail["path"]):
                self.thumbnail = thumbnail["path"]

        self._map_field = map_field

        self.drag_position = None
        self.drag_action = None
        self.icon_path = None
        self.hovered = False
        self.update_row(row)

    def get_activate_oid(self, col):
        style = self._row.get('_style', {})
        return style.get('activate_oid', None)

    def _make_proxy(self, path):
        import tempfile
        import hashlib

        try:
            from qtpy import QtGui, QtCore
        except ImportError:
            return path

        proxy_folder = os.path.join(tempfile.gettempdir(), self.PROXY_FOLDER)
        basename = hashlib.md5(path.encode()).hexdigest() + os.path.splitext(path)[1]
        low_path = os.path.join(proxy_folder, basename)
        if not os.path.isfile(low_path):
            try:
                os.makedirs(os.path.dirname(low_path))
            except OSError:
                pass
            QtGui.QPixmap(path).scaled(512, 512, QtCore.Qt.KeepAspectRatioByExpanding).save(low_path)
        return low_path

    def update_row(self, row):
        self._row = row
        style = row["_style"]
        label = '\n'.join([value for value in row.values() if isinstance(value, basestring)])
        self.setText(label)
        color = style.get("color")
        if color:
            self.color = QtGui.QColor(*color)

        session = self._map_field.session

        style_css = dict({
            "text-align": "center",
            "background-color": "#%s" % hex(self.color.rgb())[2:],
        })
        thumbnail = session.cmds.Flow.get_thumbnail_info(self.oid)
        if thumbnail and thumbnail.get("is_image") and thumbnail["path"]:
            path = thumbnail["path"]
            if os.path.isfile(path):
                low_path = self._make_proxy(path)
                style_css["border-image"] = "url(%r)" % low_path.replace('\\', '/')

        icon = style.get("icon")
        if icon:
            self.icon_path = resources.get("icons.flow", icon)

        style_css["color"] = "#%s" % hex(self.palette().buttonText().color().rgb())[2:]
        self.setStyleSheet("QPushButton {%s}" % ";".join("%s: %s" % (key, value) for key, value in style_css.items()))

    def enterEvent(self, event):
        super().enterEvent(event)
        self.hovered = True

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hovered = False

    def paintEvent(self, event):
        from smks_studio.utils import color as color_utils
        text = self.text()
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        text_rect = QtCore.QRect(self.rect())
        text_rect.setTop(text_rect.y() + text_rect.height() * 0.75)

        # Paint thumbnail and background
        thumbnail_rect = QtCore.QRect(self.rect())
        thumbnail_rect.setBottom(thumbnail_rect.y() + thumbnail_rect.height() * 0.75)
        if self.thumbnail:
            thumbnail_image = QtGui.QImage(self.thumbnail)
        else:
            thumbnail_image = QtGui.QImage(resources.get("icons.flow", "background_image"))

        scaled_image = thumbnail_image.scaled(
            thumbnail_rect.size(),
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation
        )

        image_rect = QtCore.QRect(
            (thumbnail_rect.width() - scaled_image.width()) / 2,
            (thumbnail_rect.height() - scaled_image.height()) / 2,
            scaled_image.width(),
            scaled_image.height()
        )
        painter.fillRect(thumbnail_rect, QtGui.QColor(60, 60, 60))
        painter.drawImage(image_rect, thumbnail_image)

        painter.fillRect(text_rect, self.color)
        painter.drawText(text_rect, QtCore.Qt.AlignCenter, text)

        # Paint icon
        if self.icon_path:
            image_size = text_rect.height()/2
            margin = image_size/2
            image = QtGui.QImage(self.icon_path)
            image_rect = QtCore.QRect(
                text_rect.left() + margin,
                text_rect.top() + margin,
                image_size,
                image_size
            )
            painter.drawImage(image_rect, image)

        # Paint hovering
        if self.hovered:
            hovered_color = QtGui.QColor(color_utils.HIGHLIGHT_COLOR)
            hovered_color.setAlpha(50)
            painter.fillRect(self.rect(), hovered_color)
            painter.setPen(QtGui.QColor(255, 255, 255))
            painter.drawRect(self.rect())
            self.setCursor(QtCore.Qt.PointingHandCursor)

    def start_drag(self):
        session = self._map_field.session

        drag = QtGui.QDrag(self)
        oids = [self.oid]
        mime_data = QtCore.QMimeData()
        md = session.cmds.Flow.to_mime_data(oids)
        for data_type, data in md.items():
            mime_data.setData(data_type, data)
        drag.setMimeData(mime_data)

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
        return super(SmksMapInlineItem, self).eventFilter(target, event)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.drag_position = event.pos()
            self.drag_action = None
        super(SmksMapInlineItem, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_position is not None and self.drag_action is None:
            if (event.pos() - self.drag_position).manhattanLength() > QtWidgets.QApplication.startDragDistance():
                self.start_drag()
        super(SmksMapInlineItem, self).mouseMoveEvent(event)


class SmksMapFieldInline(QtWidgets.QScrollArea):
    itemClicked = QtCore.Signal(SmksMapInlineItem, int)

    def __init__(self, field, parent):
        super(SmksMapFieldInline, self).__init__(parent)

        self.field = field
        self.session = field.session
        self._default_height = 80

        self._size_hint = QtCore.QSize()
        self._main_widget = QtWidgets.QWidget(self)
        self._main_layout = QtWidgets.QHBoxLayout(self._main_widget)
        self._main_layout.setContentsMargins(4, 2, 4, 2)
        self._main_layout.setSpacing(2)
        self._main_widget.setLayout(self._main_layout)
        self.setWidget(self._main_widget)

        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)

        self._items = dict()

    def apply_options(self, options):
        self._default_height = options.get("default_height", self._default_height)

    def has_item(self, oid):
        return oid in self._items

    def selectedItems(self):
        return []

    def itemAt(self, pos):
        for item in self._items.values():
            # Add the scroll to the position get the proper item
            slider_x_position = self.horizontalScrollBar().sliderPosition()
            if item.geometry().contains(pos.x() + slider_x_position, pos.y()):
                return item
        return None

    def _get_thumbnail(self, icon_name, resource_folder='icons.flow'):
        from kabaret.app import resources
        if isinstance(icon_name, basestring):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get(*icon_ref)
        except resources.NotFoundError as err:
            self.session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
            return None
        return icon

    def resizeEvent(self, event):
        super(SmksMapFieldInline, self).resizeEvent(event)

        size = self.size()
        button_size = self._default_height
        minimum_size = QtCore.QSize(button_size, button_size)

        for item in self._items.values():
            item.setMinimumSize(button_size, button_size)
            minimum_size = minimum_size.expandedTo(item.sizeHint())

        button_size = max(minimum_size.width(), minimum_size.height())
        for item in self._items.values():
            item.setFixedSize(button_size, button_size)

        self._main_widget.setMinimumSize(
            len(self._items) * (button_size + 2 * self._main_layout.spacing()), button_size
        )

        self.field.child(0).setSizeHint(0, self.sizeHint())
        self.field.treeWidget().scheduleDelayedItemsLayout()

    def set_items(self, items):
        size = self.size()
        button_size = self._default_height
        minimum_size = QtCore.QSize(button_size, button_size)

        for item in items:
            oid, info = item
            if not oid or not info:
                continue
            button = SmksMapInlineItem(oid, info, self)
            button.setMinimumSize(button_size, button_size)
            button.clicked.connect(functools.partial(self.itemClick, button))
            minimum_size = minimum_size.expandedTo(button.sizeHint())

            self._main_layout.addWidget(button)
            self._items[oid] = button
            yield button

        button_size = max(minimum_size.width(), minimum_size.height())
        for item in self._items.values():
            item.setFixedSize(button_size, button_size)

        self._main_widget.setMinimumSize(
            len(self._items) * (button_size + 2 * self._main_layout.spacing()),
            button_size
        )

        self.field.child(0).setSizeHint(0, self.sizeHint())
        self.field.treeWidget().scheduleDelayedItemsLayout()

    def itemClick(self, button):
        self.itemClicked.emit(button, 0)

    def get_item(self, oid):
        return self._items.get(oid)

    def set_columns(self, columns):
        pass

    def clear(self):
        if self._main_layout.count():
            child = self._main_layout.takeAt(0)
            while child:
                self._main_layout.removeItem(child)
                child = self._main_layout.takeAt(0)
        self._items = dict()

    def setSizeHint(self, *args):
        if isinstance(args[0], QtCore.QSize):
            self._size_hint = args[0]
        elif len(args) >= 2:
            self._size_hint = QtCore.QSize(args[0], args[1])

    def sizeHint(self):
        if not self._size_hint.isNull() and self._size_hint.isValid():
            return self._size_hint
        size = self._main_widget.sizeHint()
        horizontal_scroll = self.horizontalScrollBar()
        if horizontal_scroll.isVisible():
            size.setHeight(size.height()+self.horizontalScrollBar().height())
        return size


class _SmksMapField(FormField):

    def __init__(self, parent, map_widget):
        self.map_widget = map_widget
        super(_SmksMapField, self).__init__(parent)
        self.setFlags(QtCore.Qt.NoItemFlags)

    def build(self):
        self.treeWidget().setFirstItemColumnSpanned(self, True)
        self.setItemWidget(0, self.map_widget)

    def on_touch_event(self, oid):
        pass

    def sizeHint(self, column):
        return self.map_widget.sizeHint()


class _Widget(QtWidgets.QWidget):
    """
    Override for getting a valid sizeHint
    """

    def __init__(self, tree, layout_type=QtWidgets.QVBoxLayout):
        super(_Widget, self).__init__(tree)
        lo = layout_type()
        lo.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lo)


class ActionsButtonsList(QtWidgets.QWidget):

    def __init__(self, session, oid, parent, action_callback, context):
        super(ActionsButtonsList, self).__init__(parent)
        self._layout = QtWidgets.QHBoxLayout()
        self.setLayout(self._layout)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._context = context
        self._session = session
        self._action_callback = action_callback
        self.oid = oid
        self._actions_info = []  # type: list[tuple]

    def showEvent(self, event):
        super(ActionsButtonsList, self).showEvent(event)
        self._build()

    def _build(self):
        while self._layout.count():
            item = self._layout.takeAt(0)  # type: QtWidgets.QLayoutItem
            if item.widget():
                item.widget().deleteLater()

        self._actions_info = self._session.cmds.Flow.get_object_actions(self.oid, self._context)
        for index, group, relative_path, data in self._actions_info:
            if group:
                continue
            action_button = self.make_action_button(data, relative_path[-1])
            self._layout.addWidget(action_button)

    def make_action_button(self, data, name):
        ui_options = data.get('ui', {})
        enabled = ui_options.get('enabled', True)
        icon_name = ui_options.get('icon') or 'action'
        if isinstance(icon_name, six.string_types):
            icon_ref = ('icons.flow', icon_name)
        else:
            icon_ref = icon_name
        label = ui_options.get('label', "")
        tooltip = ui_options.get('tooltip', "")
        if not label and name:
            label = name.strip('_').replace('_', ' ').title()

        tooltip = "{}: {}".format(label, tooltip) if tooltip else label
        action_button = QtWidgets.QToolButton(self)
        action_button.setIcon(resources.get_icon(icon_ref))
        action_button.setToolTip(tooltip)
        action_button.setEnabled(enabled)
        action_button.clicked.connect(functools.partial(self._action_callback, data["oid"]))

        return action_button


class SmksFilterLineEdit(MapFieldFilterLineEdit):

    def __init__(self, parent, map_tree):
        super(SmksFilterLineEdit, self).__init__(parent, map_tree)
        self._settings = QtCore.QSettings()
        self._key = "{}/map_filter".format(self.map_tree.oid)
        saved_value = self._settings.value(self._key, None)
        if saved_value:
            self.setText(saved_value)
            super(SmksFilterLineEdit, self)._on_edit(saved_value)

    def _on_edit(self, text):
        super(SmksFilterLineEdit, self)._on_edit(text)
        self._settings.setValue(self._key, text)


class SmksMapField(MapField):

    def __init__(self, parent, session, oid, ui_config=None):
        self._summary = None
        self._item_menu = None
        self._filter_edit = None
        self._children_builder = None
        self.actions_buttons = None  # type: None|ActionsButtonsList
        self._filter = ''
        self._build_timer = QtCore.QTimer()
        self._build_timer.setSingleShot(True)
        super(SmksMapField, self).__init__(parent, session, oid, ui_config)

    def __del__(self):
        self._children_builder = None

    def _pref_id(self):
        """ Returns an id used to manage preferences """
        fid = ''
        p = self.parent()
        if p is not None:
            fid = p._pref_id() + '.'
        fid += self._label
        return fid

    def build(self):
        # self.setTextAlignment(0, QtCore.Qt.AlignCenter|QtCore.Qt.AlignRight)
        self._build_timer.timeout.connect(self._build_children_step)
        self.setFlags(QtCore.Qt.ItemIsEnabled)

        tree = self.treeWidget()
        self._mapped_action_menu = QtWidgets.QMenu(tree)

        top_widget = _Widget(tree, QtWidgets.QHBoxLayout)
        top_layout = top_widget.layout()

        top_layout.addStretch()

        self._item_menu = ActionsMenu(self.treeWidget())
        self._item_menu.hide()

        self._summary = None
        # top_layout.addWidget(self._summary)

        if self.ui_config.get('show_filter', False):
            self._filter_edit = SmksFilterLineEdit(top_widget, self)
            self._filter_edit.setVisible(False)
            self._filter_edit.setPlaceholderText("Filter...")
            top_layout.addWidget(self._filter_edit)

        title = QtWidgets.QWidget()
        title_layout = QtWidgets.QHBoxLayout()
        title.setLayout(title_layout)
        title.setMaximumHeight(40)
        title_layout.setContentsMargins(0, 5, 0, 0)
        title_layout.addWidget(QtWidgets.QLabel(self._label))

        actions_menu = SmksActionsMenuButton(
            self.session, self.oid, title, tree.show_action_dialog, 'Flow.menu'
        )
        self.actions_buttons = ActionsButtonsList(
            self.session, self.oid, title, tree.show_action_dialog, 'Flow.menu'
        )
        self.actions_buttons.hide()
        title_layout.addWidget(actions_menu)
        title_layout.addWidget(self.actions_buttons)
        title_layout.addStretch()
        title_layout.addWidget(top_widget)

        self.setIcon(0, self._get_config_icon())
        self.setItemWidget(0, title)
        self.show_may_have_children()

    def _build_children_step(self):
        try:
            self.childCount()
        except RuntimeError:  # internal error
            return
        if self._children_builder:
            try:
                next(self._children_builder)
            except StopIteration:
                self._children_builder = None
            self._build_timer.start(5)

    def apply_filter(self, filter):
        self._filter = filter
        self.update_content()

    def build_children(self):
        tree = self.treeWidget()

        main_widget = _Widget(tree)
        lo = main_widget.layout()
        resizer = event_filters.MouseResizer(main_widget, self.update_height, horizontal=False)
        resizer.propagate_events = False
        main_widget.installEventFilter(resizer)

        if self.ui_config.get("inline_view", False):
            self._map_tree = SmksMapFieldInline(self, None)
            self._map_tree.itemClicked.connect(
                self._on_mapped_double_clicked
            )
            self._map_tree.customContextMenuRequested.connect(
                self._on_mapped_context_menu
            )
        else:
            self._map_tree = SmksMapFieldTree(self, None)

            self._map_tree.itemDoubleClicked.connect(
                self._on_mapped_double_clicked
            )
            self._map_tree.customContextMenuRequested.connect(
                self._on_mapped_context_menu
            )
            self._map_tree.installEventFilter(
                event_filters.IgnoreMouseButton(self._map_tree)
            )
            self._map_tree.viewport().installEventFilter(
                event_filters.IgnoreMouseButton(self._map_tree)
            )

        self._map_tree.apply_options(self.ui_config)

        lo.addWidget(self._map_tree)

        self.addChild(_SmksMapField(self, main_widget))
        self.addChild(SmksSpaceField(self, 5))
        if self._filter_edit:
            self._filter_edit.show()
        self.update_content()

    def update_content(self):
        if self._map_tree:
            self._children_builder = None
            if self._build_timer.isActive():
                self._build_timer.stop()

            self._map_tree.clear()
            self._map_tree.set_columns(self.session.cmds.Flow.get_mapped_columns(self.oid))

            rows = self.session.cmds.Flow.get_mapped_rows(
                self.oid, filter=self._filter, page_size=self.ui_config.get("page_size")
            )

            self._children_builder = self._map_tree.set_items(rows)
            if self._children_builder:
                try:
                    next(self._children_builder)
                except StopIteration:
                    pass
                else:
                    self._build_timer.start(15)
            self.actions_buttons.setVisible(self.isExpanded())
        # self._summary.load_summary(self.oid)

    def _on_mapped_context_menu(self, point):
        if self._map_tree:
            selected = self._map_tree.selectedItems()
            # double check with itemAt bc there's a thing
            # going on when... whatever... trust me -__-"
            item = self._map_tree.itemAt(point)
            if not item:
                return

            try:
                selected[1]
            except IndexError:
                # fall back to single item when only one is selected:
                selected = None

            got_actions = None
            if not selected:
                actions_info = self.session.cmds.Flow.get_object_actions(item.oid, 'Flow.menu')
            else:
                actions_info = self.session.cmds.Flow.get_objects_actions([i.oid for i in selected], 'Flow.menu')

            got_actions = self._item_menu.load_actions(actions_info,
                                                       self.treeWidget().show_action_dialog)
            if got_actions:
                self._item_menu.exec_(self._map_tree.viewport().mapToGlobal(point))
