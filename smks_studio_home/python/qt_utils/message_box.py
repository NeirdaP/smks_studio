"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
import functools
import logging
import traceback

from kabaret.app import resources
from qtpy import QtWidgets, QtCore, QtGui
from smks_studio.utils import color


class SmksMessageBox(QtWidgets.QDialog):

    def __init__(self, *args, **kwargs):
        parent = None

        if len(args) == 5:
            icon, title, text, buttons, parent = args
        elif len(args) == 4:
            icon, title, text, buttons = args
        else:
            if len(args) == 1:
                parent = args[0]
            icon = kwargs.get('icon', QtWidgets.QMessageBox.Information)
            title = kwargs.get('title', 'Information')
            text = kwargs.get('text', '')
            buttons = kwargs.get('buttons', QtWidgets.QMessageBox.Ok)
        parent = kwargs.get('parent', parent)

        super(SmksMessageBox, self).__init__(parent)

        self._original_pos = QtCore.QPoint()
        self._lock_move = True
        self._messages = []

        self._close_timer = QtCore.QTimer(self)

        self.setWindowTitle(title)
        self._message_box = QtWidgets.QMessageBox(icon, title, text, buttons, None)
        self._message_box.setVisible(False)
        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self.main_layout)

        self._scroll_area = QtWidgets.QScrollArea(self)
        self._scroll_area.setStyleSheet("QScrollArea { background: palette(window) }")

        self._detail_scroll_area = QtWidgets.QScrollArea(self)
        self._detail_scroll_area.setStyleSheet("QScrollArea { background: palette(window) }")

        self._copy_messages_button = QtWidgets.QPushButton(self)
        self._copy_messages_button.setIcon(resources.get_icon(('icons.gui', 'copy-document')))

        self.content_layout = QtWidgets.QHBoxLayout(self)
        self.icon_lbl = QtWidgets.QLabel()
        self.icon_lbl.setMaximumSize(50, 50)

        self.message_lbl = QtWidgets.QLabel(self._scroll_area)
        self.message_lbl.setTextFormat(QtCore.Qt.RichText)
        self.message_lbl.setMargin(7)
        self.message_lbl.setWordWrap(True)
        self.message_lbl.setTextInteractionFlags(
            QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard
            | QtCore.Qt.LinksAccessibleByMouse
        )
        self.message_lbl.setOpenExternalLinks(True)

        self._scroll_area.setWidget(self.message_lbl)
        # self.content_layout.addWidget(self.icon_lbl, stretch=20)
        self.content_layout.addWidget(self._scroll_area, stretch=80)

        self.detail = QtWidgets.QLabel(self)
        self.detail.setTextFormat(QtCore.Qt.RichText)
        self.detail.setMargin(15)
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(
            QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard
            | QtCore.Qt.LinksAccessibleByMouse
        )
        self.detail.setOpenExternalLinks(True)

        self.buttons_layout = QtWidgets.QHBoxLayout(self)

        self._detail_scroll_area.setWidget(self.detail)
        self.main_layout.addLayout(self.content_layout, stretch=20)
        self.main_layout.addWidget(self._detail_scroll_area, stretch=60)
        self.main_layout.addStretch(1)
        self.main_layout.addLayout(self.buttons_layout, stretch=5)

        self.detail.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self._detail_scroll_area.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Preferred)
        self._detail_scroll_area.hide()

        self.setStandardButtons(buttons)
        self.setText(text)

        self._copy_messages_button.hide()

        self._message_box.accepted.connect(self.accept)
        self._message_box.rejected.connect(self.reject)

        self._close_timer.timeout.connect(self.reject)

        self._copy_messages_button.clicked.connect(self._copy_messages)

    def setIcon(self, message_box_icon):
        from smks_studio.utils.color import ERROR_COLOR, VALID_COLOR, WARNING_COLOR
        self._message_box.setIcon(message_box_icon)
        self.icon_lbl.setPixmap(self._message_box.iconPixmap())
        self.setWindowIcon(self._message_box.iconPixmap())
        if message_box_icon == self._message_box.Information:
            self.setStyleSheet("QDialog {{ border: 3px solid {}; }}".format(VALID_COLOR))
        elif message_box_icon == self._message_box.Critical:
            self.setStyleSheet("QDialog {{ border: 3px solid {}; }}".format(ERROR_COLOR))
        elif message_box_icon == self._message_box.Warning:
            self.setStyleSheet("QDialog {{ border: 3px solid {}; }}".format(WARNING_COLOR))

    def getIcon(self):
        return self._message_box.icon() if self.icon_lbl.pixmap() else 0

    def size_from_text(self, text):
        doc = QtGui.QTextDocument(self)
        doc.setDefaultFont(self.message_lbl.font())
        doc.setHtml(text)

        layout = doc.documentLayout()
        size = layout.documentSize()
        size.setHeight(size.height() + doc.documentMargin() + 4 * self.message_lbl.frameWidth() + 5)
        size.setWidth(
            max(size.width(), doc.idealWidth()) + doc.documentMargin() + 4 * self.message_lbl.frameWidth() + 5
        )
        return size

    def _copy_messages(self):
        from smks_studio.utils import clipboard
        doc = QtGui.QTextDocument()
        doc.setHtml(self.message_lbl.text())
        clipboard.copy(
            doc.toMarkdown() + '\n```python\n' + self.detail.text() + '```'
        )
        self._copy_messages_button.setText("Copied !")
        self._copy_messages_button.setIcon(QtGui.QIcon())

    def auto_size(self):
        try:
            screen = self.windowHandle().screen()
            desktop_geometry = screen.availableGeometry()
        except AttributeError:
            desktop_geometry = QtCore.QRect(0, 0, 1920, 1080)

        self.setMinimumSize(200, 100)
        self.setMaximumSize(desktop_geometry.width()/2, desktop_geometry.height()/2)
        message = self.message_lbl.text()
        detail_size = QtCore.QSize(0, 0)
        text_size = QtCore.QSize(0, 0)
        size = QtCore.QSize(20, 20)

        for i in range(2):
            detail_size = self.detail.sizeHint() if self._detail_scroll_area.isVisible() else QtCore.QSize(20, 20)
            text_size = self.size_from_text(message)

            width = 20 + max(detail_size.width(), text_size.width())
            margins = self.main_layout.contentsMargins()
            size.setWidth(
                width+(margins.left()+margins.right())*2
            )
            self.resize(size)

        height = detail_size.height() + text_size.height()
        button_height = 0
        for i in range(self.buttons_layout.count()):
            try:
                button = self.buttons_layout.itemAt(i).widget()
            except (IndexError, AttributeError):
                import traceback
                logging.getLogger("kabaret.smks_studio.ui").debug(traceback.format_exc())
            else:
                if button:
                    button_height = button.sizeHint().height() + 10
                    break

        size.setHeight(
            height + button_height + margins.top()
        )

        if self._original_pos.isNull() or self.pos() == self._original_pos:
            self._lock_move = True
            self.move(desktop_geometry.x() + (desktop_geometry.width() - self.width()) / 2,
                      (desktop_geometry.height() - self.height()) / 2)
            self._original_pos = self.pos()
            self._lock_move = False

        self.resize(size)
        self.message_lbl.setWordWrap(True)
        self.detail.setWordWrap(True)
        self.message_lbl.adjustSize()
        self.resize(size)

    def resizeEvent(self, e):
        super(SmksMessageBox, self).resizeEvent(e)
        #  30 is an arbitrary number for scrollbar with
        self.message_lbl.setMinimumWidth(self._scroll_area.width()-30)
        self.message_lbl.setMaximumWidth(self._scroll_area.width()*1.1)

    def moveEvent(self, event):
        super(SmksMessageBox, self).moveEvent(event)

    def update_text(self):
        message = "<style>" \
                  "strong { color: white };" \
                  "</style>" + "<br/>----------<br/>".join(self._messages)
        self.message_lbl.setText(message)
        self.message_lbl.adjustSize()
        self.auto_size()

    def activateCopyMessages(self):
        self._copy_messages_button.show()

    def setText(self, message):
        self._messages = []
        self.addText(message)

    def addText(self, message):
        if message:
            self._messages.append(message)
        self.update_text()

    def showDetails(self, visible=True):
        self._detail_scroll_area.setVisible(visible)

    def setDetailedText(self, text):
        self.detail.setText(text)
        self.detail.adjustSize()
        self.auto_size()

    def addDetailedText(self, message):
        if self.detail.text():
            self.setDetailedText("%s<br/>----------<br/>%s"
                                     % (self.detail.text(), message))
        else:
            self.setDetailedText(message)

    def text(self):
        return self.message_lbl.text()

    def showEvent(self, event):
        super(SmksMessageBox, self).showEvent(event)
        self.update_text()
        self.update_buttons()

        self._original_pos = self.pos()
        self._lock_move = False

    def exec_(self):
        self.setResult(self.Rejected)
        return super(SmksMessageBox, self).exec_()

    def _run_action(self, action):
        action.trigger()
        self._close_timer.stop()
        self._close_timer.start(4000)

    def update_buttons(self):
        while self.buttons_layout.count():
            item = self.buttons_layout.takeAt(0)
            widget = item.widget()
            if widget and widget != self._copy_messages_button:
                widget.setParent(None)
                widget.deleteLater()

        self.buttons_layout.addStretch(2)

        self._copy_messages_button.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Maximum)
        self.buttons_layout.addWidget(self._copy_messages_button, 2)

        for action in self.actions():
            btn = QtWidgets.QPushButton()
            btn.setText(action.text())
            btn.setIcon(action.icon())
            btn.clicked.connect(functools.partial(self._run_action, action))
            btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
            self.buttons_layout.addWidget(btn, 3)

        for _btn in self._message_box.buttons():
            btn = QtWidgets.QPushButton(_btn.text(), self)
            btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
            self.buttons_layout.addWidget(btn, 3)
            role = self._message_box.buttonRole(_btn)
            if role == self._message_box.AcceptRole:
                btn.clicked.connect(self.accept)
            if role == self._message_box.RejectRole:
                btn.clicked.connect(self.reject)

        self.auto_size()

    def setStandardButtons(self, buttons):
        self._message_box.setStandardButtons(buttons)
        self.update_buttons()


def show_confirm_dialogue(text, informative_text="", scroll_text="", window_title="", window_icon="", parent=None):
    """
    Displays a confirm dialogue with the given texts, and two buttons, Yes or No

    :param str text: text displayed when confirm dialogue is showed
    :param str informative_text: text displayed under a line under the main text (optional)
    :param str scroll_text: text to display in a scroll bar (optional)
    :param str window_title: title of the confirm dialogue window
    :param str window_icon: title of the icon from icons.flow
    :param QWidget parent: qt object to parent the confirm dialogue to
    :return: True if the save button is pressed, else False
    :rtype: bool
    """
    confirm_dialogue = ScrollableMessageBox(
        text=text,
        informative_text=informative_text,
        scroll_text=scroll_text,
        title=window_title,
        icon=window_icon,
        parent=parent
    )

    return confirm_dialogue.exec_()


def show_message_box(text, informative_text="", window_title="", parent=None):
    """
    Displays an informative message, with an Ok button
    :param str text: text displayed when confirm dialogue is showed
    :param str informative_text: text displayed under a line under the main text (optional)
    :param str window_title: title of the confirm dialogue window
    :param QWidget parent: qt object to parent the confirm dialogue to
    :return: True if the save button is pressed, else False
    :rtype: bool
    """
    from qtpy import QtWidgets
    message_box = QtWidgets.QMessageBox(parent)
    message_box.setText("<font color='orange'><b>{}</b></font>".format(text))
    message_box.setInformativeText(informative_text)
    if not window_title and parent:
        window_title = parent.windowTitle()
    if window_title:
        message_box.setWindowTitle(window_title)
    ok_button = QtWidgets.QPushButton("Ok")
    message_box.setDefaultButton(ok_button)

    return message_box.exec_()


class ScrollableMessageBox(QtWidgets.QDialog):
    def __init__(self, text="", informative_text="", scroll_text="", title="", icon="", parent=None):
        super().__init__(parent)

        self.setWindowTitle(title)
        if icon:
            self.setWindowIcon(resources.get_icon(("icons.flow", icon)))
        self.resize(400, 300)

        # Main layout
        layout = QtWidgets.QVBoxLayout(self)

        # Add the main text
        main_label = QtWidgets.QLabel(text)
        main_label.setWordWrap(True)
        main_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(main_label)

        # Add the informative text
        if informative_text:
            informative_text_label = QtWidgets.QLabel(informative_text)
            informative_text_label.setWordWrap(True)
            informative_text_label.setStyleSheet("color: gray; font-size: 12px;")
            layout.addWidget(informative_text_label)

        # Scrollable area (for additional content, if needed)
        scroll_area = QtWidgets.QScrollArea(self)
        scroll_area.setWidgetResizable(True)

        # Scrollable content
        scrollable_content = QtWidgets.QWidget()
        scroll_layout = QtWidgets.QVBoxLayout(scrollable_content)

        scroll_label = QtWidgets.QLabel(
            scroll_text
        )
        scroll_label.setWordWrap(True)
        scroll_layout.addWidget(scroll_label)

        scroll_area.setWidget(scrollable_content)
        layout.addWidget(scroll_area)

        # Buttons (OK and Cancel)
        button_layout = QtWidgets.QHBoxLayout()
        cancel_button = QtWidgets.QPushButton("Cancel")
        ok_button = QtWidgets.QPushButton("OK")
        cancel_button.setStyleSheet("background-color:{}".format(color.ERROR_COLOR))
        cancel_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
        ok_button.setStyleSheet("background-color:{}".format(color.VALID_COLOR))
        ok_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(ok_button)

        layout.addLayout(button_layout)

        # Connect button signals
        ok_button.clicked.connect(self.accept)  # Close dialog with QDialog.Accepted
        cancel_button.clicked.connect(self.reject)  # Close dialog with QDialog.Rejected
