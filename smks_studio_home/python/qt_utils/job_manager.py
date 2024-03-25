from qtpy import QtWidgets, QtCore, QtGui
from qt_utils.collapsible_widget import CollapsibleWidget
from kabaret.app import resources
from functools import partial


class JobManagerWindow(QtWidgets.QDialog):

    """
    Window handling messages from ended jobs
    Jobs are added via the add_job method, wich is called in:
    smks_kabaret.app.ui.gui.widgets.main_window.SmksWindowManager.show_finished_jobs

    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._close_timer = QtCore.QTimer(self)

        self.setWindowTitle("Job Manager")
        self.setWindowIcon(resources.get_icon(("icons.flow", "clipboard")))
        self.sections = {}
        self.messages_labels = []
        self.setLayout(QtWidgets.QVBoxLayout())
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout()
        self.main_widget.setLayout(self.main_layout)
        self.scroll_area = QtWidgets.QScrollArea()
        self.scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.main_widget)
        self.scroll_area.setStyleSheet("QScrollArea { background: palette(window) }")

        self.ok_button = QtWidgets.QPushButton("OK")
        self.ok_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
        self.ok_button.setMaximumHeight(30)
        self.ok_button.clicked.connect(self.close)

        self.layout().addWidget(self.scroll_area)
        self.layout().addWidget(self.ok_button)

    def add_job(self, job_data):
        section = job_data["section"]
        title = job_data["title"]
        status = job_data["status"]
        message = job_data["message"]
        details = job_data["details"]
        date = job_data["date"]

        def copy_text_button_clicked(button, text):
            from smks_studio.utils import clipboard

            button.setIcon(QtGui.QIcon())
            button.setText("Copied !")
            doc = QtGui.QTextDocument()
            doc.setHtml(text)
            clipboard.copy(
                doc.toMarkdown() + "\n```python\n" + details + "```"
            )

        section_layout = self.get_section_layout(section)

        content_widget = QtWidgets.QWidget()
        content_widget.setLayout(QtWidgets.QVBoxLayout())
        horizontal_layout = QtWidgets.QHBoxLayout(content_widget)
        horizontal_layout.addItem(
            QtWidgets.QSpacerItem(0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        )

        message_label = QtWidgets.QLabel()
        message_label.setText(date + "<br>" + message)

        message_scroll = QtWidgets.QScrollArea()
        message_scroll.setWidgetResizable(True)
        message_scroll.setWidget(message_label)
        message_scroll.setStyleSheet("QScrollArea { background: palette(window) }")

        copy_text_button = QtWidgets.QPushButton()
        copy_text_button.setIcon(resources.get_icon(("icons.gui", "copy-document")))
        copy_text_button.setToolTip("Copy")
        copy_text_button.clicked.connect(partial(copy_text_button_clicked, copy_text_button, message))

        content_widget.layout().addWidget(message_scroll)
        content_widget.layout().addLayout(horizontal_layout)
        horizontal_layout.addWidget(copy_text_button)

        collapsible = CollapsibleWidget(title, content_widget, status)
        collapsible.collapsed.connect(self.auto_size)
        collapsible.expanded.connect(self.auto_size)

        section_layout.insertWidget(section_layout.count() - 1, collapsible)

        self.auto_size()

    def get_section_layout(self, section_title):
        section = self.sections.get(section_title)
        if section:
            return section
        else:
            layout = QtWidgets.QVBoxLayout()
            label = QtWidgets.QLabel()
            label.setAlignment(QtCore.Qt.AlignCenter)
            label.setText(section_title)
            label.setTextFormat(QtCore.Qt.RichText)
            label.setWordWrap(True)
            label.setTextInteractionFlags(
                QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard
                | QtCore.Qt.LinksAccessibleByMouse
            )
            label.setOpenExternalLinks(True)
            self.messages_labels.append(label)
            layout.addWidget(label)
            layout.addItem(
                QtWidgets.QSpacerItem(0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            )
            self.main_layout.addLayout(layout)
            self.sections[section_title] = layout
            return layout

    def auto_size(self):
        try:
            screen = self.windowHandle().screen()
            desktop_geometry = screen.availableGeometry()
        except AttributeError:
            desktop_geometry = QtCore.QRect(0, 0, 1920, 1080)

        size = QtCore.QSize(0, 0)

        self.setMinimumSize(200, 100)
        self.setMaximumSize(desktop_geometry.width()/2, desktop_geometry.height()/2)
        margins = self.main_layout.contentsMargins()

        for key, layout in self.sections.items():
            for i in range(layout.count()):
                child = layout.itemAt(i).widget()
                if child and child.isVisible():
                    size.setWidth(max([child.sizeHint().width(), size.width()]))
                    size.setHeight(size.height() + child.sizeHint().height() + layout.spacing())

        size.setHeight(size.height() + self.ok_button.sizeHint().height() + margins.top() * 2 + 50)
        size.setWidth(size.width() + margins.left() + margins.right())
        self.resize(size)

    def showEvent(self, event):
        super().showEvent(event)
        self.auto_size()
