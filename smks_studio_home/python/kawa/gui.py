from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app import resources

DISPLAY = 4
EDIT = 3


class Signal(object):
    def __init__(self):
        super(Signal, self).__init__()
        self.callbacks = []
        self._disabled = []

    def connect(self, func):
        self.callbacks.append(func)

    def disconnect(self, func):
        self.callbacks.remove(func)

    def disable(self):
        self._disabled.append(True)

    def enable(self):
        self._disabled.pop()

    def __call__(self, *args, **kwargs):
        if self._disabled:
            return
        for callback in self.callbacks:
            try:
                callback(*args, **kwargs)
            except TypeError:
                callback()


class KawaSearchBar(QtWidgets.QWidget):

    def __init__(self, parent, session):
        super(KawaSearchBar, self).__init__(parent)
        self._session = session
        self.setLayout(QtWidgets.QHBoxLayout())
        self.valid_button = QtWidgets.QPushButton(resources.get_icon(('icons.gui', 'search')), 'Walk', self)
        self.search_field = QtWidgets.QLineEdit()
        self.layout().addWidget(self.search_field, 80)
        self.layout().addWidget(self.valid_button, 20)

        self.valid_button.clicked.connect(self.search)
        self.search_field.returnPressed.connect(self.search)

        self.result_changed = Signal()
        self.oid = '/'

    def search(self):
        from session import KawaSession

        oid = self.search_field.text()
        if oid:
            if not oid.startswith('/'):
                oid = '/' + oid
            self.oid = oid
            result = KawaSession._resolve_content(self._session,oid)
            self.result_changed(result)
        else:
            self.oid = '/'


def _void_():
    pass


class KawaStyledItemDelegate(QtWidgets.QStyledItemDelegate):

    def __init__(self, table_widget):
        super(KawaStyledItemDelegate, self).__init__(table_widget)
        self.old_delegate = table_widget.itemDelegate()
        table_widget.setItemDelegate(self)
        self.current_editor = None
        self._current_editor_value = None
        self._indexes = []

    def createEditor(self, parent, option, index):
        from kabaret.app.ui.gui.widgets.editors import editor_factory

        item = self.parent().itemFromIndex(index)
        if item and item.type() == EDIT:
            widget = QtWidgets.QWidget(parent)
            widget.setLayout(QtWidgets.QHBoxLayout())
            alignment = index.model().data(index, QtCore.Qt.TextAlignmentRole) or option.displayAlignment
            widget.layout().setAlignment(alignment)
            widget.layout().setContentsMargins(0, 0, 0, 0)
            widget.layout().setSpacing(0)
            widget.setAutoFillBackground(True)
            widget.setAttribute(QtCore.Qt.WA_StyledBackground)

            ui_config = index.model().data(index, QtCore.Qt.UserRole)
            self.current_editor = editor_factory().create(parent, ui_config.get('editor_type'), ui_config)
            if ui_config.get('editor_type') == 'bool':
                self.current_editor.setMaximumWidth(30)
            else:
                self.current_editor.setMinimumSize(option.rect.size())
            if self.current_editor.needs_choices():
                self.current_editor._getter = lambda choices=ui_config['choices']: (self._current_editor_value, choices)
                self.current_editor._show_applied = _void_
            else:
                self.current_editor._getter = lambda: self._current_editor_value
            self.current_editor._setter = self.handle_editor_result
            self._current_editor_value = item.data(QtCore.Qt.EditRole)
            widget.layout().addWidget(self.current_editor)
            widget.focusInEvent = lambda event: self.current_editor.setFocus(QtCore.Qt.TabFocusReason)
            return widget
        return None

    def handle_editor_result(self, value):
        if self.current_editor:
            self._current_editor_value = value
            self.current_editor.update()

    def store_changes(self):
        if self.current_editor:
            self._indexes = self.parent().selectedIndexes()
            self.current_editor.apply()

    def setEditorData(self, _editor, index):
        editor = _editor.layout().itemAt(0).widget()
        editor.update()

    def setModelData(self, _editor, model, index):
        if not self._indexes:
            self.store_changes()
        indexes = self._indexes
        value = self._current_editor_value
        if value is not None and str(value) != str(model.data(index, QtCore.Qt.EditRole)):
            for selected_index in indexes:
                item = self.parent().itemFromIndex(selected_index)
                if item and item.type() == EDIT:
                    model.setData(selected_index,  value, QtCore.Qt.EditRole)
        self.current_editor = None
        self._current_editor_value = None
        self._indexes = []

    def paint(self, painter, option, index):
        item = self.parent().itemFromIndex(index)
        tree_widget = self.parent()
        style = self.parent().style()
        item_option = QtWidgets.QStyleOptionViewItem(option)
        item_option.palette = self.parent().parent().palette()
        value = index.model().data(index, QtCore.Qt.EditRole)
        alignment = index.model().data(index, QtCore.Qt.TextAlignmentRole) or item_option.displayAlignment
        alignment = alignment | QtCore.Qt.AlignVCenter

        if item:
            ui_config = index.model().data(index, QtCore.Qt.UserRole)
            margins = tree_widget.contentsMargins()
            if item.type() == EDIT:

                if ui_config.get('editor_type') == 'bool':
                    item_option.state = item_option.state | ((str(value) == 'True') and QtWidgets.QStyle.State_On)
                    button_option = QtWidgets.QStyleOptionButton()
                    button_option.state = item_option.state
                    button_option.rect = style.subElementRect(QtWidgets.QStyle.SE_CheckBoxIndicator, item_option, tree_widget)
                    if bool(option.state & QtWidgets.QStyle.State_Selected):
                        style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
                    style.drawControl(QtWidgets.QStyle.CE_CheckBoxLabel, button_option, painter, tree_widget)
                    style.drawPrimitive(QtWidgets.QStyle.PE_IndicatorCheckBox, button_option, painter, tree_widget)
                    return
                elif ui_config.get('editor_type') == 'choice':
                    complex_option = QtWidgets.QStyleOptionComboBox()
                    complex_option.state = item_option.state
                    complex_option.rect = item_option.rect
                    if bool(option.state & QtWidgets.QStyle.State_Selected):
                        style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
                    style.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, complex_option, painter, tree_widget)
                else:
                    item_option.rect = style.subElementRect(QtWidgets.QStyle.SE_LineEditContents, item_option, tree_widget)
                    item_option.state = item_option.state & (~QtWidgets.QStyle.State_Selected)
                    style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
                    style.drawPrimitive(QtWidgets.QStyle.PE_FrameLineEdit, item_option, painter, tree_widget)
            if value is not None and str(value):
                text_rect = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, item_option, tree_widget)
                text_rect = text_rect.adjusted(margins.left()+2, margins.top(), -margins.right()-2, -margins.bottom())
                style.drawItemText(painter, text_rect, alignment, option.palette,
                                   bool(item_option.state & QtWidgets.QStyle.State_Enabled), str(value))
            elif ui_config.get('placeholder'):
                item_option.palette.setColor(QtGui.QPalette.Text,
                                             option.palette.color(QtGui.QPalette.Disabled, QtGui.QPalette.Text).darker(150))
                item_option.font.setPointSize(int(option.font.pointSize() * 0.8))
                text_rect = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, item_option, tree_widget)
                text_rect = text_rect.adjusted(margins.left()+2, margins.top(), -margins.right()-2, -margins.bottom())
                style.drawItemText(painter, text_rect, alignment, item_option.palette, True,
                                   ui_config.get('placeholder'), QtGui.QPalette.Text)


class KawaHorizontalHeader(QtWidgets.QHeaderView):

    def __init__(self, table_widget):
        super(KawaHorizontalHeader, self).__init__(QtCore.Qt.Horizontal, table_widget)
        self.setSectionsClickable(True)
        self._mouse_pos = QtCore.QPoint()

    def paintSection(self, painter, rect, index):
        item = None
        for row in range(self.parent().rowCount()):
            item = self.parent().item(row, index)
            if item and item.type() == EDIT:
                break
        if item and item.type() == EDIT:
            style = self.parent().style()
            section_option = QtWidgets.QStyleOptionHeader()
            section_option.state = QtWidgets.QStyle.State_Enabled
            if rect.contains(self._mouse_pos):
                section_option.state = section_option.state | QtWidgets.QStyle.State_MouseOver
            section_option.state = section_option.state
            section_option.rect = rect

            painter.setPen(self.parent().palette().color(QtGui.QPalette.Mid))

            style.drawControl(QtWidgets.QStyle.CE_HeaderSection, section_option, painter)
            painter.drawRect(rect.adjusted(0, 1, 0, -1))
            # style.drawPrimitive(QtWidgets.QStyle.PE_FrameDefaultButton, section_option, painter)
            style.drawPrimitive(QtWidgets.QStyle.PE_IndicatorHeaderArrow, section_option, painter, self.parent())

    def mouseMoveEvent(self, event):
        self._mouse_pos = event.pos()
        super(KawaHorizontalHeader, self).mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._mouse_pos = QtCore.QPoint()
        super(KawaHorizontalHeader, self).leaveEvent(event)

    def sectionClicked(self, index):
        first_item = self.parent().item(0, index)
        if first_item and first_item.type() == EDIT:
            self.parent().selectColumn(index)


class KawaVerticalHeader(QtWidgets.QHeaderView):

    def __init__(self, table_widget):
        super(KawaVerticalHeader, self).__init__(QtCore.Qt.Vertical, table_widget)
        self.setSectionsClickable(True)
        self._mouse_pos = QtCore.QPoint()
        self.setAlternatingRowColors(True)

    def paintSection(self, painter, rect, index):
        tree_widget = self.parent()
        item = tree_widget.verticalHeaderItem(index)

        style = tree_widget.style()
        margins = tree_widget.contentsMargins()
        section_option = QtWidgets.QStyleOptionViewItem()
        section_option.state = QtWidgets.QStyle.State_Enabled

        if rect.contains(self._mouse_pos):
            section_option.state = section_option.state | QtWidgets.QStyle.State_MouseOver
        for selected in tree_widget.selectedIndexes():
            if selected.row() == index:
                section_option.state = section_option.state | QtWidgets.QStyle.State_Selected
                break
        section_option.state = section_option.state
        section_option.rect = rect

        if not self.alternatingRowColors() or index % 2 == 0:
            painter.fillRect(rect, section_option.palette.window())
        else:
            painter.fillRect(rect, section_option.palette.color(QtGui.QPalette.AlternateBase))
        style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewRow, section_option, painter, tree_widget)

        section_option.font.setPointSize(int(section_option.font.pointSize() * 1.2))
        text_rect = rect
        text_rect = text_rect.adjusted(margins.left() + 2, margins.top(), -margins.right() - 2, -margins.bottom())
        style.drawItemText(painter, text_rect, QtCore.Qt.AlignLeft, section_option.palette, True,
                           item.data(QtCore.Qt.DisplayRole))

    def mouseMoveEvent(self, event):
        self._mouse_pos = event.pos()
        super(KawaVerticalHeader, self).mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._mouse_pos = QtCore.QPoint()
        super(KawaVerticalHeader, self).leaveEvent(event)


class KawaTable(QtWidgets.QTableWidget):

    def __init__(self, session, parent=None):
        super(KawaTable, self).__init__(parent)
        self._session = session
        self.setStyleSheet("QTableView{background: transparent; alternate-background-color:palette(alternate-base)}\n"
                           "QTableView:item{background: palette(base);}\n"
                           "QTableView:item:disabled{background: palette(alternate-base);}\n"
                           "QTableView:item:selected{background: palette(highlight);}\n")
        self.setShowGrid(False)
        self.setEditTriggers(QtWidgets.QAbstractItemView.CurrentChanged)
        self.item_delegate = KawaStyledItemDelegate(self)
        self.setHorizontalHeader(KawaHorizontalHeader(self))
        self.setVerticalHeader(KawaVerticalHeader(self))

        self.verticalHeader().setAlternatingRowColors(True)
        self.setAlternatingRowColors(True)

        self.setRowCount(0)
        self.setColumnCount(2)
        self.objects = []  # list of tuple (object oid, exposed parameter)
        self.goto_triggered = Signal()
        self.dataHasChanged = Signal()
        self._model = self.model()
        self._model.dataChanged.connect(self.handle_changes)

    def handle_changes(self, topLeft, rightBottom):
        self.dataHasChanged(topLeft, rightBottom)

    def oid(self, row, column):
        return self.oid_from_item(self.item(row, column))

    def oid_from_item(self, item):
        object = self.objects[item.row()]
        return object[0] + '/' + object[1][int(item.column() / 2)]

    def setObject(self, row, oid, name=''):
        if not name:
            name = oid
        if row >= self.rowCount():
            self.setRowCount(row+1)
            self.objects = self.objects + [['', ['goto']]]
        self.setVerticalHeaderItem(row, QtWidgets.QTableWidgetItem(name))
        self.objects[row] = [oid, ['goto']]
        self.dataHasChanged.disable()
        for column in range(self.columnCount()):
            self.setItem(row, column, None)
        self.dataHasChanged.enable()

        goto_button = QtWidgets.QPushButton('Go To')
        goto_button.setEnabled(False)
        goto_button.clicked.connect(lambda _row=row: self.goto(_row))
        self.setCellWidget(row, 0, goto_button)

        goto_list = QtWidgets.QComboBox()
        goto_list.setEnabled(False)
        # goto_list.clicked.connect(lambda _row=row: self.goto(_row))
        self.setCellWidget(row, 1, goto_list)

    def addParam(self, row, name, ui_config, value):
        self.dataHasChanged.disable()
        column = len(self.objects[row][1])
        if column >= self.columnCount() / 2:
            self.setColumnCount(column*2+2)
            self.setHorizontalHeaderItem(column*2, QtWidgets.QTableWidgetItem('', DISPLAY))
            self.setHorizontalHeaderItem(column*2+1, QtWidgets.QTableWidgetItem('', EDIT))
        self.setItem(row, column * 2, QtWidgets.QTableWidgetItem(name.replace('_', ' ').title(), DISPLAY))
        self.item(row, column * 2).setTextAlignment(QtCore.Qt.AlignRight)

        edit_item = QtWidgets.QTableWidgetItem(str(value), EDIT)
        if not ui_config.get('editable', True):
            edit_item.setFlags(QtCore.Qt.NoItemFlags)
        edit_item.setData(QtCore.Qt.UserRole, ui_config)
        edit_item.setData(QtCore.Qt.EditRole, value)
        self.setItem(row, column * 2 + 1, edit_item)

        self.objects[row][1].append(name)
        self.dataHasChanged.enable()

    def addGoto(self, row, name, ui_config, value):
        goto_list = self.cellWidget(row, 1)
        goto_button = self.cellWidget(row, 0)
        if goto_button and goto_list:
            goto_list.addItem(name, value)
            goto_list.setEnabled(True)
            goto_button.setEnabled(True)

    def goto(self, row):
        from session import KawaSession

        goto_list = self.cellWidget(row, 1)
        if goto_list:
            oid = goto_list.itemData(goto_list.currentIndex())
            new_content = KawaSession._get_content(self._session, oid)
            self.update_contents(new_content)
            self.goto_triggered(oid)

    def update_contents(self, results):
        import re

        i = 0
        self.objects = []
        self.clear()
        self.setRowCount(0)
        self.setColumnCount(2)
        self.dataHasChanged.disable()
        for search_oid, content in results.iteritems():
            name_pattern = re.compile(search_oid.replace('*', '(\w+)'))
            sorted_content = sorted(content.iteritems(), key=lambda x: self._session.cmds.Flow.split_oid(x[0])[-1])

            for object_oid, params in sorted_content:
                groups = name_pattern.match(object_oid).groups()
                if groups:
                    if not search_oid.endswith('*'):
                        groups = list(groups) + [object_oid.split('/')[-1]]
                    name = '->'.join(groups)
                else:
                    name = object_oid
                self.setObject(i, object_oid, name)
                for (name, ui_config, child_oid, value) in params:
                    if ui_config.get('editor_type') != 'goto':
                        try:
                            ui_config['choices'] = self._session.cmds.Flow.get_value_choices(child_oid)
                        except AttributeError:
                            pass
                        self.addParam(i, name, ui_config, value)
                    else:
                        self.addGoto(i, name, ui_config, child_oid)
                i = i + 1
        self.dataHasChanged.enable()

    def keyReleaseEvent(self, event):
        if event.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up, QtCore.Qt.Key_Tab, QtCore.Qt.Key_Backtab):
            if not self.currentIndex().isValid():
                return
            row, column = self.currentRow(), self.currentColumn()
            if self.item_delegate.current_editor:
                self.item_delegate.store_changes()
                self.commitData(self.item_delegate.current_editor)

            if event.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up):
                    row_incr = (1 if event.key() == QtCore.Qt.Key_Down else -1)
                    column_incr = 0
                    if not bool(event.modifiers() & QtCore.Qt.ShiftModifier):
                        self.clearSelection()
            else:
                    row_incr = 0
                    column_incr = (1 if event.key() == QtCore.Qt.Key_Tab else -1)
                    self.clearSelection()

            self.selectionModel().select(self.model().createIndex(row + row_incr, column + column_incr),
                                         QtCore.QItemSelectionModel.SelectCurrent)
            column = column + column_incr
            row = row + row_incr
            item = self.item(row, column)
            while self.is_valid_index(row, column) and (not item or item.type() != EDIT or item.flags() == QtCore.Qt.NoItemFlags):
                column = column + column_incr
                row = row + row_incr
                item = self.item(row, column)
            if self.is_valid_index(row, column):
                self.setCurrentItem(item)
            else:
                self.setCurrentItem(None)

        else:
            super(KawaTable, self).keyReleaseEvent(event)

    def is_valid_index(self, row, column):
        if row < 0 or column < 0:
            return False
        row = row + column / self.columnCount()
        return row < self.rowCount()

    def keyPressEvent(self, event):
        pass

    def refresh(self, oid):
        from session import KawaSession

        for row, object in enumerate(self.objects):
            object_oid = object[0]
            if oid.startswith(object_oid):
                content = KawaSession._get_content(self._session, object_oid)
                object[1] = ['goto']
                params = content[object_oid]
                for (name, ui_config, child_oid, value) in params:
                    if ui_config.get('editor_type') != 'goto':
                        self.addParam(row, name, ui_config, value)
                    else:
                        self.addGoto(row, name, ui_config, child_oid)


class KawaWindow(QtWidgets.QMainWindow):

    def __init__(self, session, parent=None):
        super(KawaWindow, self).__init__(parent)
        self._session = session
        self._oids = ''

        self.setWindowTitle(session.session_name())
        self._main_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(self._main_widget)

        self.search_bar = KawaSearchBar(self, session)
        self.table = KawaTable(session)
        self.reset_button = QtWidgets.QPushButton('Reset')
        self.apply_button = QtWidgets.QPushButton('Apply')

        self._main_widget.setLayout(QtWidgets.QVBoxLayout())
        self._main_widget.layout().addWidget(self.search_bar)
        self._main_widget.layout().addWidget(self.table)
        self._main_widget.layout().addWidget(self.reset_button)
        self._main_widget.layout().addWidget(self.apply_button)

        self.resize(1000, 1000)
        center = QtWidgets.QApplication.instance().desktop().screen().screenGeometry(self).center() - self.rect().center()
        self.move(center)

        self.search_bar.result_changed.connect(self.update_contents)
        self.table.goto_triggered.connect(self.update_current_oid)
        self.table.dataHasChanged.connect(self.store_changes)
        self.reset_button.clicked.connect(self.reset)
        self.apply_button.clicked.connect(self.apply)

        self.changes = {}

    def resizeEvent(self, event):
        super(KawaWindow, self).resizeEvent(event)
        self._main_widget.resize(self.size())

    def focusInEvent(self, event):
        self.search_bar.search_field.setFocus(QtCore.Qt.TabFocusReason)

    def showEvent(self, event):
        self.search_bar.search_field.setFocus(QtCore.Qt.TabFocusReason)

    def update_current_oid(self, oid):
        self._oids = oid
        self.search_bar.search_field.setText(oid)
        self.setWindowTitle(oid)

    def update_contents(self, content):
        self._oids = self.search_bar.search_field.text()
        self.setWindowTitle(self.search_bar.search_field.text())
        self.table.update_contents(content)

    def store_changes(self, topLeft, bottomRight):
        for i in range(topLeft.row(), bottomRight.row()+1):
            for j in range(topLeft.column(), bottomRight.column()+1):
                item = self.table.item(i, j)
                self.changes[self.table.oid_from_item(item)] = item.data(QtCore.Qt.EditRole)

    def refresh(self, oid):
        """
        refresh a specific object specified by oid
        """
        self.table.refresh(oid)

    def reset(self):
        self.changes = {}
        self.set_oids(self._oids)

    def apply(self):
        for oid, value in self.changes.iteritems():
            self._session.cmds.Flow.set_value(oid, value)
        self.changes = {}

    def set_oids(self, oids):
        from session import KawaSession

        oids = oids.strip()
        self.update_current_oid(oids)
        self.update_contents(KawaSession._resolve_content(self._session, oids))

    def disable_search_bar(self, disabled):
        self.search_bar.setDisabled(disabled)
