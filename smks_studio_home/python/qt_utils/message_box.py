"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
from qtpy import QtWidgets, QtCore


class MessageBox(QtWidgets.QDialog):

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

        super(MessageBox, self).__init__(parent)

        self._original_pos = QtCore.QPoint()
        self._lock_move = True
        self._messages = []

        self.setWindowTitle(title)
        self._message_box = QtWidgets.QMessageBox(icon, title, text, buttons, None)
        self._message_box.setVisible(False)
        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.setLayout(self.main_layout)

        self._scroll_area = QtWidgets.QScrollArea(self)
        self._scroll_area.setStyleSheet("QScrollArea { background: palette(window) }")

        self._detail_scroll_area = QtWidgets.QScrollArea(self)
        self._detail_scroll_area.setStyleSheet("QScrollArea { background: palette(window) }")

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

        self._message_box.accepted.connect(self.accept)
        self._message_box.rejected.connect(self.reject)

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

    def auto_size(self):
        try:
            screen = self.windowHandle().screen()
            desktop_geometry = screen.availableGeometry()
        except AttributeError:
            desktop_geometry = QtCore.QRect(0, 0, 1920, 1080)

        self.setMinimumSize(200, 100)
        self.setMaximumSize(desktop_geometry.width()/2, desktop_geometry.height()/2)

        message = self.message_lbl.text()
        self.message_lbl.setWordWrap(False)
        detail_size = self.detail.sizeHint()
        text_size = self.message_lbl.sizeHint()

        size = QtCore.QSize()
        size.setHeight(25 + detail_size.height() + text_size.height())
        width = 25 + max(detail_size.width(), text_size.width())
        if '<ul>' in message:
            width += 50
        size.setWidth(width)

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
        size.setHeight(max(
            60+self.message_lbl.sizeHint().height(),
            size.height()
        ))
        size.setWidth(max(
            30+self.message_lbl.sizeHint().width(),
            size.width()
        ))
        self.resize(size)

    def resizeEvent(self, e):
        super(MessageBox, self).resizeEvent(e)
        #  30 is an arbitrary number for scrollbar with
        self.message_lbl.setMinimumWidth(self._scroll_area.width()-30)
        self.message_lbl.setMaximumWidth(self._scroll_area.width()*1.1)

    def moveEvent(self, event):
        super(MessageBox, self).moveEvent(event)

    def update_text(self):
        message = "<style>" \
                  "strong { color: white };" \
                  "</style>" + "<br/>----------<br/>".join(self._messages)
        self.message_lbl.setText(message)
        self.message_lbl.adjustSize()
        self.auto_size()

    def setText(self, message):
        self._messages = []
        self.addText(message)

    def addText(self, message):
        if message:
            self._messages.append(message)
        self.update_text()

    def setDetailedText(self, text):
        self.detail.setText(text)
        self.detail.adjustSize()
        self._detail_scroll_area.setVisible(len(text) > 0)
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
        super(MessageBox, self).showEvent(event)
        self.auto_size()
        self._original_pos = self.pos()
        self._lock_move = False

    def exec_(self):
        self.setResult(self.Rejected)
        return super(MessageBox, self).exec_()

    def setStandardButtons(self, buttons):
        self._message_box.setStandardButtons(buttons)

        while self.buttons_layout.count():
            item = self.buttons_layout.takeAt(0)
            widget = item.widget()
            widget.setParent(None)
            widget.deleteLater()

        for _btn in self._message_box.buttons():
            btn = QtWidgets.QPushButton(_btn.text(), self)
            self.buttons_layout.addWidget(btn)
            role = self._message_box.buttonRole(_btn)
            if role == self._message_box.AcceptRole:
                btn.clicked.connect(self.accept)
            if role == self._message_box.RejectRole:
                btn.clicked.connect(self.reject)
