import os
import getpass

from qtpy.QtGui import QCursor
from qtpy.QtWidgets import QLabel, QPushButton, QApplication

try:
    from importlib import reload
except ImportError:
    from imp import reload

from kabaret.app import resources
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.ui.gui.widgets.session_toolbar import SessionToolBar
from qtpy import QtWidgets, QtGui, QtCore

try:
    from smks_kabaret.app.ui.sound import JobStatusSoundPlayer
    from smks_kabaret.app.ui.sound import VolumeSlider, MuteButton, SoundThemeComboBox
except ImportError:
    JobStatusSoundPlayer = QtCore.QObject
    VolumeSlider = QtWidgets.QSlider
    MuteButton = QtWidgets.QPushButton
    SoundThemeComboBox = QtWidgets.QComboBox

from .style import SmksStyle, StyleDialog
import json


class SmksSessionToolBar(SessionToolBar):

    SUPA_NOTION = "https://www.notion.so/supamonks/Supa-Notion-744e3972730443bcade73ca733b9f346"
    BOOKSTACK = "https://supadocs.supamonks.com/"
    SUPA_NETWORK_DOC = "https://sites.google.com/supamonks.com/workflows/accueil"
    SUPA_DISCORD = "https://discord.gg/armdDJP"
    SUPAMONKS_LETTER = "https://sites.google.com/supamonks.com/supanewsletter/accueil"
    SUPA_TICKET_SUPPORT = "https://www.notion.so/supamonks/Cr-ation-Ticket-a765b064ffc341fb9cd945991a069938"
    SUPA_DISCORD_COMMAND = os.path.expanduser('~/AppData/Local/Discord/Update.exe')

    def __init__(self, session, view_id=None, hidden=False, area=None):
        super(SmksSessionToolBar, self).__init__(session, view_id, hidden, area)
        self.user = None
        self.user_pix = None
        self.setStyleSheet("QSlider::handle:horizontal {"
                           "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e02b2b, stop:1 #8f8f8f);"
                           "}"
                           "QPushButton {"
                           "   border-bottom: none;"
                           "}")
        self.launcher_dialog = None  # lazy init
        self.supa_notion_btn = QtWidgets.QPushButton(self)
        self.supa_docs_btn = QtWidgets.QPushButton(self)
        self.supa_newsletter_btn = QtWidgets.QPushButton(self)
        self.supa_discord_btn = QtWidgets.QPushButton(self)
        self.supa_ticket_support_btn = QtWidgets.QPushButton(self)
        self.launcher_btn = QtWidgets.QPushButton(self)
        self.message_btn = QtWidgets.QPushButton(self)
        self.connect_btn = QtWidgets.QPushButton(self)

        # Licence menu
        # self.licence_btn = QtWidgets.QPushButton(self)

        # Volume panel
        self.mute_btn = MuteButton(self)

        self.volume_slider = VolumeSlider(self)
        self.sound_themes = SoundThemeComboBox(self)

        self.buttons = [
            self.message_btn,
            self.launcher_btn,
            self.supa_notion_btn,
            self.supa_docs_btn,
            self.supa_newsletter_btn,
            self.supa_ticket_support_btn,
            self.supa_discord_btn,
            self.connect_btn
        ]

        self.show_color_dialog_action = QtWidgets.QAction(self)
        self.change_profile_action = QtWidgets.QAction(self)
        self.change_style_action = QtWidgets.QAction(self)
        self.change_css_action = QtWidgets.QAction(self)
        self.change_font_action = QtWidgets.QAction(self)
        self.reset_settings_action = QtWidgets.QAction(self)
        self.save_settings_action = QtWidgets.QAction(self)
        self.load_settings_action = QtWidgets.QAction(self)
        self.reset_settings_action = QtWidgets.QAction(self)

        self.menu = QtWidgets.QMenu(self)

        if os.path.isfile(os.path.realpath(SmksSessionToolBar.SUPA_DISCORD_COMMAND)):
            SmksSessionToolBar.SUPA_DISCORD_COMMAND = os.path.realpath(SmksSessionToolBar.SUPA_DISCORD_COMMAND) + ' --processStart Discord.exe'
        else:
            SmksSessionToolBar.SUPA_DISCORD_COMMAND = ''

        actions = self.actions()
        self.init_btns()

        # User info
        self.icon_lbl = QtWidgets.QLabel(self)
        self.icon_lbl.setProperty("image", True)
        self.insertWidget(actions[0], self.icon_lbl)
        self.update_user_picture()
        label = '<h3>%s</h3>' % getpass.getuser()
        self.user_label.setText(label)

        # Session information
        label = '<h5>%s [%s]</h5>' % (
            self.session.session_name(),
            self.session.cmds.Cluster.get_cluster_name(),
        )
        self.session_id_label.setText(label)

        sep_action = self.insertSeparator(actions[4])
        for button in self.buttons:
            button.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
            self.insertWidget(sep_action, button)

        # volume slider

        self.insertWidget(actions[4], self.mute_btn)
        self.insertWidget(actions[4], self.volume_slider)
        self.insertWidget(actions[4], QLabel())

        self.insertWidget(self.insertSeparator(actions[4]), self.sound_themes)

        self.setMinimumHeight(30)
        self.setMaximumHeight(50)
        message_handler_actor = self.session.get_actor("MessageHandlerActor")
        if message_handler_actor and type(self.volume_slider) != QtWidgets.QSlider:
            message_handler_actor.set_volume(self.volume_slider.value())
            message_handler_actor.set_mute_value(self.mute_btn.is_sound_muted)

    def resizeEvent(self, event):
        size = event.size().height() * 0.8

        for button in self.buttons:
            button.setMaximumSize(size, size)
            button.resize(size, size)
            button.setIconSize(button.icon().actualSize(button.size()*0.65))

        if self.user_pix:
            size = event.size().height() * 0.9
            self.icon_lbl.setPixmap(
                self.user_pix.scaled(size*0.7, size*0.7, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation))
            self.icon_lbl.setMaximumSize(QtCore.QSize(size, size))
            self.icon_lbl.setStyleSheet("border-radius: %dpx;" % int(size*0.33))
        else:
            self.icon_lbl.setVisible(False)
        super(SmksSessionToolBar, self).resizeEvent(event)

    def init_btns(self):
        from smks_kabaret.flow.user import UserType

        size = self.height() * 0.8

        icon = resources.get_icon(('icons.flow', 'supanotion'))
        self.supa_notion_btn.setIcon(icon)
        self.supa_notion_btn.clicked.connect(self.open_supa_notion)
        self.supa_notion_btn.setToolTip("Supa Notion") 

        icon = resources.get_icon(("icons.flow", "supadocs"))
        self.supa_docs_btn.setIcon(icon)
        self.supa_docs_btn.clicked.connect(self.open_bookstack)
        self.supa_docs_btn.setToolTip("Supa Docs")

        icon = resources.get_icon(('icons.gui', 'supamonks_letter'))
        self.supa_newsletter_btn.setIcon(icon)
        self.supa_newsletter_btn.setToolTip("Supamonks letter")
        self.supa_newsletter_btn.clicked.connect(self.open_supa_newsletter)

        icon = resources.get_icon(('icons.gui', 'supa_ticket_support'))
        self.supa_ticket_support_btn.setIcon(icon)
        self.supa_ticket_support_btn.setToolTip("Tickets")
        self.supa_ticket_support_btn.clicked.connect(self.open_supa_ticket_support)

        icon = resources.get_icon(('icons.gui', 'discord'))
        self.supa_discord_btn.setIcon(icon)
        self.supa_discord_btn.clicked.connect(self.open_discord)
        self.supa_discord_btn.setToolTip("Discord")

        icon = resources.get_icon(('icons.gui', 'apps'))
        self.launcher_btn.setIcon(icon)
        self.launcher_btn.clicked.connect(self.open_launcher)
        self.launcher_btn.setToolTip("Applications")

        icon = resources.get_icon(('icons.gui', 'user'))
        self.connect_btn.setIcon(icon)
        self.connect_btn.clicked.connect(self.change_user_dialog)
        self.connect_btn.setToolTip("Change user")
        self.connect_btn.setVisible(False)  # Not used a lot so we hide it for now

        # icon = resources.get_icon(('icons.gui', 'key_licence'))
        # self.licence_btn.setIcon(icon)
        # self.licence_btn.clicked.connect(self.user_licence_dialog)
        # self.licence_btn.setToolTip("User's licence info")

        icon = resources.get_icon(('icons.flow', 'volume'))

        try:
            current_user = self.session.cmds.Flow.current_user()
        except AttributeError:
            current_user = None

        super_user = UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST)
        self.message_btn.setToolTip("Send message")
        if super_user:
            icon = resources.get_icon(('icons.gui', 'message'))
            self.message_btn.setIcon(icon)

            self.message_btn.clicked.connect(self.open_message_dialog)
            self.message_btn.setVisible(False)  # Not used a lot so we hide it for now
        else:
            self.message_btn.setVisible(False)

        for btn in self.buttons:
            btn.resize(size, size)
            btn.setMaximumSize(size, size)
            btn.setIconSize(icon.actualSize(btn.size()*0.8))

        self.show_color_dialog_action.setText("Customize Colors...")
        self.change_profile_action.setText("Change Picture...")
        self.change_style_action.setText("Change Style...")
        self.change_css_action.setText("Change CSS...")
        self.change_font_action.setText("Change Font...")
        self.reset_settings_action.setText("Reset Settings")
        self.save_settings_action.setText("Save Settings...")
        self.load_settings_action.setText("Load Settings...")
        self.reset_settings_action.setText("Reset Settings")

        if getpass.getuser() in ("firegreen", "steev", "abouchafra", "rbandet"):
            self.menu.addAction(self.show_color_dialog_action)
            self.menu.addAction(self.change_profile_action)
            self.menu.addAction(self.change_style_action)
            self.menu.addAction(self.change_css_action)
            self.menu.addAction(self.change_font_action)
            self.menu.addAction(self.save_settings_action)
            self.menu.addAction(self.load_settings_action)
            self.menu.addAction(self.reset_settings_action)

        self.show_color_dialog_action.triggered.connect(self.show_color_dialog)
        self.change_profile_action.triggered.connect(self.change_profile)
        self.change_css_action.triggered.connect(self.change_css)
        self.save_settings_action.triggered.connect(self.save_settings)
        self.load_settings_action.triggered.connect(self.load_settings)
        self.reset_settings_action.triggered.connect(self.reset_settings)
        self.change_font_action.triggered.connect(self.change_font)
        self.change_style_action.triggered.connect(self.change_style)

    def set_user(self, user):
        pass

    def update_user_picture(self):
        icon_path = ''
        try:
            current_user = self.session.cmds.Flow.current_user()
        except AttributeError:
            pass
        else:
            icon_path = current_user.get('picture')
        if icon_path and os.path.exists(icon_path):
            image = QtGui.QPixmap(icon_path)
        else:
            image = QtGui.QPixmap(resources.get('icons.flow', 'default_profile'))

        painter = QtGui.QPainter()

        picture_size = 256

        image = image.scaledToWidth(int(picture_size*0.75), QtCore.Qt.SmoothTransformation)

        mask = QtGui.QPixmap(picture_size, picture_size)
        mask.fill(QtGui.QColor(255, 255, 255))
        painter.begin(mask)
        painter.setBrush(QtGui.QColor(0, 0, 0))
        painter.drawEllipse(20, 20, picture_size-40, picture_size-40)
        painter.end()

        mask = mask.createMaskFromColor(QtGui.QColor(0, 0, 0), QtCore.Qt.MaskOutColor)

        self.user_pix = QtGui.QPixmap(picture_size, picture_size)
        self.user_pix.fill(QtGui.QColor(255, 255, 255, 0))
        painter.begin(self.user_pix)
        painter.setClipRegion(QtGui.QRegion(mask))
        painter.drawPixmap(QtCore.QPoint(int(self.user_pix.width() * 0.5 - image.width() * 0.5),
                                         int(self.user_pix.height() * 0.5 - image.height() * 0.5)), image)
        painter.end()

    def flow_view(self):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
        return self.session.find_view(FlowView.view_type_name())

    @classmethod
    def open_bookstack(cls):
        os.startfile(cls.BOOKSTACK)

    @classmethod
    def open_supa_notion(cls):
        os.startfile(cls.SUPA_NOTION)

    @classmethod
    def open_supa_newsletter(cls):
        os.startfile(cls.SUPAMONKS_LETTER)

    @classmethod
    def open_supa_ticket_support(cls):
        os.startfile(cls.SUPA_TICKET_SUPPORT)

    def open_help(self):
        current_oid = self.flow_view().flow_page.current_oid()
        try:
            self.session.cmds.Flow.run_action(current_oid + '/help__', None)
        except:
            os.startfile(self.SUPA_NETWORK_DOC)

    @classmethod
    def open_supamonks_letter(cls):
        os.startfile(cls.SUPAMONKS_LETTER)

    @classmethod
    def open_discord(cls):
        import os
        import time

        if cls.SUPA_DISCORD_COMMAND:
            os.system(cls.SUPA_DISCORD_COMMAND)
            time.sleep(2)
        os.startfile(cls.SUPA_DISCORD)

    def copy_to_clipboard(self, text):
        """
        Clear the current clipboard and set the given text inside the clipboard
        :param (str) text: Text that will be added to clipboard
        :return: Clipboard QApplication object
        """
        clipboard = QApplication.clipboard()
        clipboard.clear()
        clipboard.setText(text)
        return clipboard

    def user_licence_dialog(self):
        """
        Initialization of user's licence windows that permit to copyclipboard logging licences informations
        :return:
        """
        from qtpy.QtWidgets import QDialog, QGridLayout, QGroupBox
        from qtpy.QtCore import Qt
        global_settings = self.session.cmds.Flow.get_global_settings()

        dialog = QDialog(self.parentWidget())

        dialog.setWindowTitle("User's licence")
        dialog.setFixedSize(370, 140)

        global_layout = QGridLayout()

        maya_group = QGroupBox("Maya")
        maya_layout = QGridLayout()

        #Login Label
        login_lbl = QLabel()
        login_lbl.setText("<b>Login </b>")

        #Password Label
        password_lbl = QLabel()
        password_lbl.setText("<b>Password </b>")

        # Maya Account Label
        lbl_maya_licence = QLabel()
        maya_login = global_settings.get("maya_license_info")[1]
        lbl_maya_licence.setText("<i>"+maya_login+"</i>")
        #   Make it Selectable
        lbl_maya_licence.setTextInteractionFlags(
            QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard
        )

        # Maya Password Label
        lbl_maya_password = QLabel()
        maya_password = global_settings.get("maya_license_info")[3]
        lbl_maya_password.setText("<i>"+maya_password+"</i>")
        #   Make it Selectable
        lbl_maya_password.setTextInteractionFlags(
            QtCore.Qt.TextSelectableByMouse | QtCore.Qt.TextSelectableByKeyboard
        )

        clipboard_icon = resources.get_icon(('icons.gui', 'copy_clipboard'))

        # Copy Clipboard Maya Licence Account Button
        btn_clipboard_maya_licence_account = QPushButton()
        btn_clipboard_maya_licence_account.setIcon(clipboard_icon)
        btn_clipboard_maya_licence_account.setToolTip("Copy to clipboard")
        btn_clipboard_maya_licence_account.setCursor(QCursor(Qt.PointingHandCursor))
        btn_clipboard_maya_licence_account.clicked.connect(lambda: self.copy_to_clipboard(maya_login))
        btn_clipboard_maya_licence_account.setMinimumSize(25, 30)

        # Copy Clipboard Maya Licence Password Button
        btn_clipboard_maya_password = QPushButton()
        btn_clipboard_maya_password.setIcon(clipboard_icon)
        btn_clipboard_maya_password.setToolTip("Copy to clipboard")
        btn_clipboard_maya_password.setCursor(QCursor(Qt.PointingHandCursor))
        btn_clipboard_maya_password.clicked.connect(lambda: self.copy_to_clipboard(maya_password))
        btn_clipboard_maya_licence_account.setMinimumSize(25, 30)

        # Placement in the layout

        # First line from left to right
        maya_layout.addWidget(login_lbl, 0, 0)
        maya_layout.addWidget(lbl_maya_licence, 0, 1)
        maya_layout.addWidget(btn_clipboard_maya_licence_account, 0, 2)

        # Second line from left to right
        maya_layout.addWidget(password_lbl, 1, 0)
        maya_layout.addWidget(lbl_maya_password, 1, 1)
        maya_layout.addWidget(btn_clipboard_maya_password, 1, 2)

        maya_group.setLayout(maya_layout)

        global_layout.addWidget(maya_group)
        dialog.setLayout(global_layout)

        dialog.exec_()

    def change_user_dialog(self):
        from qtpy.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QDialogButtonBox, QLineEdit, QMessageBox

        try:
            import win32security
        except ImportError:
            import traceback
            traceback.print_exc()
            QMessageBox.warning(self.parentWidget(), "Fail", "Please install Windows package to use this feature")
            return

        dialog = QDialog(self.parentWidget())
        dialog.setWindowTitle('Change User')
        main_layout = QVBoxLayout()
        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        username_line_edit = QLineEdit(self)
        pwd_line_edit = QLineEdit(self)
        pwd_line_edit.setEchoMode(QLineEdit.Password)
        special_pwd_line_edit = QLineEdit(self)
        special_pwd_line_edit.setEchoMode(QLineEdit.Password)

        form_layout.addRow("User", username_line_edit)
        form_layout.addRow("Password", pwd_line_edit)
        form_layout.addRow("", special_pwd_line_edit)

        main_layout.addLayout(form_layout)
        main_layout.addWidget(buttons)

        dialog.setLayout(main_layout)

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec_() == QDialog.Rejected:
            return
        if special_pwd_line_edit.text() != "FUCKIT":
            raise RuntimeError("You are forbidden to use this !")
        win32security.LogonUser(
            username_line_edit.text(),
            os.environ["USERDOMAIN"],
            pwd_line_edit.text(),
            win32security.LOGON32_LOGON_INTERACTIVE,
            win32security.LOGON32_PROVIDER_DEFAULT,
        )
        os.environ["USERNAME"] = username_line_edit.text()
        self.session.cmds.Flow.current_user()

    def mute_sound(self):
        message_handler_actor = self.session.get_actor("MessageHandlerActor")

        if message_handler_actor:
            message_handler_actor.mute_sound()

    def unmute_sound(self):
        message_handler_actor = self.session.get_actor("MessageHandlerActor")

        if message_handler_actor:
            message_handler_actor.unmute_sound()

    def set_volume(self):
        message_handler_actor = self.session.get_actor("MessageHandlerActor")
        if message_handler_actor:
            message_handler_actor.set_volume(self.volume_slider.value())
            self.volume_slider.save_settings()

    def get_volume(self):
        return self.volume_slider.get_volume()

    def get_theme_folder_path(self):
        return self.sound_themes.get_theme_folder_path()

    def get_theme(self):
        self.sound_themes.get_theme()

    def open_message_dialog(self):
        from qtpy.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QDialogButtonBox, QLineEdit, QTextEdit
        from smks_kabaret.flow.user import UserType

        dialog = QDialog(self.parentWidget())
        dialog.setWindowTitle('Send a message to Kabaret user(s)')
        main_layout = QVBoxLayout()
        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        destination_line_edit = QLineEdit(self)
        destination_line_edit.setText('*')
        message_text = QTextEdit(self)
        message_text.setText('')

        form_layout.addRow("User(s) to send a message to", destination_line_edit)
        form_layout.addRow("Message", message_text)

        main_layout.addLayout(form_layout)
        main_layout.addWidget(buttons)

        dialog.setLayout(main_layout)

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        try:
            current_user = self.session.cmds.Flow.current_user()
        except AttributeError:
            current_user = None

        if UserType.get_level_of(current_user['type']) <= UserType.get_level_of(UserType.LEAD_ARTIST):
            destination_line_edit.setText("type:%s" % UserType.TECH)
            destination_line_edit.setEnabled(False)

        if dialog.exec_() == QDialog.Rejected:
            return
        self.session.publish(message=json.dumps(dict(
            user=destination_line_edit.text(),
            content="%s send:\n\n%s" % (getpass.getuser(), message_text.toPlainText())
        )))

    def open_launcher(self): 
        from qtpy import QtWidgets

        from smks_studio import launcher_dialog

        if self.launcher_dialog:
            self.launcher_dialog.close()

        try:
            self.launcher_dialog = launcher_dialog.LauncherDialog(self, self.session)
            self.launcher_dialog.show()
        except RuntimeError as e:
            QtWidgets.QMessageBox.critical(self, "Launcher error", str(e))

    def contextMenuEvent(self, event):
        self.menu.exec_(self.mapToGlobal(event.pos()))
        event.accept()

    def handle_color_dialog(self, dialog):
        style = StylesManager.get().get_style(SmksStyle.STYLE_NAME)
        style.apply_palette(dialog.palette)
        style.update()
        self.update_user_picture()

    def handle_style_dialog(self, dialog):
        settings = QtCore.QSettings()
        settings.setValue('style', dialog.choices.currentText())
        StylesManager.get().get_style(SmksStyle.STYLE_NAME).update()
        self.update_user_picture()

    def show_color_dialog(self):
        # NOTE: Hack because palette_dialog module disapear i don't know why --'
        import platform
        from smks_studio.gui import palette_dialog
        if platform.python_version().startswith('3'):
            import importlib
            importlib.reload(palette_dialog)
        else:
            reload(palette_dialog)
        dialog = palette_dialog.PaletteDialog(self.parentWidget())
        dialog.setPalette(self.palette())
        dialog.add_apply_callback(lambda: self.handle_color_dialog(dialog))
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.handle_color_dialog(dialog)

    def change_style(self):
        dialog = StyleDialog(self.parentWidget().parentWidget())
        dialog.add_apply_callback(lambda: self.handle_style_dialog(dialog))
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.handle_style_dialog(dialog)

    def change_profile(self):
        try:
            current_user = self.session.cmds.Flow.current_user()
        except AttributeError:
            picture_path = ""
        else:
            picture_path = current_user.get('picture')
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open Image", picture_path,
                                                         "Image Files (*.png *.jpg *.bmp)")
        self.update_user_picture()

    def change_css(self):
        from . import stylesheets
        settings = QtCore.QSettings()
        css_folder = os.path.dirname(stylesheets.__file__)
        css_file = settings.value('css_file', os.path.join(css_folder, 'default.css'))
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open CSS File",
                                                         css_file,
                                                         "CSS Files (*.css)")
        if filename[0]:
            settings.setValue('css_file', filename[0])
            StylesManager.get().get_style(SmksStyle.STYLE_NAME).update()

    def change_font(self):
        settings = QtCore.QSettings()
        font = settings.value('font', QtWidgets.QApplication.font())
        ok, font = QtWidgets.QFontDialog.getFont(font, self, "Change Font")
        if ok:
            settings.setValue('font', font)
            StylesManager.get().get_style(SmksStyle.STYLE_NAME).update()

    def load_settings(self):
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open Settings File",
                                                         '',
                                                         "Settings Files (*.ini)")
        if filename[0]:
            settings = QtCore.QSettings(filename[0], QtCore.QSettings.IniFormat)
            own_settings = QtCore.QSettings()
            for key in settings.allKeys():
                own_settings.setValue(key, settings.value(key))
        StylesManager.get().get_style(SmksStyle.STYLE_NAME).update()

    def save_settings(self):
        filename = QtWidgets.QFileDialog.getSaveFileName(self, "Save Settings File",
                                                         '',
                                                         "Settings Files (*.ini)")
        if filename[0]:
            settings = QtCore.QSettings(filename[0], QtCore.QSettings.IniFormat)
            own_settings = QtCore.QSettings()
            for key in own_settings.allKeys():
                settings.setValue(key, own_settings.value(key))

    def reset_settings(self):
        settings = QtCore.QSettings()
        settings.clear()
        StylesManager.get().get_style(SmksStyle.STYLE_NAME).update()
