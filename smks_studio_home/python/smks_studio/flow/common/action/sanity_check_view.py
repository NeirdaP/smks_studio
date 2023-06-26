from qtpy.QtWidgets import QProgressDialog
from qtpy import QtWidgets, QtGui, QtCore


class UIColors:
    default_color = "#B64BDD"
    dark_gray = "#303233"
    mid_gray = "#474A4C"
    light_gray = "#5F6366"
    light_red = "#DF5441"
    dark_red = "#AA3F31"
    green = "#51AA31"
    orange = "#AA7631"


class UIFonts:
    category_font = QtGui.QFont()
    category_font.setPointSize(10)
    category_font.setBold(True)

    check_font = QtGui.QFont()
    check_font.setPointSize(10)

    log_font = QtGui.QFont()
    log_font.setPointSize(8)
    log_font.setBold(True)


class SanityButton(QtWidgets.QPushButton):

    def __init__(self, text, parent=None):
        super().__init__(parent)

        self.setText(text)
        self.setStyleSheet(
            """
            QPushButton {{
                background-color: {base_color};
                border-radius: 5px;
                font: bold 12px;
                padding: 5px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
            }}
            """.format(
                base_color=UIColors.dark_gray,
                hover_color=UIColors.light_gray,
                pressed_color=UIColors.mid_gray
            )
        )


class SanityResetButton(SanityButton):

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        base_style_sheet = self.styleSheet()
        self.setStyleSheet(
            base_style_sheet +
            """
            QPushButton:hover {{
                background-color: {warning};
            }}
            QPushButton:pressed {{
                background-color: {pressed_warning};
            }}
            """.format(
                warning=UIColors.light_red,
                pressed_warning=UIColors.dark_red
            )
        )


class LongOperation(QtCore.QThread):
    """
    Use to long operation
    """
    info = QtCore.Signal(int)  # update on progress

    def __init__(self, parent=None):
        super().__init__(parent)


def singleton(class_):
    """
    Define a singleton
    """
    instances = {}

    def getinstance(*args, **kwargs):
        if class_ not in instances:
            instances[class_] = class_(*args, **kwargs)
        return instances[class_]

    return getinstance


@singleton
class SanityUI(QtWidgets.QDialog):

    def __init__(self, to_check, set_list, parent=None):
        super().__init__(parent)

        self.to_check = to_check
        self.set_list = set_list
        self.checkbox_actor = dict()

        self.long_operation = None
        self.progress_dialog = None

        self.is_run_checks_clicked = False

        self.__init_ui()
        self.sanity_tree_list.tree_list.itemSelectionChanged.connect(self.refresh_log)
        self.sanity_tree_list.tree_list.itemChanged.connect(self.set_run_button_state)
        self.set_reset_button_state()

    def __init_ui(self):
        self.setWindowTitle("Sanity Checks")
        self.setMinimumSize(500, 500)

        self.sanity_tree_list = SanityTreeList(self.to_check, self)
        self.sanity_log_list = SanityLogs()
        self.sanity_description_list = SanityLogs()
        self.check_all = SanityButton("Check All")
        self.uncheck_all = SanityButton("Uncheck All")
        self.run_checks = SanityButton("Run Check(s)")
        self.reset_checks = SanityResetButton("Reset")

        self.check_buttons_layout = QtWidgets.QHBoxLayout()
        self.check_buttons_layout.setContentsMargins(0, 10, 0, 0)
        self.check_buttons_layout.addWidget(self.check_all)
        self.check_buttons_layout.addWidget(self.uncheck_all)

        self.check_buttons_widget = QtWidgets.QWidget()
        self.check_buttons_widget.setLayout(self.check_buttons_layout)

        self.tree_layout = QtWidgets.QVBoxLayout()
        self.tree_layout.setContentsMargins(10, 0, 0, 10)
        self.tree_layout.setSpacing(7)
        self.tree_layout.addWidget(self.check_buttons_widget)
        self.tree_layout.addWidget(self.sanity_tree_list)
        self.tree_layout.addWidget(self.run_checks)
        self.tree_layout.addWidget(self.reset_checks)

        self.tree_widget = QtWidgets.QWidget()
        self.tree_widget.setSizePolicy(QtWidgets.QSizePolicy.Fixed,
                                       QtWidgets.QSizePolicy.Expanding)
        self.tree_widget.setLayout(self.tree_layout)

        self.log_splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.log_splitter.setContentsMargins(0, 10, 10, 10)
        self.log_splitter.addWidget(self.sanity_description_list)
        self.log_splitter.addWidget(self.sanity_log_list)
        self.log_splitter.setSizes([self.log_splitter.size().height() * 0.1,
                                    self.log_splitter.size().height() * 1.0])

        self.main_layout = QtWidgets.QHBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.tree_widget)
        self.main_layout.addWidget(self.log_splitter)

        self.setLayout(self.main_layout)

    def get_selected(self):
        for widget in self.sanity_tree_list.tree_list.selectedItems():
            return widget

    def set_run_button_state(self):
        checked_number = sum(
            [1 for check_item in self.checkbox_actor.keys() if check_item.checkState(0) == QtCore.Qt.Checked]
        )

        if checked_number > 0:
            self.run_checks.setEnabled(True)
        else:
            self.run_checks.setEnabled(False)

    def set_reset_button_state(self):
        if self.is_run_checks_clicked:
            self.reset_checks.setEnabled(True)
        else:
            self.reset_checks.setEnabled(False)

    def refresh_log(self):
        description_title = "///// DESCRIPTION /////"
        description_text = "Select a check to see it's description."
        logs_title = "///// LOGS /////"
        logs_text = 'Nothing to show yet.\nPress the "Run Check(s)" button.'
        selected_widget = self.get_selected()

        if selected_widget:
            description_text = selected_widget.description_log
            if selected_widget.return_log is not None:
                logs_text = selected_widget.return_log
            else:
                logs_text = 'Nothing to show yet.\nPress the "Run Check(s)" button to see the selected check\'s logs.'
        else:
            if self.is_run_checks_clicked:
                logs_text = "Select a finished check to see it's result logs."

        self.sanity_description_list.log_canvas.setText("{title}\n\n{text}".format(
            title=description_title,
            text=description_text
        ))

        self.sanity_log_list.log_canvas.setText("{title}\n\n{text}".format(
            title=logs_title,
            text=logs_text
        ))

    @QtCore.Slot(bool)
    def check(self, ok=False):
        """
        Launch of sanity checks
        """
        if self.long_operation is None or not self.long_operation.isRunning():
            # Initialize progress dialog
            number_of_sanity_check = 0
            for check_item, function_call in self.checkbox_actor.items():
                if check_item.checkState(0) == QtCore.Qt.Checked:
                    number_of_sanity_check += 1
            self.progress_dialog = QProgressDialog("Checks in progress...", None, 0, number_of_sanity_check, self)
            self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
            self.progress_dialog.show()
            self.progress_dialog.setValue(0)
            # Initialize thread
            self.long_operation = LongOperation()
            self.long_operation.info.connect(self.progression)
            self.execution_functions()

    @QtCore.Slot(int)
    def progression(self, i):
        """
        Refresh progression
        """
        self.progress_dialog.setValue(i)
        QtCore.QCoreApplication.processEvents()  # force refresh

    @QtCore.Slot(str)
    def refresh_name(self, name):
        """
        Refresh check name
        """
        self.progress_dialog.setLabelText(str(name) + " processing ...")
        QtCore.QCoreApplication.processEvents()  # force refresh

    def execution_functions(self):
        self.sanity_tree_list.tree_list.setCurrentItem(None)
        index = 0
        self.is_run_checks_clicked = True
        for check_item, function_call in self.checkbox_actor.items():
            if check_item.checkState(0) == QtCore.Qt.Checked:
                self.refresh_name(check_item.text(0))
                index = index + 1
                check_item.return_log = function_call(self.set_list)

                self.sanity_log_list.log_canvas.setText(str(check_item.return_log))

                if check_item.return_log :
                    if check_item.return_log.startswith("Valid"):
                        check_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.green)))
                        check_item.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                    elif check_item.return_log.startswith("Warning"):
                        check_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.orange)))
                        check_item.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                    elif check_item.return_log.startswith("Blocking"):
                        check_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.dark_red)))
                        check_item.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                    else:
                        check_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.default_color)))
                        check_item.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                else:
                    check_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.default_color)))
                    check_item.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                self.progression(index)
            self.refresh_log()
        self.set_reset_button_state()

    def reset(self):
        for check_item in self.checkbox_actor.keys():
            check_item.return_log = None
            check_item.setBackground(0, self.sanity_tree_list.check_item_original_background)
            check_item.setForeground(0, self.sanity_tree_list.check_item_original_foreground)

        self.is_run_checks_clicked = False
        self.refresh_log()
        self.set_reset_button_state()

    def restore(self):
        for check_item in self.checkbox_actor.keys():
            check_item.return_log = None
            check_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
            check_item.setBackground(0, self.sanity_tree_list.check_item_original_background)
            check_item.setForeground(0, self.sanity_tree_list.check_item_original_foreground)

        self.is_run_checks_clicked = False
        self.set_reset_button_state()
        self.refresh_log()

    def check_all_lines(self):
        for check_item in self.checkbox_actor.keys():
            check_item.setCheckState(0, QtCore.Qt.CheckState.Checked)

    def uncheck_all_lines(self):
        for check_item in self.checkbox_actor.keys():
            check_item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)


class SanityTreeList(QtWidgets.QWidget):

    def __init__(self, to_check, sanity_ui, parent=None):
        super().__init__(parent)

        self.to_check = to_check
        self.sanity_ui = sanity_ui

        self.check_item_original_background = None
        self.check_item_original_foreground = None

        self.__init_ui()
        self._populate_tree()

    def __init_ui(self):
        self.tree_list = QtWidgets.QTreeWidget()
        self.tree_list.setHeaderHidden(True)
        self.tree_list.setFocusPolicy(QtCore.Qt.NoFocus)
        self.tree_list.setStyleSheet(
            """
            QTreeView {{
                background-color: {canvas_color};
                border-radius: 7px;
                border: none;
                padding: 10px;
            }}
            QTreeView::item {{
                padding: 3px;
            }}
            """.format(canvas_color=UIColors.dark_gray)
        )

        self.tree_layout = QtWidgets.QVBoxLayout()
        self.tree_layout.setContentsMargins(0, 0, 0, 0)
        self.tree_layout.addWidget(self.tree_list)

        self.setLayout(self.tree_layout)

    def _populate_tree(self):
        for category, check_list in self.to_check.items():
            category_item = QtWidgets.QTreeWidgetItem(self.tree_list, [category])
            category_item.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.mid_gray)))
            category_item.setFont(0, UIFonts.category_font)
            category_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
            category_item.setExpanded(True)
            category_item.setFlags(category_item.flags() & ~ QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsTristate)

            for check in check_list:
                for check_name, check_info in check.items():
                    check_item = QtWidgets.QTreeWidgetItem(category_item, [check_name])
                    check_item.setFont(0, UIFonts.check_font)
                    self.check_item_original_background = check_item.background(0)
                    self.check_item_original_foreground = check_item.foreground(0)

                    if check_name != "Triangles" and check_name != "N-Gons" \
                            and check_name != "Stars" and check_name != "Overlapping UV":
                        check_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    else:
                        check_item.setCheckState(0, QtCore.Qt.CheckState.Unchecked)

                    check_item.description_log = check_info[1]
                    check_item.return_log = None

                    self.sanity_ui.checkbox_actor[check_item] = check_info[0]


class SanityLogs(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.__init_ui()

    def __init_ui(self):
        self.log_canvas = QtWidgets.QTextEdit()
        self.log_canvas.setStyleSheet(
            """
            QTextEdit {{
                background-color: {canvas_color};
                border-radius: 7px;
                border: none;
                padding: 10px;
            }}
            """.format(canvas_color=UIColors.dark_gray))
        self.log_canvas.setReadOnly(True)
        self.log_canvas.setFont(UIFonts.log_font)

        self.log_layout = QtWidgets.QVBoxLayout()
        self.log_layout.setContentsMargins(0, 0, 0, 0)
        self.log_layout.addWidget(self.log_canvas)

        self.setLayout(self.log_layout)
