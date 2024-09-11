import functools
import logging
import os
from collections import OrderedDict

from six import string_types as basestring

from qtpy import QtWidgets, QtCore, QtGui

from third_party import install_kabaret_fbp

from kabaret.flow_button_pages.button_home import IconChoice, ColorChoice
from kabaret.flow_button_pages.ui import ButtonHomePage
from .utils.flow_layout import FlowLayout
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

    def __init__(self, home_page, name, info, button_size=100, default_thumbnail=None):
        super(ProjectButton, self).__init__(home_page)
        self.home_page = home_page
        self.name = name
        self.info = info

        layout = QtWidgets.QVBoxLayout()
        self.setLayout(layout)
        layout.setContentsMargins(2, 2, 2, 10)
        layout.setSpacing(2)

        thumbnail_width = button_size*0.9
        status_width = button_size*0.1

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

        self.setStyleSheet("QPushButton {border-bottom: 5px solid %s;"
                           "border-bottom-right-radius:0; border-bottom-left-radius:0;} " % color)
        self.setFixedSize(button_size, button_size)
        self.customContextMenuRequested[QtCore.QPoint].connect(self.on_context_menu)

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

    def on_context_menu(self, pos):
        m = QtWidgets.QMenu(self)
        m.addAction('Configure', self.goto_settings)
        m.exec_(self.mapToGlobal(pos))

    def get_settings_object(self):
        try:
            return self.home_page.get_home().projects_settings.get_project_settings(self.name)
        except Exception:
            return dict()

    def goto_settings(self):
        settings = self.get_settings_object()
        self.home_page.page.goto(settings.oid())

    def goto_project(self):
        self.home_page.page.goto('/' + self.name)


class SmksProjectButton(ProjectButton):
    
    def on_context_menu(self, pos):
        ui_config = self.home_page.session.cmds.Flow.get_object_ui(self.home_page.oid)
        if ui_config.get('editable', False):
            return super(SmksProjectButton, self).on_context_menu(pos)


class SmksButtonHomePage(ButtonHomePage):

    def __init__(self, host, session):
        super(SmksButtonHomePage, self).__init__(host, session)
        self.shadow = None
        self.projects_list = None
        self.current_status = None
        self.menu_layout = QtWidgets.QVBoxLayout()
        self._filter_edit = QtWidgets.QLineEdit(self)
        self.project_buttons = dict()  # type: dict[str, list[ProjectButton]]
        self.normal_font = QtGui.QFont(self.font())
        self.normal_font.setPointSize(int(self.normal_font.pointSize() * 1.25))

        self.highlithed_font = QtGui.QFont(self.normal_font)
        self.highlithed_font.setBold(True)
        self._filter_edit.editingFinished.connect(self.update_buttons_visibility)
        self._action_oids = []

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

    def get_actions(self):
        if self.actions():
            return self.actions()
        relations, mapped_names = self.session.cmds.Flow.ls(
            self.oid,
            show_hidden=False,
            context='Flow.details'
        )

        result = []
        self._action_oids = []

        for (child_oid, name, relation_type, is_action, is_map, ui_config) in relations:
            if is_action:
                text = ui_config.get('label')
                if text is None:
                    text = ' '.join(name.split('_'))
                    text = text.title()
                action = QtWidgets.QAction(text, self)
                self.addAction(action)
                icon = ui_config.get('icon', 'object')
                if icon:
                    icon = icon if not isinstance(icon, basestring) else ('icons.flow', icon)
                    try:
                        icon = resources.get_icon(icon, self)
                    except resources.NotFoundError:
                        pass
                    else:
                        action.setIcon(icon)
                tooltip = ui_config.get('tooltip')
                if tooltip:
                    action.setToolTip(tooltip)
                    action.setStatusTip(tooltip)
                action.triggered.connect(functools.partial(self.page.show_action_dialog, child_oid))
                result.append(action)
                self._action_oids.append(child_oid)
        return result

    def on_touch_event(self, oid):
        if not self.oid:
            return
        if not oid.startswith(self.oid):
            return
        if any(a_oid in oid for a_oid in self._action_oids):
            return
        self.refresh_content()

    def refresh_buttons(self):
        home_settings = self.get_home().home_settings
        default_thumbnail = home_settings.default_thumbnail.get()

        projects_infos = self._get_project_infos()
        self.project_buttons = OrderedDict()
        try:
            desktop_geometry = QtWidgets.QApplication.instance().desktop().availableGeometry()
        except:
            button_width = 175
        else:
            button_width = min(desktop_geometry.width() * 0.1, 175)

        if projects_infos:
            self.project_buttons['Your WIP'] = []
            self.project_buttons['WIP'] = []

        for name, info in projects_infos:
            status = info['category']
            try:
                b = SmksProjectButton(self, name, info, button_width, default_thumbnail)
            except Exception as e:
                logging.getLogger("kabaret.smks_studio").error(str(e))
                continue
            b.setVisible(False)
            if status not in self.project_buttons:
                self.project_buttons[status] = []
            self.project_buttons[status].append(b)

    def _build_all(self):
        main_layout = QtWidgets.QHBoxLayout()

        vlo = QtWidgets.QVBoxLayout()

        menu = QtWidgets.QFrame()
        menu.setObjectName("ProjectMenu")
        menu.setLayout(self.menu_layout)
        menu.setMinimumWidth(200)
        menu.setMaximumWidth(300)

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
        self.menu_layout.addWidget(title_label)

        vlo.addWidget(self._filter_edit)

        area = QtWidgets.QScrollArea(self)
        area.setSizePolicy(
            QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding
        )
        area.setWidgetResizable(True)
        self.projects_list = QtWidgets.QWidget(self)
        area.setWidget(self.projects_list)

        projects_layout = FlowLayout()
        projects_layout.setContentsMargins(0, 0, 0, 0)
        projects_layout.setSpacing(10)
        self.projects_list.setLayout(projects_layout)

        vlo.addWidget(area)

        actions_layout = QtWidgets.QVBoxLayout()

        for action in self.get_actions():
            button = QtWidgets.QPushButton(action.icon(), action.text(), self)
            button.clicked.connect(action.trigger)
            actions_layout.addWidget(button)

        left_layout = QtWidgets.QVBoxLayout()
        left_layout.addWidget(menu, 50)
        left_layout.addLayout(actions_layout, 50)

        main_layout.addLayout(left_layout, 15)
        main_layout.addLayout(vlo, 70)

        self.setLayout(main_layout)

        self.refresh_content()

    def show_users(self):
        self.page.goto('/Home/users')

    def change_current_status(self, label):
        if self.current_status:
            self.current_status.setStyleSheet("")
            self.current_status.setFont(self.normal_font)

        self.current_status = label
        self.current_status.setStyleSheet('color:palette(highlight)')
        self.current_status.setFont(self.highlithed_font)

        self.update_buttons_visibility()

    def update_buttons_visibility(self):
        filter = self._filter_edit.text().lower()

        current_status = self.current_status.text()
        for status, buttons in self.project_buttons.items():
            visible = current_status == status
            for button in buttons:
                button.setVisible(visible and filter in button.name.lower())

    def refresh_content(self):
        while self.menu_layout.count() > 1:
            item = self.menu_layout.takeAt(self.menu_layout.count()-1)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.refresh_buttons()

        layout = self.projects_list.layout()
        # Clear all layout items (including spacing stuff)
        li = layout.takeAt(0)
        while li is not None:
            w = li.widget()
            if w:
                w.setVisible(False)
            li = layout.takeAt(0)

        if not self.project_buttons:
            welcome = '''
                    <H2>Welcome !</H2>
                    It looks like you have no Project yet.<br>
                    Please click on <b>"Create Project"</b> to create one
                    '''
            l = QtWidgets.QLabel(welcome, self)

            layout.addWidget(l)
            self.menu_layout.addStretch()
            return

        labels = []
        for status in self.project_buttons:
            if not self.project_buttons[status]:
                continue
            label = StatusLabel(status)
            label.setIndent(40)
            label.setFont(self.normal_font)
            self.menu_layout.addWidget(label)
            label.setCursor(QtCore.Qt.PointingHandCursor)
            label.clicked.connect(functools.partial(self.change_current_status, label))
            labels.append(label)

        self.current_status = labels[0]

        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.menu_layout.addStretch()

        self.current_status.setFont(self.highlithed_font)
        self.current_status.setStyleSheet('color:palette(highlight)')

        for status, buttons in self.project_buttons.items():
            print(status)
            for button in buttons:
                print(button.name)
                layout.addWidget(button)
        self.update_buttons_visibility()

    def build(self):
        self.setParent(None)
        self._build_all()

    def showEvent(self, event):
        super().showEvent(event)
        # REMOVE ADDITIONAL STRETCH
        self.parentWidget().layout().setContentsMargins(0, 0, 0, 0)
        while self.parentWidget().layout().count() > 1:
            self.parentWidget().layout().takeAt(self.parentWidget().layout().count() - 1)

    def on_goto_settings(self):
        self.get_home().use_custom_page.set(False)
        self.page.goto(None)
