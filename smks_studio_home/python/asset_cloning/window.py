from threading import Lock

from qtpy import QtWidgets, QtGui, QtCore

from file_tree import FileTree
from file import SyncData
from text_view import FinderView


class _UserData(QtGui.QTextBlockUserData):

    def __init__(self, search_item=None):
        super(_UserData, self).__init__()
        self.search_items = []
        if search_item:
            self.search_items.append(search_item)

    def append(self, search_item):
        self.search_items.append(search_item)


class Window(QtWidgets.QMainWindow):

    def __init__(self):
        super(Window, self).__init__()
        self.data = SyncData()
        self.current_file = None
        self.current_replace_item = None
        self.updated_blocks = set()

        central_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(central_widget)
        central_widget.setLayout(QtWidgets.QVBoxLayout())

        self.find_button = QtWidgets.QPushButton("Find")
        self.validate_button = QtWidgets.QPushButton("Validate")
        self.invalidate_button = QtWidgets.QPushButton("Invalidate")
        self.loop_back = QtWidgets.QCheckBox("Loop")
        self.dialog_buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        self.buttons = QtWidgets.QWidget(central_widget)
        self.buttons.setLayout(QtWidgets.QHBoxLayout())
        self.buttons.layout().addWidget(self.find_button)
        self.buttons.layout().addWidget(self.validate_button)
        self.buttons.layout().addWidget(self.invalidate_button)
        self.buttons.layout().addWidget(self.loop_back)
        self.buttons.layout().addWidget(self.dialog_buttons, stretch=50)
        self.buttons.setMaximumSize(9999,50)

        self.main_widget = QtWidgets.QSplitter(central_widget)
        self.centralWidget().layout().addWidget(self.main_widget)
        self.centralWidget().layout().addWidget(self.buttons)

        # self.main_widget.setLayout(QtWidgets.QHBoxLayout())
        self.file_tree = FileTree(self.main_widget)
        self.main_widget.addWidget(self.file_tree)
        file_viewers = QtWidgets.QSplitter(self.main_widget)
        self.main_widget.addWidget(file_viewers)
        # file_viewers.setLayout(QtWidgets.QHBoxLayout())
        self.source_viewer = FinderView(file_viewers)
        self.destination_viewer = FinderView(self.source_viewer)
        arrow_lbl = QtWidgets.QLabel(file_viewers)
        arrow_lbl.setText(">")
        arrow_lbl.setMaximumSize(QtCore.QSize(20, 9999))
        arrow_lbl.setFont(QtGui.QFont("Helvetica [Cronyx]", 24, QtGui.QFont.Bold))
        file_viewers.addWidget(self.source_viewer)
        file_viewers.addWidget(arrow_lbl)
        file_viewers.addWidget(self.destination_viewer)
        self.file_tree.current_file_changed.connect(self._handle_selection)

        self.lock = Lock()

        self._text_views = (self.source_viewer, self.destination_viewer)
        for view in self._text_views:
            view.verticalScrollBar().valueChanged.connect(self.set_scroll)
        self.find_button.clicked.connect(self.find)
        self.invalidate_button.clicked.connect(self.invalidate)
        self.validate_button.clicked.connect(self.validate)

    def _handle_selection(self, current, _):
        if current != self.current_file:
            if self.current_file:
                self.current_file.stop_search_process()
                # self.current_file.remove_search_handler(self.update_result)
                self.source_viewer.document().clear()
            self.current_file = current
            self.update_source()

    def update_source(self):
        self.source_viewer.clear()
        self.destination_viewer.setPlainText('')
        if self.current_file:
            self.source_viewer.load_text(self.current_file.text())
            # self.current_file.add_search_handler(self.update_result)
            self.current_file.start_search_process(self.data.replacement)

    def _update_document_data(self, view, search_items):
        self.updated_blocks = set()
        document = view.document()
        cursor = QtGui.QTextCursor(document)
        block = document.begin()
        while block != document.end():
            block.setUserData((_UserData()))
            block = block.next()

        for item in search_items:
            if item.position < len(document.toPlainText()):
                cursor.setPosition(item.position)
                cursor.block().userData().append(item)
                self.updated_blocks.add(cursor.block().blockNumber())

    def _update_documents_data(self):
        self._update_document_data(self.source_viewer, self.current_file.search_items.values())
        self._update_document_data(self.destination_viewer, self.current_file.replace_items.values())

    def refresh_highlight(self):
        for block_id in self.updated_blocks:
            block = self.source_viewer.document().findBlockByNumber(block_id)
            self.source_viewer.highlighter.rehighlightBlock(block)
            block = self.destination_viewer.document().findBlockByNumber(block_id)
            self.destination_viewer.highlighter.rehighlightBlock(block)

    def ensure_destination_content(self):
        if self.current_file:
            if not len(self.destination_viewer.toPlainText()):
                self.destination_viewer.setPlainText(self.current_file.preview())
                self._update_documents_data()
                self.refresh_highlight()

    def find(self):
        if self.current_file:
            self.ensure_destination_content()
            self.updated_blocks = list()
            self.go_next_found()

    def go_next_found(self):
        if self.current_file:
            search_items = self.current_file.get_next_search_item(self.source_viewer.textCursor().position())
            if search_items:
                search_item, replace_item = search_items
                self.handle_search_item(search_item, replace_item)
            elif self.loop_back.isChecked():
                cursor = self.source_viewer.textCursor()
                cursor.setPosition(0)
                self.source_viewer.setTextCursor(cursor)
                self.loop_back.setChecked(False)
                self.go_next_found()
            else:
                self.loop_back.setChecked(True)

    def handle_search_item(self, search_item, replace_item=None):
        cursor = self.source_viewer.textCursor()
        cursor.setPosition(search_item.position)
        cursor.movePosition(QtGui.QTextCursor.Right, QtGui.QTextCursor.KeepAnchor, search_item.length)
        self.source_viewer.setTextCursor(cursor)
        if not replace_item:
            replace_item = search_item
        else:
            self.current_replace_item = replace_item
        cursor = self.destination_viewer.textCursor()
        cursor.setPosition(replace_item.position)
        self.destination_viewer.setTextCursor(cursor)

    def validate(self):
        if self.current_file:
            self.ensure_destination_content()
            if self.current_replace_item:
                self.current_replace_item.replace()
                block = self.destination_viewer.document().findBlock(self.current_replace_item.position)
                self.destination_viewer.highlighter.rehighlightBlock(block)
            self.go_next_found()

    def invalidate(self):
        if self.current_file:
            self.ensure_destination_content()
            if self.current_replace_item:
                self.current_replace_item.keep_old()
                block = self.destination_viewer.document().findBlock(self.current_replace_item.position)
                self.destination_viewer.highlighter.rehighlightBlock(block)
            self.go_next_found()

    def set_data(self, data):
        self.data = data
        self.file_tree.set_files(data.files)

    def set_scroll(self, value):
        for view in self._text_views:
            scroll = view.verticalScrollBar()
            scroll.valueChanged.disconnect(self.set_scroll)
            scroll.setValue(value)
            scroll.valueChanged.connect(self.set_scroll)
