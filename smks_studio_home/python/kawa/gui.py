from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app import resources

DISPLAY = 4
EDIT = 3


class Signal(object):
    def __init__(self):
        super(Signal, self).__init__()
        self.callbacks = []
        self._disabled = False

    def connect(self, func):
        self.callbacks.append(func)

    def disconnect(self, func):
        self.callbacks.remove(func)

    def disable(self):
        self._disabled = True

    def enable(self):
        self._disabled = False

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


class KawaStyledItemDelegate(QtWidgets.QStyledItemDelegate):

    def __init__(self, table_widget):
        super(KawaStyledItemDelegate, self).__init__(table_widget)
        self.old_delegate = table_widget.itemDelegate()
        table_widget.setItemDelegate(self)
        self.current_editor = None

    def createEditor(self, parent, option, index):
        item = self.parent().itemFromIndex(index)
        if item and item.type() == EDIT:
            widget = QtWidgets.QWidget(parent)
            widget.setLayout(QtWidgets.QHBoxLayout())
            alignment = index.model().data(index, QtCore.Qt.TextAlignmentRole) or option.displayAlignment
            widget.layout().setAlignment(alignment)
            widget.layout().setContentsMargins(0, 0, 0, 0)
            widget.layout().setSpacing(0)

            editor = index.model().data(index, QtCore.Qt.UserRole)
            if editor == 'bool':
                self.current_editor = QtWidgets.QCheckBox()
                self.current_editor.setMaximumWidth(30)
            else:
                self.current_editor = QtWidgets.QLineEdit()
            widget.layout().addWidget(self.current_editor)
            widget.focusInEvent = lambda event: self.current_editor.setFocus(QtCore.Qt.TabFocusReason)
            return widget
        return None

    def setEditorData(self, _editor, index):
        editor = _editor.layout().itemAt(0).widget()
        if isinstance(editor, QtWidgets.QLineEdit):
            editor.setText(str(index.model().data(index, QtCore.Qt.EditRole)))
        elif isinstance(editor, QtWidgets.QCheckBox):
            editor.setChecked(str(index.model().data(index, QtCore.Qt.EditRole)) == 'True')
        else:
            return super(KawaStyledItemDelegate, self).setModelData(editor, index)

    def setModelData(self, _editor, model, index):
        editor = _editor.layout().itemAt(0).widget()
        tree_widget = self.parent()
        indexes = tree_widget.selectedIndexes()
        value = None
        if isinstance(editor, QtWidgets.QLineEdit):
            value = editor.text()
        elif isinstance(editor, QtWidgets.QCheckBox):
            value = editor.isChecked()
        if value is not None and str(value) != str(model.data(index, QtCore.Qt.EditRole)):
            for selected_index in indexes:
                item = self.parent().itemFromIndex(selected_index)
                if item and item.type() == EDIT:
                    model.setData(selected_index,  value, QtCore.Qt.EditRole)
        else:
            super(KawaStyledItemDelegate, self).setModelData(editor, model, index)
        self.current_editor = None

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
            margins = tree_widget.contentsMargins()
            if item.type() == EDIT:

                editor = index.model().data(index, QtCore.Qt.UserRole)
                if editor == 'bool':
                    item_option.state = item_option.state | ((str(value) == 'True') and QtWidgets.QStyle.State_On)
                    button_option = QtWidgets.QStyleOptionButton()
                    button_option.state = item_option.state
                    button_option.rect = item_option.rect
                    if bool(option.state & QtWidgets.QStyle.State_Selected):
                        style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
                    style.drawControl(QtWidgets.QStyle.CE_CheckBox, button_option, painter, tree_widget)
                    return
                else:
                    style.drawPrimitive(QtWidgets.QStyle.PE_PanelItemViewItem, item_option, painter, tree_widget)
                    style.drawPrimitive(QtWidgets.QStyle.PE_FrameLineEdit, item_option, painter, tree_widget)
            text_rect = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, item_option, tree_widget)
            text_rect = text_rect.adjusted(margins.left()+2, margins.top(), -margins.right()-2, -margins.bottom())
            style.drawItemText(painter, text_rect, alignment, option.palette,
                               bool(item_option.state & QtWidgets.QStyle.State_Enabled), str(value))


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


class KawaTable(QtWidgets.QTableWidget):

    def __init__(self, session, parent=None):
        super(KawaTable, self).__init__(parent)
        self._session = session
        self.setStyleSheet("QTableView{background: transparent;}\n"
                           "QTableView:item{background: palette(base);}\n"
                           "QTableView:item:disabled{background: palette(alternate);}\n"
                           "QTableView:item:selected{background: palette(highlight);}\n")
        self.setShowGrid(False)
        self.setEditTriggers(QtWidgets.QAbstractItemView.CurrentChanged)
        self.item_delegate = KawaStyledItemDelegate(self)
        self.setHorizontalHeader(KawaHorizontalHeader(self))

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

    def setObject(self, row, name):
        if row >= self.rowCount():
            self.setRowCount(row+1)
            self.objects = self.objects + [['', ['goto']]]
        self.setVerticalHeaderItem(row, QtWidgets.QTableWidgetItem(name))
        self.objects[row] = [name, ['goto']]
        for column in range(self.columnCount()):
            self.setItem(row, column, None)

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
        edit_item.setData(QtCore.Qt.UserRole, ui_config.get('editor_type'))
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

    def update_contents(self, content):
        i = 0
        self.objects = []
        self.clear()
        self.setRowCount(0)
        self.setColumnCount(2)
        for object_name, params in content.iteritems():
            self.setObject(i, object_name)
            for (name, ui_config, child_oid, value) in params:
                if ui_config.get('editor_type') != 'goto':
                    self.addParam(i, name, ui_config, value)
                else:
                    self.addGoto(i, name, ui_config, child_oid)
            i = i + 1

    def keyReleaseEvent(self, event):
        if event.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up, QtCore.Qt.Key_Tab, QtCore.Qt.Key_Backtab):
            if not self.currentIndex().isValid():
                return
            row, column = self.currentRow(), self.currentColumn()
            if self.item_delegate.current_editor:
                self.closeEditor(self.item_delegate.current_editor, QtWidgets.QAbstractItemDelegate.NoHint)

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

    def __init__(self, session):
        super(KawaWindow, self).__init__()
        self._session = session

        self.setWindowTitle(session.session_name())
        self._main_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(self._main_widget)

        self.search_bar = KawaSearchBar(self, session)
        self.table = KawaTable(session)
        self.apply_button = QtWidgets.QPushButton('Apply')

        self._main_widget.setLayout(QtWidgets.QVBoxLayout())
        self._main_widget.layout().addWidget(self.search_bar)
        self._main_widget.layout().addWidget(self.table)
        self._main_widget.layout().addWidget(self.apply_button)

        self.resize(1000, 1000)
        center = QtWidgets.QApplication.instance().desktop().screen().screenGeometry(self).center() - self.rect().center()
        self.move(center)

        self.search_bar.result_changed.connect(self.update_contents)
        self.table.goto_triggered.connect(self.update_current_oid)
        self.table.dataHasChanged.connect(self.store_changes)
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
        self.search_bar.search_field.setText(oid)
        self.setWindowTitle(oid)

    def update_contents(self, content):
        self.setWindowTitle(self.search_bar.search_field.text())
        self.table.update_contents(content)

    def store_changes(self, topLeft, bottomRight):
        for i in range(topLeft.row(), bottomRight.row()+1):
            for j in range(topLeft.column(), bottomRight.column()+1):
                item = self.table.item(i, j)
                self.changes[self.table.oid_from_item(item)] = item.data(QtCore.Qt.EditRole)

    def refresh(self, oid):
        self.table.refresh(oid)

    def apply(self):
        for oid, value in self.changes.iteritems():
            self._session.cmds.Flow.set_value(oid, value)
        self.changes = {}

    def set_oids(self, oids):
        from session import KawaSession

        self.update_current_oid(oids)
        self.update_contents(KawaSession._resolve_content(self._session, oids))
