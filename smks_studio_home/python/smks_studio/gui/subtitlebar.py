from qtpy import QtWidgets, QtCore


from kabaret.app import resources
from kabaret.app.ui.gui.widgets.main_window import DockTitleBar


class CustomTitleBar(DockTitleBar):

    def __init__(self, main_window_manager, dock, view):
        self.title_lbl = None
        self.maximize_butt = None
        self.duplicate_btn = None
        self.close_btn = None
        self.main_layout = None
        self.last_window = None
        self.main_widget = QtWidgets.QWidget()
        self.main_widget.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        super(CustomTitleBar, self).__init__(main_window_manager, dock, view)

        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().addWidget(self.main_widget)

        self.layout().setContentsMargins(10, 0, 10, 0)
        dock.setTitleBarWidget(self)

    def install_tools(self):
        if not self.installed:
            if not self.main_layout:
                self.main_layout = QtWidgets.QHBoxLayout(self.main_widget)
                self.main_widget.setLayout(self.main_layout)

            if not self.title_lbl:
                self.title_lbl = QtWidgets.QLabel(self)
                self.duplicate_btn = QtWidgets.QPushButton(self)
                self.duplicate_btn.clicked.connect(self.duplicate_view)
                self.duplicate_btn.setIcon(resources.get_icon(('icons.gui', 'duplicate')))

                self.maximize_butt = QtWidgets.QPushButton(self)
                self.maximize_butt.clicked.connect(self.toggle_maximized)
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'maximize')))

                self.close_btn = QtWidgets.QPushButton(self)
                self.close_btn.clicked.connect(self.parentWidget().close)
                self.close_btn.setIcon(resources.get_icon(('icons.gui', 'remove-button')))

            self.title_lbl.setText(self.parentWidget().windowTitle())

            self.main_layout.addWidget(self.title_lbl, alignment=QtCore.Qt.AlignBottom)
            self.main_layout.addStretch()
            self.main_layout.addWidget(self.maximize_butt, alignment=QtCore.Qt.AlignBottom)
            self.main_layout.addWidget(self.duplicate_btn, alignment=QtCore.Qt.AlignBottom)
            self.main_layout.addWidget(self.close_btn, alignment=QtCore.Qt.AlignBottom)

            if self.last_window:
                self.last_window.setTitleBarWidget(self)

            self.installed = True

    def on_view_title_change(self):
        self.dock.setWindowTitle(self.view.view_title())
        if self.title_lbl:
            self.title_lbl.setText(self.parentWidget().windowTitle())

    def uninstall_tools(self):
        if self.installed:
            child = self.main_layout.takeAt(0)
            while child:
                self.main_layout.removeItem(child)
                child = self.main_layout.takeAt(0)
            self.installed = False
            self.last_window = self.parentWidget()
            if self.last_window:
                self.last_window.setTitleBarWidget(None)

    def sizeHint(self):
        from qtpy import QtCore
        return QtCore.QSize(self.width(), 40)

    def on_floating(self, b):
        if b:
            self.uninstall_tools()
        else:
            self.install_tools()

    def duplicate_view(self):
        if self.view:
            self.view.create_view()

    def toggle_maximized(self):
        if self.maximize_butt:
            if self.mwm._maximised_to_restore:
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'maximize')))
                self.mwm.toggle_maximized_dock(self)
            else:
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'minimize')))
                self.mwm.toggle_maximized_dock(self)
            self.maximize_butt.setText("")
