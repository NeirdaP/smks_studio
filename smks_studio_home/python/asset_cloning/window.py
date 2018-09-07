from qtpy import QtWidgets, QtGui, QtCore

from file_tree import FileTree
from file import SyncData
from text_view import FinderView, ReplacerView


class Window(QtWidgets.QMainWindow):

    def __init__(self):
        super(Window, self).__init__()
        self.data = SyncData()

        central_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(central_widget)
        central_widget.setLayout(QtWidgets.QVBoxLayout())

        self.buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        self.main_widget = QtWidgets.QSplitter(self)
        self.centralWidget().layout().addWidget(self.main_widget)
        self.centralWidget().layout().addWidget(self.buttons)

        # self.main_widget.setLayout(QtWidgets.QHBoxLayout())
        self.file_tree = FileTree(self.main_widget)
        self.main_widget.addWidget(self.file_tree)
        file_viewers = QtWidgets.QSplitter(self.main_widget)
        self.main_widget.addWidget(file_viewers)
        # file_viewers.setLayout(QtWidgets.QHBoxLayout())
        self.source_viewer = FinderView(file_viewers)
        self.destination_viewer = ReplacerView(self.source_viewer, file_viewers)
        arrow_lbl = QtWidgets.QLabel(file_viewers)
        arrow_lbl.setText(">")
        arrow_lbl.setMaximumSize(QtCore.QSize(20, 9999))
        arrow_lbl.setFont(QtGui.QFont("Helvetica [Cronyx]", 24, QtGui.QFont.Bold))
        file_viewers.addWidget(self.source_viewer)
        file_viewers.addWidget(arrow_lbl)
        file_viewers.addWidget(self.destination_viewer)
        self.file_tree.current_file_changed.connect(self._handle_selection)

        self._text_views = (self.source_viewer, self.destination_viewer)
        for view in self._text_views:
            view.verticalScrollBar().valueChanged.connect(self.set_scroll)

    def _handle_selection(self, current, _):
        if current:
            self.source_viewer.setPlainText(current.read())
            self.destination_viewer.setPlainText(current.read())

    def set_data(self, data):
        self.data = data
        self.file_tree.set_files(data.files)
        for expression, replace in data.replacement.iteritems():
            self.source_viewer.add_highlight(expression)
            self.destination_viewer.add_replacement(expression, replace)

    def set_scroll(self, value):
        for view in self._text_views:
            scroll = view.verticalScrollBar()
            scroll.blockSignals(True)
            scroll.setValue(value)
            view.viewport().update()
            scroll.blockSignals(False)
