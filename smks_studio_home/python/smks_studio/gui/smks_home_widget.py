import os
from collections import OrderedDict

from qtpy import QtWidgets, QtCore, QtGui

from third_party import install_kabaret_fbp

from kabaret.flow_button_pages.button_home import IconChoice, ColorChoice
from kabaret.flow_button_pages.ui import ButtonHomePage
from kabaret.app.ui.gui.widgets.flow.flow_view import CustomPageWidget, QtWidgets, QtCore, QtGui
from kabaret.app.ui.gui.widgets.flow_layout import FlowLayout
from kabaret.app import resources


class Cache(object):

    SETTINGS_KEY = "Home/cache"
    PATH = None

    @classmethod
    def get(cls, filename):
        if not cls.PATH:
            cls.init()
        return os.path.join(cls.PATH, filename)

    @classmethod
    def init(cls):
        import tempfile

        settings = QtCore.QSettings()

        cls.PATH = settings.value(cls.SETTINGS_KEY)
        if not cls.PATH or not os.path.isdir(cls.PATH):
            cls.PATH = tempfile.mkdtemp(suffix="SMKS_HOME_CACHE")
            settings.setValue(cls.SETTINGS_KEY, cls.PATH)


class StatusLabel(QtWidgets.QLabel):

    clicked = QtCore.Signal()

    def __init__(self, *args, **kwargs):
        super(StatusLabel, self).__init__(*args, **kwargs)

    def mouseReleaseEvent(self, event):
        self.clicked.emit()


class ProjectButton(QtWidgets.QPushButton):
    image_missing = None

    @classmethod
    def get_default_thumbnail(cls):
        return resources.get(
            'icons.fbp', '{}-{}'.format(
                IconChoice.default(),
                ColorChoice.default(),
            )
        )

    @classmethod
    def get_missing_pixmap(cls):
        if not cls.image_missing:
            image_path = cls.get_default_thumbnail()
            cls.image_missing = QtGui.QPixmap(image_path).scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding)
            cls.scaled_image_missing = cls.image_missing.scaled(200, 200, QtCore.Qt.KeepAspectRatioByExpanding)
        return cls.image_missing

    def __init__(self, home_page, name, info, button_height=100, default_thumbnail=None):
        super(ProjectButton, self).__init__(home_page)
        self.home_page = home_page
        self.name = name
        self.info = info

        layout = QtWidgets.QVBoxLayout()
        self.setLayout(layout)
        layout.setContentsMargins(2, 2, 2, 10)
        layout.setSpacing(2)

        desktop_geometry = QtWidgets.QApplication.instance().desktop().availableGeometry()
        thumbnail_width = desktop_geometry.width()*0.07
        status_width = desktop_geometry.width()*0.01

        settings = self.get_settings_object()
        settings = settings.as_dict()
        thumbnail = settings.get('thumbnail')
        color = settings.get('color') or "#568978"

        status = info.get('status', 'NSY')
        if status:
            if status == 'Archived':
                status = 'OOP'
            self.status_pict = resources.get('icons.status', status)
            self.status_pict = QtGui.QPixmap(self.status_pict).scaled(status_width, status_width,
                                                                      QtCore.Qt.KeepAspectRatioByExpanding,
                                                                      QtCore.Qt.SmoothTransformation)

        if not thumbnail:
            thumbnail = default_thumbnail
        if isinstance(thumbnail, (tuple, list)):
            try:
                thumbnail = resources.get(*thumbnail)
            except (TypeError, resources.NotFoundError, resources.ResourcesError):
                pass

        if not thumbnail or not os.path.isfile(thumbnail):
            self.thumbnail = self.get_missing_pixmap()
        else:
            cached = Cache.get(os.path.basename(thumbnail))
            if os.path.isfile(cached):
                self.thumbnail = QtGui.QPixmap(cached)
            else:
                self.thumbnail = QtGui.QPixmap(thumbnail)
                self.thumbnail.scaled(256, 256, QtCore.Qt.KeepAspectRatioByExpanding,
                                      QtCore.Qt.SmoothTransformation).save(cached)
        self.scaled_thumbnail = self.thumbnail.scaled(QtCore.QSize(thumbnail_width, thumbnail_width),
                                                      QtCore.Qt.KeepAspectRatioByExpanding,
                                                      QtCore.Qt.SmoothTransformation)

        self.thumbnail_lbl = QtWidgets.QLabel(self)
        self.separator = QtWidgets.QFrame(self)
        self.title_lbl = QtWidgets.QLabel(self)
        self.status_lbl = QtWidgets.QLabel(self)

        self.thumbnail_lbl.setPixmap(self.scaled_thumbnail)
        self.thumbnail_lbl.setFixedSize(thumbnail_width, thumbnail_width)

        self.separator.setLineWidth(1)
        self.separator.setMidLineWidth(3)
        self.separator.setFrameStyle(QtWidgets.QFrame.HLine | QtWidgets.QFrame.Plain)
        self.separator.setMinimumSize(thumbnail_width*0.75, 3)
        self.separator.setMaximumSize(thumbnail_width*0.9, 5)

        tooltip = "<font color='#FED0AF' style='font-weight:bold;'>%s</font>" % name
        self.setToolTip(tooltip)
        if len(name) > 20:
            name = name[:20] + '...'
        self.title_lbl.setText(name)
        font = self.font()
        font.setPointSize(font.pointSize()*1.2)
        font.setBold(True)
        self.title_lbl.setFont(font)
        self.title_lbl.setMaximumHeight(thumbnail_width*0.5)

        self.status_lbl.setPixmap(self.status_pict)
        self.status_lbl.setFixedSize(status_width, status_width)

        layout.addWidget(self.thumbnail_lbl, 80, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.separator, 2, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.title_lbl, 20, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.status_lbl, 5, alignment=QtCore.Qt.AlignCenter)

        self.clicked.connect(self.goto_project)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.on_context_menu)
        self.setMinimumSize(layout.minimumSize())
        self.setStyleSheet("QPushButton {border-bottom: 5px solid %s;"
                           "border-bottom-right-radius:0; border-bottom-left-radius:0;} " % color)

    def resizeEvent(self, event):
        orig_size = self.thumbnail.size()
        w = min(orig_size.width(), self.width()*0.8)
        h = w * orig_size.height() / (orig_size.width()+1)
        if h > self.height() * 0.5:
            h = self.height() * 0.5
            w = h * orig_size.width() / orig_size.height()
        self.scaled_thumbnail = self.thumbnail.scaled(w, h,  QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
        self.thumbnail_lbl.setPixmap(self.scaled_thumbnail)
        self.thumbnail_lbl.setFixedSize(self.scaled_thumbnail.size())
        super(ProjectButton, self).resizeEvent(event)

    def on_context_menu(self):
        m = QtWidgets.QMenu(self)
        m.addAction('Configure', self.goto_settings)
        m.exec_(QtGui.QCursor.pos())

    def get_settings_object(self):
        return self.home_page.get_home().projects_settings.get_project_settings(self.name)

    def goto_settings(self):
        settings = self.get_settings_object()
        self.home_page.page.goto(settings.oid())

    def goto_project(self):
        self.home_page.page.goto('/' + self.name)


class SmksProjectButton(ProjectButton):
    
    def on_context_menu(self):
        ui_config = self.home_page.session.cmds.Flow.get_object_ui(self.home_page.oid)
        if ui_config.get('editable', False):
            return super(SmksProjectButton, self).on_context_menu()


class SmksButtonHomePage(ButtonHomePage):

    def __init__(self, host, session):
        super(SmksButtonHomePage, self).__init__(host, session)
        self.shadow = None
        self.projects_list = None
        self.current_status = None
        self.project_buttons = dict()
        self.normal_font = QtGui.QFont(self.font())
        self.normal_font.setPointSize(int(self.normal_font.pointSize() * 1.25))

        self.highlithed_font = QtGui.QFont(self.normal_font)
        self.highlithed_font.setBold(True)

    def _get_project_infos(self):
        flow_actor = self.session.get_actor('Flow')
        user = self.session.cmds.Flow.current_user()

        result = []

        user_projects = dict(flow_actor.get_user_projects())
        projects = flow_actor.get_projects_info()

        for name, info in projects:
            if not user['is_manager']:
                if name not in user_projects:
                    continue
            else:
                if info['status'] == 'WIP' and name in user_projects:
                    info_copy = info.copy()
                    info_copy['category'] = 'Your WIP'
                    result.append((name, info_copy))
            info_copy = info.copy()
            info_copy['category'] = 'ALL'
            result.append((name, info_copy))
            info['category'] = info['status']
            result.append((name, info))
        return result

    def _build_all(self):
        import functools
        main_layout = self.layout()
        main_layout.setContentsMargins(5, 5, 15, 5)
        main_layout.setSpacing(10)
        vlo = QtWidgets.QVBoxLayout()

        menu = QtWidgets.QFrame()
        menu.setObjectName("ProjectMenu")
        menu_layout = QtWidgets.QVBoxLayout()
        menu.setLayout(menu_layout)
        menu.setMinimumWidth(150)
        menu.setMaximumWidth(350)

        menu.setStyleSheet("QFrame#ProjectMenu {background: rgb(25,30,30); margin-right:6px; border: 1px solid black; border-left: none;}")
        self.shadow = QtWidgets.QGraphicsDropShadowEffect()
        self.shadow.setOffset(4, 0)
        self.shadow.setBlurRadius(3)
        self.shadow.setColor(QtGui.QColor(10,10,10,150))
        menu.setGraphicsEffect(self.shadow)
        menu.setAutoFillBackground(True)
        menu.setAttribute(QtCore.Qt.WA_StyledBackground)

        title_label = QtWidgets.QLabel("Projects")
        font = QtGui.QFont(self.font())
        font.setPointSize(int(font.pointSize()*1.75))
        title_label.setFont(font)
        menu_layout.addWidget(title_label)

        projects_infos = self._get_project_infos()
        self.project_buttons = OrderedDict()
        desktop_geometry = QtWidgets.QApplication.instance().desktop().availableGeometry()
        button_width = desktop_geometry.width()*0.11

        if projects_infos:
            area = QtWidgets.QScrollArea(self)
            area.setWidgetResizable(True)
            self.projects_list = QtWidgets.QWidget(self)
            layout = FlowLayout()
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(10)
            self.projects_list.setLayout(layout)
            area.setWidget(self.projects_list)

            home_settings = self.get_home().home_settings
            default_thumbnail = home_settings.default_thumbnail.get()
            self.project_buttons['Your WIP'] = []
            self.project_buttons['WIP'] = []

            for name, info in projects_infos:
                status = info['category']
                b = SmksProjectButton(self, name, info, button_width, default_thumbnail)
                b.setFixedWidth(button_width)
                b.setVisible(False)
                if status not in self.project_buttons:
                    self.project_buttons[status] = []
                self.project_buttons[status].append(b)

            labels = []
            for status in self.project_buttons:
                if not self.project_buttons[status]:
                    continue
                label = StatusLabel(status)
                label.setIndent(40)
                label.setFont(self.normal_font)
                menu_layout.addWidget(label)
                label.clicked.connect(functools.partial(self.change_current_status, label))
                labels.append(label)

            self.current_status = labels[0]

            self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(self.on_context_menu)
            vlo.addWidget(area)
        else:
            welcome = '''
            <H2>Welcome !</H2>
            It looks like you have no Project yet.<br>
            You can edit the <b>settings</b> to create one:
            '''
            l = QtWidgets.QLabel(welcome, self)
            b = QtWidgets.QPushButton('Edit Settings...')
            b.clicked.connect(self.on_goto_settings)

            vlo.addWidget(l)
            vlo.addWidget(b)

        menu_layout.addStretch()
        main_layout.addWidget(menu, 25)
        main_layout.addLayout(vlo, 70)

    def show_users(self):
        self.page.goto('/Home/users')

    def on_context_menu(self):
        ui_config = self.session.cmds.Flow.get_object_ui(self.oid)
        if ui_config.get('editable', False):
            m = QtWidgets.QMenu()
            m.addAction('Admin...', self.on_goto_settings)
            m.addAction('Show Users', self.show_users)
            m.exec_(QtGui.QCursor.pos())

    def change_current_status(self, label):
        if self.current_status:
            self.current_status.setStyleSheet("")
            self.current_status.setFont(self.normal_font)
        self.current_status = label
        self.refresh_content()

    def refresh_content(self):
        self.parentWidget().layout().setContentsMargins(0,0,0,0)
        if self.parentWidget().layout().count() > 1:
            self.parentWidget().layout().takeAt(self.parentWidget().layout().count()-1)
        if not self.project_buttons:
            return

        self.current_status.setFont(self.highlithed_font)
        self.current_status.setStyleSheet('color:palette(highlight)')

        layout = self.projects_list.layout()
        # Clear all layout items (including spacing stuff)
        li = layout.takeAt(0)
        while li is not None:
            w = li.widget()
            if w:
                w.setVisible(False)
            li = layout.takeAt(0)

        if self.current_status.text() == "All":
            for status, buttons in self.project_buttons.items():
                for button in buttons:
                    layout.addWidget(button)
                    button.setVisible(True)
        else:
            for button in self.project_buttons[self.current_status.text()]:
                layout.addWidget(button)
                button.setVisible(True)

    def build(self):
        self.setParent(None)
        self.setLayout(QtWidgets.QHBoxLayout())
        self._build_all()

    def showEvent(self, event):
        super(SmksButtonHomePage, self).showEvent(event)
        self.refresh_content()
