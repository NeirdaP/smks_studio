import traceback

from kabaret.app import resources
from qtpy import QtCore
from qtpy import QtGui, QtWidgets

from qt_utils.combo_box import ColoredComboBox
from qt_utils.utils import QSeparator
from smks_studio.flow.burrow.project.shot import AnimTask, LayoutTask
from smks_studio.flow.common.dcc_scripts.playblast import playblast_manager
from smks_studio.utils import color
from .colors import HIGHLIGHT_COLOR, TERTIARY_COLOR


class ClickableLineEdit(QtWidgets.QLineEdit):
    """
    Provides a clicked signal when the line edit is clicked
    """
    clicked = QtCore.Signal()

    def __init__(self, parent=None):
        super(ClickableLineEdit, self).__init__(parent)
        self.textChanged.connect(self.text_changed)
        self.setStyleSheet("")

    def mousePressEvent(self, event):
        super(ClickableLineEdit, self).mousePressEvent(event)
        self.clicked.emit()

    def text_changed(self):
        self.setToolTip(self.text())


class SelectShotsWindow(QtWidgets.QDialog):
    """
    Window where you can select shots from
    """

    def __init__(self, publish_window, line_edit):
        super(SelectShotsWindow, self).__init__(publish_window)
        self.publish_window = publish_window
        self.setModal(True)
        self.line_edit = line_edit
        all_shots = sorted(publish_window.get_all_shots_names())

        include_shots = self.line_edit.text().split(", ")
        self.available_shots = publish_window.get_available_shots(include_shots=include_shots)

        layout = QtWidgets.QVBoxLayout()
        self.setWindowTitle("Select Shots")
        self.setLayout(layout)

        self.shot_list = QtWidgets.QListWidget()
        self.shot_list.setEditTriggers(QtWidgets.QListWidget.NoEditTriggers)
        self.shot_list.setAlternatingRowColors(True)
        self.shot_list.setFocusPolicy(QtCore.Qt.NoFocus)
        self.shot_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)

        for i, shot in enumerate(all_shots):
            self.shot_list.addItem(shot)
            if shot not in self.available_shots:
                item = self.shot_list.item(i)
                item.setForeground(QtGui.QBrush(QtGui.QColor("{}".format(color.WARNING_COLOR))))
                item.setToolTip("<font color={}>Already in another status<font/>".format(color.WARNING_COLOR))

        button_layout = QtWidgets.QHBoxLayout()
        cancel_button = QtWidgets.QPushButton("Cancel")
        cancel_button.clicked.connect(self.on_cancel)

        ok_button = QtWidgets.QPushButton("OK")
        ok_button.setStyleSheet("background-color: {};".format(color.VALID_COLOR))
        ok_button.clicked.connect(self.on_ok)

        layout.addWidget(self.shot_list)
        layout.addLayout(button_layout)
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(ok_button)
        self.show()

    def on_ok(self):
        """
        Triggered when pressing the ok button
        This will replace the text of the line edit of the related ShotStatusLine
        """

        # Check if shots are already in another status
        shot_list = [item.text() for item in self.shot_list.selectedItems()]
        clashing_shot_list = [shot for shot in shot_list if shot not in self.available_shots]
        clashing_shots_str = ", ".join(clashing_shot_list)

        if clashing_shot_list:
            message_box = QtWidgets.QMessageBox(self)
            message_box.setIcon(QtWidgets.QMessageBox.Warning)
            message_box.setWindowTitle("Select shots")
            auxiliary = "These shots are"
            pronoun = "them"
            if len(clashing_shot_list) <= 1:
                auxiliary = "This shot is"
                pronoun = "it"

            text = "{} already selected in other statuses:" \
                   "<p align='center'> <font color={}> {}</font><br><br>" \
                   "Do you still want to add {}?<br>" \
                   "<b> <font color={}>This will remove them from the other statuses<b/></font></p>"

            text = text.format(auxiliary,
                               color.WARNING_COLOR,
                               clashing_shots_str,
                               pronoun,
                               color.WARNING_COLOR)

            message_box.setText(text)
            yes_button = QtWidgets.QPushButton("Yes")
            cancel_button = QtWidgets.QPushButton("Cancel")
            message_box.addButton(cancel_button, QtWidgets.QMessageBox.RejectRole)
            message_box.addButton(yes_button, QtWidgets.QMessageBox.ApplyRole)
            message_box.setDefaultButton(yes_button)
            result = message_box.exec_()

            if result:
                self.publish_window.remove_shots_from_statuses(clashing_shot_list)

            else:
                return

        shot_list_str = ", ".join(shot_list)
        self.line_edit.setText(shot_list_str)
        self.close()

    def on_cancel(self):
        """
        Triggered when Cancel button is pressed
        Closes this window
        """
        self.close()


class ShotStatusLine(QtWidgets.QHBoxLayout):
    """
    Used in the PublishWindow of a layout
    The status line is composed of:
    - A ComboBox where you can choose a status from
    - A LineEdit where you can choose shots from the current sequence
    - 3 Buttons to fill the line edit with remaining shots, clear it, or delete this ShotsStatusLine
    All shots selected in the line edit will be split when publishing the layout,
    and sent to prod tracker with the given status
    """

    def __init__(self, statuses, colors, publish_window, default_index=None, parent=None):
        super(ShotStatusLine, self).__init__(parent)

        self.publish_window = publish_window

        self.combo_box = ColoredComboBox(statuses, colors)
        self.combo_box.setMinimumWidth(80)
        self.combo_box.setToolTip("Shot status")
        self.combo_box.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Maximum)
        if default_index:
            self.combo_box.setCurrentIndex(default_index)
        self.status = self.combo_box.currentText()
        self.combo_box.currentTextChanged.connect(self.status_changed)

        self.line_edit = ClickableLineEdit()
        self.line_edit.setReadOnly(True)
        self.line_edit.setPlaceholderText("Click here to choose shots")
        self.line_edit.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Minimum)
        self.line_edit.clicked.connect(self.open_select_shots)

        self.add_remaining_button = QtWidgets.QPushButton()
        self.add_remaining_button.setIcon(resources.get_icon(("icons.flow", "bucket")))
        self.add_remaining_button.clicked.connect(self.add_remaining_shots)
        self.add_remaining_button.setToolTip("Fill with remaining shots")

        self.clear_button = QtWidgets.QPushButton()
        self.clear_button.setIcon(resources.get_icon(("icons.flow", "eraser")))
        self.clear_button.clicked.connect(self.clear_shots)
        self.clear_button.setToolTip("Clear shots")

        self.delete_button = QtWidgets.QPushButton()
        self.delete_button.setIcon(resources.get_icon(("icons.flow", "cancel")))
        self.delete_button.setToolTip("Remove this line")
        self.delete_button.clicked.connect(self.delete_shot_line)

        for button in (self.add_remaining_button, self.clear_button, self.delete_button):
            button.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Maximum)

        self.addWidget(self.combo_box)
        self.addWidget(self.line_edit)
        self.addWidget(self.add_remaining_button)
        self.addWidget(self.clear_button)
        self.addWidget(self.delete_button)

    def status_changed(self):
        """
        Triggered when the value of self.combo_box is changed
        If the status set already exists in a different ShotLineStatus, switch both statuses
        """
        current_status = self.get_combo_box().currentText()
        is_status_available = self.publish_window.is_status_available(self.get_combo_box().currentText(), [self])
        if not is_status_available:
            shot_line = self.publish_window.get_shot_line_with_status(current_status)
            shot_line.change_status(self.status)
        self.status = current_status

    def delete_shot_line(self):
        """
        Triggered when the delete button is pressed
        Deletes this ShotLineStatus
        """
        shot_lines_count = self.publish_window.get_shot_lines_count()
        if shot_lines_count <= 1:
            QtWidgets.QMessageBox.critical(self.publish_window,
                                           "Delete status",
                                           "You need at least one status for shots",
                                           QtWidgets.QMessageBox.Ok)

            return
        self.publish_window.delete_shot_line(self)

    def open_select_shots(self):
        """
        Opens the list of shots to select (SelectShotsWindow)
        """
        SelectShotsWindow(self.publish_window, self.line_edit)

    def clear_shots(self):
        """
        Triggered when pressing the clear button
        Clears the text from self.line_edit
        """
        self.line_edit.clear()

    def add_remaining_shots(self):
        """
        Sets the text of the shot status line edit with the remaining shots
        (Shots that are already in other shots line edits are ignored)
        """
        include_shots = self.line_edit.text().split(", ")
        remaining_shots = self.publish_window.get_available_shots(include_shots=include_shots)
        self.line_edit.setText(", ".join(remaining_shots))

    def change_status(self, status):
        """
        Changes the status of self.combo_box by the given one
        :param str status: new status
        :return:
        """
        self.combo_box.setCurrentText(status)

    def get_available_status_index(self):
        """
        Gets the next available status index
        Used to avoid having multiple ShotLineStatus with the same statuses
        """
        return self.publish_window.get_available_status_index()

    def get_combo_box(self):
        return self.combo_box

    def get_line_edit(self):
        return self.line_edit

    def get_add_remaining_button(self):
        return self.add_remaining_button

    def get_clear_button(self):
        return self.clear_button

    def get_delete_button(self):
        return self.delete_button


class PublishWindow(QtWidgets.QDialog):
    """
    Window that show when clicking on publish in a right click menu of a blast
    """

    PROD_READY_TOOLTIP = "Make the scene prod ready and prepare the shots for splitting"

    def __init__(self, session, oid, playblast_panel, blast):
        from smks_studio.utils import color
        super(PublishWindow, self).__init__(playblast_panel)
        self.playblast_panel = playblast_panel
        self.blast = blast
        self.work = session.get_actor("Flow").get_object(oid)
        # When publishing, the layout status will always be WIP and approved by hand later
        self.layout_status = self.work.root().project().admin.task_statuses.work_in_progress.get().upper()
        self.task = self.work.get_task()
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.setWindowTitle("Supa Publish")

        self.shot_lines = []
        self.kabaret_task = session.get_actor("Flow").get_object(oid).get_task()
        self.resize(200, 200)

        can_publish, check_message = self.playblast_panel.manager.check_blast(blast)

        if check_message:
            if can_publish:
                self.playblast_panel.history_panel.setStyleSheet(
                    "selection-background-color: {};".format(color.WARNING_COLOR))

                no_button = QtWidgets.QPushButton("No")
                yes_button = QtWidgets.QPushButton("Yes")

                message_box = QtWidgets.QMessageBox(self)
                message_box.setIcon(QtWidgets.QMessageBox.Warning)
                message_box.setWindowTitle("Supa Blast Manager - Publish")
                message_box.setText("<p align='center'>{} \nDo you still want to publish ?</p>".format(check_message))
                message_box.addButton(no_button, QtWidgets.QMessageBox.RejectRole)
                message_box.addButton(yes_button, QtWidgets.QMessageBox.ApplyRole)
                message_box.setDefaultButton(yes_button)
                result = message_box.exec_()

                self.playblast_panel.history_panel.setStyleSheet(
                    "selection-background-color: {};".format(HIGHLIGHT_COLOR))

                if not result:
                    return

            else:
                QtWidgets.QMessageBox.critical(
                    self, "Supa Blast Manager - Publish", "<h3>" + check_message +
                                                          "</h3><h4>Blast Publishing cancelled",
                    QtWidgets.QMessageBox.Ok
                )
                return

        info_label = QtWidgets.QLabel("This will publish the current "
                                      "scene and the blast\n "
                                      "then send the blast to the production tracker")
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        info_label.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Maximum)
        info_label.setStyleSheet("background-color: {};"
                                 "color: {};"
                                 "padding: 3px;".format(TERTIARY_COLOR,
                                                        HIGHLIGHT_COLOR))

        comment_label = QtWidgets.QLabel("Comment")
        comment_label.setToolTip("Comment of the publish")

        self.comment_text_edit = QtWidgets.QTextEdit()
        self.comment_text_edit.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
        self.comment_text_edit.setPlaceholderText("Add a comment here")
        self.comment_text_edit.setToolTip("Comment of the publish")

        make_prod_ready = QtWidgets.QLabel("Prod Ready")
        make_prod_ready.setToolTip(self.PROD_READY_TOOLTIP)
        self.make_prod_ready_bool = QtWidgets.QCheckBox()
        self.make_prod_ready_bool.setToolTip(self.PROD_READY_TOOLTIP)

        status_label = QtWidgets.QLabel("Status")

        for label in [info_label, comment_label, make_prod_ready, status_label]:
            label.setAlignment(QtCore.Qt.AlignCenter)

        self.status_choices = self.work.publish.status.choices()
        self.color_choices = self.work.publish.status.colors()

        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setContentsMargins(0, 10, 0, 0)
        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel)
        self.publish_button = QtWidgets.QPushButton("Publish")
        self.publish_button.setStyleSheet("background-color: {};".format(color.VALID_COLOR))
        self.publish_button.clicked.connect(self.publish)
        self.main_layout = QtWidgets.QVBoxLayout()

        self.grid_layout = QtWidgets.QGridLayout()

        self.grid_layout.addWidget(info_label, 0, 0, 1, 2)

        self.grid_layout.addWidget(comment_label, 1, 0)
        self.grid_layout.addWidget(self.comment_text_edit, 1, 1)

        self.grid_layout.addWidget(make_prod_ready, 2, 0)
        self.grid_layout.addWidget(self.make_prod_ready_bool, 2, 1)

        self.main_layout.addLayout(self.grid_layout)

        if isinstance(self.task, LayoutTask):
            self.all_shots_names = [shot.name() for shot in self.task.get_sequence_shots()]

            self.shots_status_layout = QtWidgets.QVBoxLayout()

            shots_status_group = QtWidgets.QGroupBox()
            shots_status_group.setTitle("Individually apply status to several shots:")
            shots_status_group.setLayout(self.shots_status_layout)

            self.main_layout.addWidget(QSeparator())

            add_status_layout = QtWidgets.QHBoxLayout()
            add_status_layout.addStretch(20)

            add_status_button = QtWidgets.QPushButton()
            add_status_button.setIcon(resources.get_icon(("icons.flow", "plus")))
            add_status_button.setToolTip("Add status")
            add_status_button.clicked.connect(self.add_status_line)
            add_status_layout.addWidget(add_status_button)

            self.shots_status_layout.addLayout(add_status_layout)
            self.add_status_line()
            self.main_layout.addWidget(shots_status_group)

            self.resize(420, 200)

        elif isinstance(self.task, AnimTask):
            task_type_label = QtWidgets.QLabel("Task")
            task_type_label.setAlignment(QtCore.Qt.AlignCenter)
            self.task_type_combo_box = QtWidgets.QComboBox()
            self.task_type_combo_box.setStyleSheet("QComboBox { height: 35px; }")
            self.task_type_combo_box.addItems(self.work.publish.task.choices())
            self.grid_layout.addWidget(task_type_label, 4, 0)
            self.grid_layout.addWidget(self.task_type_combo_box, 4, 1)

        if not isinstance(self.task, LayoutTask):
            # Status selector (not for layout)
            self.grid_layout.addWidget(status_label, 3, 0)
            self.status_combo_box = ColoredComboBox(self.status_choices, self.color_choices)
            self.status_combo_box.setCurrentText(self.work.publish.status.get())
            self.grid_layout.addWidget(self.status_combo_box, 3, 1)

        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.publish_button)

        self.main_layout.addLayout(button_layout, QtCore.Qt.AlignRight)
        self.setLayout(self.main_layout)
        self.show()

    def get_shot_lines_count(self):
        """
        Gets the current count of ShotStatusLine
        :return: number of shot status lines
        :rtype: int
        """
        return len(self.shot_lines)

    def remove_shots_from_statuses(self, shot_list):
        """
        Removes given shot lists from line edits of all ShotStatusLine objects
        :param list(str) shot_list: list of shot names to remove from statuses
        """
        for shot_line in self.shot_lines:
            shot_set = set(shot_list)
            line_edit = shot_line.get_line_edit()
            line_edit_set = set(line_edit.text().split(", "))
            if shot_set.intersection(line_edit_set):
                new_shots = line_edit_set.difference(shot_set)
                new_shots_str = ", ".join(new_shots)
                line_edit.setText(new_shots_str)

    def get_shot_line_with_status(self, status):
        """
        Gets the shot line with the given status
        :param str status: Name of the status
        :return: Shot line or None if no shot line has this status
        :rtype: StatusShotLine or NoneType
        """

        for shot_line in self.shot_lines:
            if status == shot_line.status:
                return shot_line

    def is_status_available(self, status, exclude_shot_lines=None):
        """
        Determines if status is not already used by any of the status combo boxes from ShotStatusLine
        :param str status: name of the status to check
        :param list(ShotStatusLine) or None exclude_shot_lines: Shot line to exclude from status available check
        :return: True or False
        :rtype: bool
        """
        shot_lines = self.shot_lines
        if exclude_shot_lines:
            shot_lines = [shot for shot in shot_lines if shot not in exclude_shot_lines]

        unavailable_statuses = []
        for shot_line in shot_lines:
            combo_box = shot_line.get_combo_box()
            unavailable_statuses.append(combo_box.currentText())

        return status not in unavailable_statuses

    def delete_shot_line(self, shot_line):
        """
        Deletes given shot line from gui and self.shot_lines list
        :param ShotStatusLine shot_line: shot line to delete
        """
        item_count = shot_line.count()
        for i in reversed(range(item_count)):
            shot_line.itemAt(i).widget().setParent(None)
        self.shot_lines.remove(shot_line)

    def get_available_status_index(self):
        """
        Finds the next available status index
        Used when adding a shot status line to change the combo box value to be different from other lines
        :return: index of the next available index, or -1 if nothing is available
        :rtype: int
        """
        all_status_indexes = range(len(self.status_choices))
        unavailable_status_indexes = []
        for shot_line in self.shot_lines:
            combo_box = shot_line.get_combo_box()
            unavailable_status_indexes.append(combo_box.currentIndex())

        available_status_indexes = [i for i in all_status_indexes if i not in unavailable_status_indexes]
        if available_status_indexes:
            return available_status_indexes[0]

        else:
            return -1

    def get_all_shots_names(self):
        """
        Gets the names of sequence's shots
        :return: list of shot names
        :rtype: list
        """
        return self.all_shots_names

    def get_available_shots(self, include_shots=None):
        """
        Gets all shots that are not already in a line edit from a ShotStatusLine
        :param list include_shots: list of shot to not exclude from available shots
        :return: list of available shots
        :rtype: list(str)
        """

        all_shots = self.get_all_shots_names()
        unavailable_shots = []

        for shot_line in self.shot_lines:
            line_edit = shot_line.line_edit
            unavailable_shots.extend(line_edit.text().split(", "))

        if include_shots:
            unavailable_shots = [shot for shot in unavailable_shots if shot not in include_shots]

        available_shots = [shot for shot in all_shots if shot not in unavailable_shots]
        return available_shots

    def add_status_line(self):
        """
        Adds a gui status line to define status for selected shots
        """
        available_index = self.get_available_status_index()
        if available_index != -1:
            layout = ShotStatusLine(self.status_choices, self.color_choices, self, available_index)
            self.shots_status_layout.addLayout(layout)
            self.shot_lines.append(layout)
        else:
            QtWidgets.QMessageBox.critical(self,
                                           "Add status",
                                           "No more status available",
                                           QtWidgets.QMessageBox.Ok)

    def cancel(self):
        """
        Called when pressing the cancel button
        Closes the PublishWindow
        """
        self.close()

    def publish(self):
        """
        Triggered when pressing the publish button
        Publishes the blast and the scene, then send info to production tracker if possible
        """
        message = self.comment_text_edit.toPlainText()

        if isinstance(self.kabaret_task, AnimTask):
            try:
                self.playblast_panel.manager.publish_anim_blast(self.blast, message,
                                                                self.status_combo_box.currentText(),
                                                                self.task_type_combo_box.currentText(),
                                                                self.make_prod_ready_bool.isChecked())
            except playblast_manager.PlayblastError as err:
                traceback.print_exc()
                QtWidgets.QMessageBox.information(
                    self, "Supa Blast Manager - Publish",
                    str(err)
                )
        elif isinstance(self.kabaret_task, LayoutTask):
            shots_by_status = dict()
            all_shots = []

            for shot_line in self.shot_lines:
                shots = shot_line.get_line_edit().text().split(", ")
                shots_by_status[shot_line.get_combo_box().currentText().lower()] = shots
                all_shots.extend([shot for shot in shots if shot != ""])

            if not all_shots:
                QtWidgets.QMessageBox.critical(
                    self,
                    "Supa Blast Manager - Publish",
                    "You must give at least one shot in the <font color={}> "
                    "Shot statuses </font> section".format(HIGHLIGHT_COLOR)
                )
                return

            try:
                self.playblast_panel.manager.publish_layout_blast(self.blast, message, shots_by_status,
                                                                  self.layout_status,
                                                                  self.make_prod_ready_bool.isChecked())
            except playblast_manager.PlayblastError as err:
                traceback.print_exc()
                QtWidgets.QMessageBox.information(
                    self, "Supa Blast Manager - Publish",
                    str(err)
                )
        else:
            try:
                action_params = {"publish_message": message,
                                 "status": self.status_combo_box.currentText(),
                                 "shots_by_status": None,
                                 "task_type": None,
                                 "make_prod_ready": self.make_prod_ready_bool.isChecked(),
                                 "blast_path": self.blast.seq_path(),
                                 "blast_pattern": self.blast.seq_pattern(),
                                 "meta_file": self.blast.meta_file,
                                 "sounds_files": self.blast.sounds_files,
                                 "scene_file": self.blast.scene_path
                                 }
                self.playblast_panel.manager.publish_blast(self.blast, action_params)

            except playblast_manager.PlayblastError as err:
                traceback.print_exc()
                QtWidgets.QMessageBox.information(
                    self, "Supa Blast Manager - Publish",
                    str(err)
                )

        self.playblast_panel.history_panel.on_refresh()
        self.close()
