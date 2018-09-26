from qtpy import QtWidgets, QtCore

class ReplacementTableView(QtWidgets.QTableWidget):

    class AddReplacementRequest(object):

        def __init__(self, parent):
            self.parent = parent
            self.callbacks = []

        def connect(self, callback):
            self.callbacks.append(callback)

        def __call__(self):
            for callback in self.callbacks:
                callback()

    def __init__(self, parent):
        super(ReplacementTableView, self).__init__(parent)
        self.setColumnCount(2)
        self.setRowCount(0)
        self.setHorizontalHeaderLabels(("Wildcard", "Replacing"))
        self.edit_callback = []
        self.horizontalHeader().setStretchLastSection(True)
        self.itemChanged.connect(self._edit_handle)
        # self.customContextMenuRequested.connect(self.openContextMenu)
        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        # self.menu_popup = QtWidgets.QMenu(self)
        self.add_action = QtWidgets.QAction("Add Replacement", self)
        self.add_action.triggered.connect(self._add_replacement)
        self.addAction(self.add_action)
        self.add_replacement_request = ReplacementTableView.AddReplacementRequest(self)

    def add_replacement(self, wildcard, replacing, edit_callback=None):
        self.blockSignals(True)
        wildcard_item = QtWidgets.QTableWidgetItem(wildcard)
        replacing_item = QtWidgets.QTableWidgetItem(replacing)
        row = self.rowCount()
        self.setRowCount(row+1)
        self.setItem(row, 0, wildcard_item)
        self.setItem(row, 1, replacing_item)
        self.edit_callback.append(edit_callback)
        self.blockSignals(False)
        return wildcard_item, replacing_item

    def _add_replacement(self):
        self.add_replacement_request()

    def _edit_handle(self, item):
        try:
            if self.edit_callback[item.row()]:
                self.edit_callback[item.row()](self.item(item.row(), 0).text(), self.item(item.row(), 1).text())
        except IndexError:
            pass

    # def openContextMenu(self, point):
    #     position = self.mapToGlobal(point)
    #     self.menu_popup.popup(position)

    def resizeEvent(self, event):
        self.resizeColumnToContents(0)
        super(ReplacementTableView, self).resizeEvent(event)