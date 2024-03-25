from qtpy import QtWidgets, QtCore, QtGui
from kabaret.app import resources


class Header(QtWidgets.QWidget):
    """
    Header class for collapsible group
    """
    expanded = QtCore.Signal()
    collapsed = QtCore.Signal()

    def __init__(self, name, content_widget, info=""):
        """
        :param str name: name of header
        :param QtWidgets.QWidget content_widget: widget that will be collapsed
        """
        super(Header, self).__init__()
        self.content = content_widget
        self.expand_pixmap = resources.get_pixmap("icons.flow", "down_triangular_arrow").scaled(
            QtCore.QSize(10, 10), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation
        )
        self.collapse_pixmap = resources.get_pixmap("icons.flow", "play").scaled(
            QtCore.QSize(10, 10), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation
        )
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self._check_box = None

        stacked = QtWidgets.QStackedLayout(self)
        stacked.setStackingMode(QtWidgets.QStackedLayout.StackAll)
        background = QtWidgets.QLabel()
        background.setStyleSheet("QLabel{ background-color: rgb(93, 93, 93); border-radius:2px}")

        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(widget)

        self.icon = QtWidgets.QLabel()
        self.icon.setPixmap(self.collapse_pixmap)

        layout.addWidget(self.icon)
        layout.setContentsMargins(11, 0, 11, 0)

        self.label = QtWidgets.QLabel(name)
        self.info_label = None
        layout.addWidget(self.label)
        layout.addItem(QtWidgets.QSpacerItem(0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding))
        if info:
            self.info_label = QtWidgets.QLabel()
            self.info_label.setText(info)
            layout.addWidget(self.info_label)
        stacked.addWidget(widget)
        stacked.addWidget(background)
        background.setMinimumHeight(layout.sizeHint().height() * 1.5)

    @property
    def check_box(self):
        return self._check_box

    def mousePressEvent(self, *args):
        """
        Handle mouse events, call the function to toggle groups
        """
        self.expand() if not self.content.isVisible() else self.collapse()

    def expand(self):
        self.content.setVisible(True)
        self.icon.setPixmap(self.expand_pixmap)
        self.expanded.emit()

    def collapse(self):
        self.content.setVisible(False)
        self.icon.setPixmap(self.collapse_pixmap)
        self.collapsed.emit()

    def is_expanded(self):
        return self.content.isVisible()

    def _toggle(self):
        self.content.setEnabled(self._check_box.isChecked())
        self.label.setEnabled(self._check_box.isChecked())

    def sizeHint(self):
        width = self.label.fontMetrics().boundingRect(self.label.text()).width()
        height = super().sizeHint().height()
        if self.info_label:
            width += self.info_label.fontMetrics().boundingRect(self.info_label.text()).width()
        width += 20
        return QtCore.QSize(width, height)


class CollapsibleWidget(QtWidgets.QWidget):
    """
    Class for creating a collapsible group
    """
    def __init__(self, name, collapsed_widget, info="", color_background=False, expanded=False):
        """
        Container Class Constructor to initialize the object
        :param str name: Name for the header
        :param bool color_background: if true, colors the background lighter like in maya
        :param str info: adds a label on the right side of the header with the given string
        :param bool expanded: state of the Collapsible widget when initialized, True will expand it, else collapse it
        """
        super(CollapsibleWidget, self).__init__()
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._content_widget = collapsed_widget
        if color_background:
            self._content_widget.setStyleSheet(".QWidget{background-color: rgb(73, 73, 73); "
                                               "margin-left: 2px; margin-right: 2px}")

        self._header_widget = Header(name, self._content_widget, info)
        layout.addWidget(self._header_widget)
        layout.addWidget(self._content_widget)
        self.setLayout(layout)

        # assign header methods to instance attributes so they can be called outside of this class
        self.expanded = self._header_widget.expanded
        self.collapsed = self._header_widget.collapsed

        self.collapse = self._header_widget.collapse
        self.expand = self._header_widget.expand
        self.toggle = self._header_widget.mousePressEvent
        self.is_expanded = self._header_widget.is_expanded

        if expanded:
            self.expand()
        else:
            self.collapse()

    @property
    def content_widget(self):
        return self._content_widget

    @property
    def header_widget(self):
        return self._header_widget

    def sizeHint(self):
        size = self._header_widget.sizeHint()
        if self.content_widget.isVisible():
            size.setHeight(size.height() + self.content_widget.sizeHint().height())
            size.setWidth(max([size.width(), self.content_widget.sizeHint().width()]))
        return size
