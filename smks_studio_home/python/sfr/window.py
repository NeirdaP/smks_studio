import os, time

from qtpy import QtWidgets, QtGui, QtCore

from .file_tree_view import FileTreeWidget
from .replacement_table_view import ReplacementTableView
from .descriptor import Descriptor
from .text_view import FinderView


class _SearchItemsData(QtGui.QTextBlockUserData):
    """
    Give to Highlighter the position and length of found text
    """

    def __init__(self, *args):
        super(_SearchItemsData, self).__init__()
        self.search_items = []
        for arg in args:
            self.append(arg)

    def append(self, search_item):
        self.search_items.append(search_item)


class MessageBox(QtWidgets.QDialog):

    def __init__(self, icon, title, text, buttons, parent):
        super(MessageBox, self).__init__(parent)
        self.setWindowTitle(title)
        self._message_box = QtWidgets.QMessageBox(icon, title, text, buttons, None)
        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self.main_layout)

        self.content_layout = QtWidgets.QHBoxLayout(self)
        self.icon_lbl = QtWidgets.QLabel()
        self.message_lbl = QtWidgets.QLabel()
        self.content_layout.addWidget(self.icon_lbl, stretch=20)
        self.content_layout.addWidget(self.message_lbl, stretch=80)

        self.detail = QtWidgets.QTextEdit(self)
        self.detail.setReadOnly(True)
        self.detail.hide()

        self.buttons_layout = QtWidgets.QHBoxLayout(self)

        self.main_layout.addLayout(self.content_layout)
        self.main_layout.addWidget(self.detail)
        self.main_layout.addStretch()
        self.main_layout.addLayout(self.buttons_layout)

        self.setStandardButtons(buttons)
        self.setText(text)

        self._message_box.accepted.connect(self.accept)
        self._message_box.rejected.connect(self.reject)

    def setIcon(self, message_box_icon):
        self._message_box.setIcon(message_box_icon)
        self.icon_lbl.setPixmap(self._message_box.iconPixmap())

    def setText(self, message):
        self.message_lbl.setText(message)

    def setDetailedText(self, text):
        self.detail.setText(text)
        self.detail.setVisible(len(text) > 0)

    def showEvent(self, event):
        super(MessageBox, self).showEvent(event)
        self.raise_()

    def exec_(self):
        self.setResult(self.Rejected)
        return super(MessageBox, self).exec_()

    def setStandardButtons(self, buttons):
        self._message_box.setStandardButtons(buttons)
        while self.buttons_layout.takeAt(0):
            pass

        for _btn in self._message_box.buttons():
            btn = QtWidgets.QPushButton(_btn.text())
            self.buttons_layout.addWidget(btn)
            role = self._message_box.buttonRole(_btn)
            if role == self._message_box.AcceptRole:
                btn.clicked.connect(self.accept)
            if role == self._message_box.RejectRole:
                btn.clicked.connect(self.reject)


class Window(QtWidgets.QMainWindow):

    def __init__(self):
        super(Window, self).__init__()

        self.data = Descriptor()
        self.file_nodes = []
        self.replacement = []

        self.current_source_node = None
        self.current_search_item = None
        self.updated_blocks = set()  # allow highlight only where it's needed

        self.find_button = QtWidgets.QPushButton("Find")
        self.validate_button = QtWidgets.QPushButton("Take New")
        self.invalidate_button = QtWidgets.QPushButton("Keep Old")
        self.validate_all_button = QtWidgets.QPushButton("Take All New")
        self.invalidate_all_button = QtWidgets.QPushButton("Keep All Old")
        self.loop_back = QtWidgets.QCheckBox("Loop")
        self.only_unresolved = QtWidgets.QCheckBox("Only Unresolved")
        self.dialog_buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        self.show_help_btn = QtWidgets.QPushButton("Show more...")

        central_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(central_widget)
        central_widget.setLayout(QtWidgets.QVBoxLayout())

        self.action_help_txt = self.help_text()

        self.main_widget = QtWidgets.QSplitter(central_widget)
        self.replacement_widget = ReplacementTableView(central_widget)

        self.source_tree = FileTreeWidget()
        source_tree_box = self.make_named_box(self.main_widget, self.source_tree, "Sources")

        self.destination_tree = FileTreeWidget()
        destination_tree_box = self.make_named_box(self.main_widget, self.destination_tree, "Destinations")

        self.source_viewer = FinderView()
        self.destination_viewer = FinderView(self.source_viewer)
        self.destination_viewer.highlighter.disable_native_highlight = True
        self.destination_viewer.setPlainText("Run \"Find\" to load the destination file content")
        self.destination_filled = False

        file_viewers = self.setup_file_viewers(self.main_widget)

        self.main_widget.addWidget(source_tree_box)
        self.main_widget.addWidget(file_viewers)
        self.main_widget.addWidget(destination_tree_box)

        self.main_widget.setStretchFactor(0, 30)
        self.main_widget.setStretchFactor(1, 40)
        self.main_widget.setStretchFactor(2, 30)

        self.source_tree.current_file_changed.connect(self._handle_source_selection)
        self.destination_tree.current_file_changed.connect(self._handle_destination_selection)

        self.replacement_widget.add_replacement_request.connect(self.handle_add_replacement_request)

        self.progress_bar = QtWidgets.QProgressDialog("Process...", "Abort", 0, 100, self)
        self.progress_bar.setWindowModality(QtCore.Qt.WindowModal)
        self.progress_bar.setValue(100)
        self.progress_bar.hide()

        self.message_box = QtWidgets.QMessageBox(self)
        self.message_box.setStandardButtons(QtWidgets.QMessageBox.NoButton)
        self.message_box.setWindowTitle("Status")

        self._text_views = (self.source_viewer, self.destination_viewer)
        for view in self._text_views:
            view.verticalScrollBar().valueChanged.connect(self.set_scroll)

        helper = self.setup_help(central_widget)
        buttons = self.setup_buttons(central_widget)
        self.centralWidget().layout().addWidget(helper, stretch=10)
        self.centralWidget().layout().addWidget(self.main_widget, stretch=65)
        self.centralWidget().layout().addWidget(self.replacement_widget, stretch=15)
        self.centralWidget().layout().addWidget(buttons, stretch=10)

    def make_named_box(self, parent_widget, widget, name):
        box = QtWidgets.QWidget(parent_widget)
        box.setLayout(QtWidgets.QVBoxLayout())
        box.layout().setContentsMargins(2, 0, 2, 0)
        lbl = QtWidgets.QLabel(name, box)
        lbl.setMaximumSize(QtCore.QSize(500, 30))
        box.layout().addWidget(lbl)
        box.layout().addWidget(widget)
        return box

    def setup_buttons(self, parent_widget):

        buttons = QtWidgets.QWidget(parent_widget)
        buttons.setLayout(QtWidgets.QHBoxLayout())
        buttons.layout().addWidget(self.find_button)
        buttons.layout().addWidget(self.validate_button)
        buttons.layout().addWidget(self.invalidate_button)
        buttons.layout().addWidget(self.validate_all_button)
        buttons.layout().addWidget(self.invalidate_all_button)
        buttons.layout().addWidget(self.loop_back)
        buttons.layout().addWidget(self.only_unresolved)
        buttons.layout().addStretch()
        buttons.layout().addWidget(self.dialog_buttons)
        buttons.setMaximumSize(9999, 45)

        for button in buttons.children():
            if isinstance(button, QtWidgets.QPushButton):
                button.setMinimumSize(90,10)

        self.dialog_buttons.accepted.connect(self._handle_accept)
        self.dialog_buttons.rejected.connect(self._handle_reject)
        self.find_button.clicked.connect(self.find)
        self.invalidate_button.clicked.connect(self.invalidate)
        self.validate_button.clicked.connect(self.validate)
        self.invalidate_all_button.clicked.connect(self.invalidate_all)
        self.validate_all_button.clicked.connect(self.validate_all)
        self.show_help_btn.clicked.connect(self.show_help)

        return buttons

    def help_text(self):
        return """
        <h4>Actions</h4><ul>
        <li><b>Find</b>: Highlight all text which should be replaced and display the new content</li>
        <li><b>Take New</b>: The current text will be replaced by the corresponding new content,
            only the new text will be highlighted indicating that a replacement will be processed
            at this location</li>
        <li><b>Keep Old</b>: The current text will be saved,
            only the current text will be highlighted indicating that the replacement will be avoided
            at this location</li>
        <li><b>Take All New/Keep All Old</b>: Process the action for whole text of each files.
            Be careful when doing this.</li>
        <li><b>Loop</b>: If checked the \"Find\" action will go back to the first file after the last
            found text.</li>
        <li><b>Only Resolved</b>: If checked the \"Find\" action will search text only where you didn't
            take a decision about whether we should keep the current text or replace it.</li>
        <li><b>Save</b>: Save the result of replacements, by default it replace all unresolved replacement
        </ul>
        """

    def setup_help(self, parent_widget):
        helper = QtWidgets.QWidget(parent_widget)
        helper.setLayout(QtWidgets.QVBoxLayout())
        help_lbl1 = QtWidgets.QLabel(helper)
        help_lbl1.setText("<h4>SFR (Supa Find n Replace)</h4>"
                          "<p>This application is used to replace the content of a set of files."
                          " It will replace text corresponding to given expressions/rules (called \"Wildcard\") and save the new contents into"
                          " new files displayed in the \"Destinations\" tree</p>")
        help_lbl1.setWordWrap(True)
        font = help_lbl1.font()
        font.setPointSize(10)
        help_lbl1.setFont(font)
        helper.layout().addWidget(help_lbl1)
        helper.layout().addWidget(self.show_help_btn)
        return helper

    def show_help(self):
        QtWidgets.QMessageBox.information(
            self, "Help",
            self.action_help_txt
        )

    def setup_file_viewers(self, parent_widget):
        file_viewers = QtWidgets.QSplitter(parent_widget)
        arrow_lbl = QtWidgets.QLabel(file_viewers)
        arrow_lbl.setText(">")
        arrow_lbl.setMaximumSize(QtCore.QSize(20, 9999))
        arrow_lbl.setFont(QtGui.QFont("Helvetica [Cronyx]", 24, QtGui.QFont.Bold))
        file_viewers.addWidget(self.source_viewer)
        file_viewers.addWidget(arrow_lbl)
        file_viewers.addWidget(self.destination_viewer)
        return file_viewers

    def process_cloning(self):
        import time
        import shutil

        i = 0
        self.progress_bar.setLabelText("Cloning...")
        for source, destination in self.file_nodes:
            if self.set_progress(i / float(len(self.file_nodes))):
                return False
            if not source.skipped() and not destination.skipped() and source.finder:
                try:
                    os.makedirs(os.path.dirname(destination.path))
                except OSError:
                    pass
                try:
                    with open(destination.path, 'w') as fs:
                        result = source.finder.result()
                        if result:
                            fs.write(result)
                        else:
                            fs.close()
                            raise RuntimeError("Cannot process replacement in %r" % source.path)
                except (UnicodeError, OSError) as e:
                    print(str(e))
                    try:
                        print("Copy without replacement")
                        shutil.copyfile(source.path, destination.path)
                    except Exception as e:
                        print(str(e))
                except Exception as e:
                    print(str(e))
            time.sleep(0.3)  # let the time to abort if wanted
            i = i + 1
        self.progress_bar.setLabelText("Saving Files...")
        self.set_progress(0.99)
        QtWidgets.QMessageBox.information(self, "Success", "Success !")
        return True

    def set_progress(self, progress):
        if self.progress_bar.isHidden():
            self.progress_bar.show()
        self.progress_bar.setValue(progress*100)
        if self.progress_bar.wasCanceled():
            self.progress_bar.reset()
            return True
        if progress < 0.01 or progress > 1:
            self.progress_bar.hide()
        return False

    def _handle_accept(self):
        unresolved = False
        for source_node, _ in self.file_nodes:
            finder = source_node.finder
            if not source_node.skipped() and not _.skipped() and finder:
                if not finder.processed():
                    finder.search(self.set_progress)
                if finder.unresolved_items():
                    unresolved = True
                    break
        if unresolved:
            button = QtWidgets.QMessageBox.warning(self, "Unresolved",
                                                   "There is unresolved replacements. "
                                                   "If you save now, <b>all these replacements will be processed</b>.<br/>\n"
                                                   "Are you sure to clone files now ?",
                                                   QtWidgets.QMessageBox.Cancel | QtWidgets.QMessageBox.Save)
            if button == QtWidgets.QMessageBox.Cancel:
                self.select_unresolved()
                return
        msg_box = MessageBox(QtWidgets.QMessageBox.Question, "Save", "Please confirm cloning",
                             QtWidgets.QMessageBox.Cancel | QtWidgets.QMessageBox.Save, self)
        file_list = 'Details:\n - '.join([''] + ["%s -> %s" % (source.path, destination.path)
                                         for source, destination in self.file_nodes if not source.skipped()])
        msg_box.setDetailedText(file_list)
        msg_box.resize(400, 300)
        button = msg_box.exec_()
        if not button or button == QtWidgets.QMessageBox.Rejected:
            return
        if self.process_cloning():
            QtWidgets.QApplication.instance().exit(0)
            return

    def _handle_reject(self):
        QtWidgets.QApplication.instance().exit(1)

    def _handle_source_selection(self, current, _):
        if current is not self.current_source_node:
            if self.current_source_node and self.current_source_node.finder:
                self.current_source_node.finder.stop_search_process()
                self.source_viewer.document().clear()
            self.current_source_node = current
            self.update_source()
        self.destination_tree.current_file_changed.block = True
        self.destination_tree.select_file(self.data.get_destination_for_source(current.path if current else ''))
        self.destination_tree.current_file_changed.block = False

    def _handle_destination_selection(self, current, _):
        if current:
            current_source = self.data.get_source_for_destination(current.path)
            self.source_tree.select_file(current_source)

    def update_source(self):
        self.source_viewer.document().clear()
        self.destination_viewer.clear()
        self.destination_viewer.setPlainText("Run \"Find\" to load the destination file content")
        self.destination_filled = False
        if self.current_source_node:
            self.source_viewer.highlighter.disable = len(self.current_source_node.text())> 50000
            self.source_viewer.load_text(self.current_source_node.text())
            if self.current_source_node.finder and not self.current_source_node.finder.processed():
                self.current_source_node.finder.start_search_process()

    def _update_document_data(self, view, search_items):
        document = view.document()
        cursor = QtGui.QTextCursor(document)

        last_block = document.end().previous()
        end = last_block.position() + last_block.length()
        for item in search_items:
            if item.position < end:
                cursor.setPosition(item.position)
                if cursor.block().userData():
                    cursor.block().userData().append(item)
                else:
                    cursor.block().setUserData(_SearchItemsData(item))
                self.updated_blocks.add(cursor.block().blockNumber())

    def _update_documents_data(self):
        self.updated_blocks = set()
        self._update_document_data(self.source_viewer, self.current_source_node.finder.search_items.values())
        self._update_document_data(self.destination_viewer, self.current_source_node.finder.replace_items.values())

    def refresh_highlight(self):
        for block_id in self.updated_blocks:
            block = self.source_viewer.document().findBlockByNumber(block_id)
            self.source_viewer.highlighter.rehighlightBlock(block)
            block = self.destination_viewer.document().findBlockByNumber(block_id)
            self.destination_viewer.highlighter.rehighlightBlock(block)

    def ensure_destination_content(self):
        if self.current_source_node:
            if not self.destination_filled:
                if self.current_source_node.finder:
                    if not self.current_source_node.finder.processed():
                        self.progress_bar.setLabelText("Process %r ..." % self.current_source_node.name)
                        self.current_source_node.finder.search(self.set_progress)
                    self.progress_bar.setLabelText("Load result...")
                    self.set_progress(0)
                    self.destination_viewer.setPlainText(self.current_source_node.finder.preview())
                    self.destination_filled = True
                    self.set_progress(0.3)
                    self.source_viewer.ensure_loaded()
                    self.set_progress(0.6)
                    self._update_documents_data()
                    self.set_progress(0.9)
                    self.refresh_highlight()
                    self.set_progress(1)
                else:
                    self.destination_viewer.clear()
                    self.destination_viewer.setPlainText("Run \"Find\" to load the destination file content")
                    self.destination_filled = False

    def find(self):
        self.updated_blocks = set()
        self.go_next_found(self.only_unresolved.isChecked())

    def go_next_found(self, only_unresolved=False, see_result=True):
        self.current_search_item = None
        if self.current_source_node and self.current_source_node.finder:
            self.progress_bar.setLabelText("Process %r ..." % self.current_source_node.name)
            search_items = self.current_source_node.finder.get_next_search_item(self.source_viewer.textCursor().position(),
                                                                                only_unresolved, set_progress=self.set_progress)
            if search_items:
                search_item, replace_item = search_items
                self.handle_search_item(search_item, replace_item, see_result)
            elif self.loop_back.isChecked():
                cursor = self.source_viewer.textCursor()
                cursor.setPosition(0)
                self.source_viewer.setTextCursor(cursor)
                self.go_next_found(only_unresolved, see_result)
            else:
                self.select_next_file()
                if self.current_source_node:
                    self.go_next_found(only_unresolved, see_result)
        else:
            self.select_next_file()
            if self.current_source_node:
                self.go_next_found(only_unresolved, see_result)

    def select_next_file(self):
        if not self.current_source_node and self.file_nodes:
            iterator = iter(self.source_tree.root)
        else:
            iterator = iter(self.current_source_node)
        next_node = next(iterator)
        while next_node:
            if not next_node.skipped() and next_node.is_processable():
                self.source_tree.select_file(next_node.path)
                return
            next_node = next(iterator)
        self.source_tree.select_file(self.source_tree.root.path)

    def select_unresolved(self):
        for file_node, _ in self.file_nodes:
            if not file_node.skipped() and file_node.finder:
                if not file_node.finder.processed():
                    file_node.finder.search(self.set_progress)
                unresolved = file_node.finder.unresolved_items()
                if unresolved:
                    search_item = file_node.finder.get_search_item(unresolved[0])
                    self.source_tree.select_file(file_node.path)
                    cursor = self.source_viewer.textCursor()
                    cursor.setPosition(search_item.position-1)
                    self.source_viewer.setTextCursor(cursor)
                    self.find()
                    return

    def handle_search_item(self, search_item, replace_item=None, see_result=True):
        cursor = self.source_viewer.textCursor()
        cursor.setPosition(search_item.position)
        cursor.movePosition(QtGui.QTextCursor.Right, QtGui.QTextCursor.KeepAnchor, search_item.length)
        self.source_viewer.setTextCursor(cursor)
        if not replace_item:
            replace_item = search_item
        else:
            self.current_search_item = replace_item
        if see_result:
            self.ensure_destination_content()
            cursor = self.destination_viewer.textCursor()
            cursor.setPosition(replace_item.position)
            self.destination_viewer.setTextCursor(cursor)

    def validate(self):
        if self.current_source_node:
            self.ensure_destination_content()
            if self.current_search_item:
                self.current_search_item.replace()
                block = self.destination_viewer.document().findBlock(self.current_search_item.position)
                self.destination_viewer.highlighter.rehighlightBlock(block)
            self.go_next_found(self.only_unresolved.isChecked())

    def invalidate(self):
        if self.current_source_node:
            self.ensure_destination_content()
            if self.current_search_item:
                self.current_search_item.keep_old()
                block = self.destination_viewer.document().findBlock(self.current_search_item.position)
                self.destination_viewer.highlighter.rehighlightBlock(block)
            self.go_next_found(self.only_unresolved.isChecked())

    def validate_all(self):
        button = QtWidgets.QMessageBox.warning(self, "Are you sure ?",
                                      "Are you sure to process all replacements of %r !?" % ", ".join([wildcard for wildcard, _ in self.replacement]),
                                      QtWidgets.QMessageBox.Cancel | QtWidgets.QMessageBox.Yes)
        if button == QtWidgets.QMessageBox.Yes:
            self.message_box.setText("Processing...")
            self.message_box.show()

            loop_value = self.loop_back.isChecked()
            self.loop_back.setChecked(False)
            self.source_tree.setCurrentItem(None)
            self.select_next_file()
            if not self.current_search_item:
                self.go_next_found(True, False)
                
            while self.current_search_item:
                print(self.current_search_item)
                self.current_search_item.replace()
                self.go_next_found(True, False)
            self.loop_back.setChecked(loop_value)
            self.message_box.hide()
            self.message_box.close()
            QtWidgets.QMessageBox.information(self, "Success", "Success !")
            self.go_next_found()

    def invalidate_all(self):
        button = QtWidgets.QMessageBox.warning(self, "Are you sure ?",
                                      "Are you sure to cancel all replacements of %r !?" % ", ".join([wildcard for wildcard, _ in self.replacement]),
                                      QtWidgets.QMessageBox.Cancel | QtWidgets.QMessageBox.Yes)
        if button ==  QtWidgets.QMessageBox.Yes:
            loop_value = self.loop_back.isChecked()
            self.loop_back.setChecked(False)
            self.current_source_node = None
            self.select_next_file()
            if not self.current_search_item:
                self.go_next_found(True, False)

            while self.current_search_item:
                self.current_search_item.keep_old()
                self.go_next_found(True, False)
            self.loop_back.setChecked(loop_value)
            QtWidgets.QMessageBox.information(self, "Success", "Success !")
            self.go_next_found()

    def handle_add_replacement_request(self):
        self.add_replacement("Foo", "Bar")

    def add_replacement(self, wildcard, replacing_text):
        replacement = (wildcard, replacing_text)
        self.replacement.append(replacement)
        wildcard, replacing = replacement

        i = len(self.replacement) - 1
        def update_replacement(_wildcard, _replacing):
            self.replacement[i] = (_wildcard, _replacing)
            for source_node, _ in self.file_nodes:
                if source_node.is_file():
                    source_node.set_finder(self.replacement)

        self.replacement_widget.add_replacement(wildcard, replacing, update_replacement)

    def set_data(self, data):
        self.data = data
        self.file_nodes = []
        self.replacement = []

        for wildcard, replacing_text in data.replacement.items():
            self.add_replacement(wildcard, replacing_text)

        for source, destination in data.files.items():
            source_node = self.source_tree.add_file(source)
            destination_node = self.destination_tree.add_file(destination)
            if source_node.is_file():
                source_node.set_finder(self.replacement)
                self.file_nodes.append((source_node, destination_node))
        self.source_tree.refresh()
        self.destination_tree.refresh()

    def set_scroll(self, value):
        for view in self._text_views:
            scroll = view.verticalScrollBar()
            scroll.valueChanged.disconnect(self.set_scroll)
            scroll.setValue(value)
            scroll.valueChanged.connect(self.set_scroll)
