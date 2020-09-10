import os
import json
import time

try:
    from importlib import reload
except ImportError:
    from imp import reload

from qtpy import PythonQtError, QtWidgets, QtGui, QtCore

try:
    from qtpy import QtMultimediaWidgets, QtMultimedia
except (ImportError, PythonQtError):
    QtMultimediaWidgets, QtMultimedia = None, None

from kabaret.app.actors.flow.value_store import RedisValueStore
from kabaret.app.actors.flow.actor import Actor, Cmds

from kabaret.app.ui.gui.widgets.widget_view import ViewMixin
from kabaret.app.ui.gui.widgets.main_window import DockTitleBar

from kabaret.app import resources

from .utils.color_button import ColorEditButton


class SmksNewsFeedCmds(Cmds):
    pass


class SmksNewsFeedActor(Actor):

    NAMESPACE = "SmksNewsFeed"
    NEWS_LIST_KEY = "News"

    def __init__(self, session):
        super(SmksNewsFeedActor, self).__init__(session)
        self._news_list_value_store = None
        self.touch_unsubscribe = None

    def _create_cmds(self):
        return SmksNewsFeedCmds(self)

    def on_session_connected(self):
        super(SmksNewsFeedActor, self).on_session_connected()
        cluster = self.session().get_actor('Cluster')
        db = cluster.get_db()
        cluster_name = cluster.get_cluster_name()
        self._news_list_value_store = RedisValueStore(db, cluster_name, self.NAMESPACE)
        self._news_list_value_store._namespace = ':'.join((
            cluster_name, self.NAMESPACE
        ))
        self.touch_unsubscribe = self.session().channels_subscribe(
            news_touched=self._on_touch_message
        )
        self.touch_unsubscribe = self.session().channels_subscribe(
            news_touched=self._on_remove_message
        )

    def _on_touch_message(self, message):
        self.session().dispatch_event('news_touched', id=message['data'])

    def _on_remove_message(self, message):
        self.session().dispatch_event('news_removed', id=message['data'])

    def get_last_news(self):
        db = self._news_list_value_store._db
        key = self._news_list_value_store._key(self.NEWS_LIST_KEY)
        news_list = db.lrange(key, -10, -1)
        news_list = [json.loads(news) for news in news_list]

        length = db.llen(key)
        for i, news in enumerate(news_list):
            news["id"] = length - i - 1
        return news_list

    def get_all_news(self):
        db = self._news_list_value_store._db
        news_list = db.lrange(self._news_list_value_store._key(self.NEWS_LIST_KEY), 0, -1)
        news_list = [json.loads(news) for news in news_list]
        for i, news in enumerate(news_list):
            news["id"] = i
        return news_list

    def get_news(self, index):
        db = self._news_list_value_store._db
        news = json.loads(db.lindex(self._news_list_value_store._key(self.NEWS_LIST_KEY), index))
        news["id"] = index
        return news

    def add_news(self, message, media_path, link, **kwargs):
        if not any((media_path.startswith(prefix) for prefix in ("file://", "http://",))):
            media_path = "file://" + media_path
        db = self._news_list_value_store._db
        key = self._news_list_value_store._key(self.NEWS_LIST_KEY)
        id = db.llen(key)
        news = dict(
            id=id,
            date=time.time(),
            message=message,
            media_path=media_path,
            link=link
        )
        news.update(kwargs)
        result = db.rpush(key, json.dumps(news))
        self.session().publish(news_touched=id)
        return result

    def change_news(self, id, message, media_path, link, **kwargs):
        db = self._news_list_value_store._db
        key = self._news_list_value_store._key(self.NEWS_LIST_KEY)
        news = json.loads(db.lindex(key, id))
        news.update(dict(
            message=message,
            media_path=media_path,
            link=link
        ))
        news.update(kwargs)
        db.lset(key, id, json.dumps(news))
        self.session().publish(news_touched=id)

    def switch_news(self, id_1, id_2):
        db = self._news_list_value_store._db
        key = self._news_list_value_store._key(self.NEWS_LIST_KEY)
        news_1 = db.lindex(key, id_1)
        news_2 = db.lindex(key, id_2)

        db.lset(key, id_2, news_1)
        db.lset(key, id_1, news_2)
        self.session().publish(news_touched=id_1)
        self.session().publish(news_touched=id_2)

    def remove_news(self, id):
        db = self._news_list_value_store._db
        key = self._news_list_value_store._key(self.NEWS_LIST_KEY)
        db.lset(key, id, "None")
        db.lrem(key, 1, "None")
        self.session().publish(news_removed=id)


class GhostTitleBar(DockTitleBar):

    def __init__(self, main_window_manager, dock, view):
        super(GhostTitleBar, self).__init__( main_window_manager, dock, view)

    def sizeHint(self):
        return QtCore.QSize(5, 5)

    def minimumSizeHint(self):
        return QtCore.QSize(5, 5)

    def install_tools(self):
        pass

    def uninstall_tools(self):
        pass

    def on_view_title_change(self):
        pass

    def on_floating(self, b):
        pass

    def float_dock(self):
        pass


class NewsTable(QtWidgets.QTableWidget):

    def __init__(self, parent):
        super(NewsTable, self).__init__(4, 3, parent)
        self.smks_news = self.parent().session.get_actor(SmksNewsFeedActor.__name__)

        self._row_editor_dialog = None
        self._add_action = QtWidgets.QAction("Add", self)
        self._add_action.setIcon(resources.get_icon(('icons.gui', 'plus-sign-in-a-black-circle')))
        self.addAction(self._add_action)

        self._remove_action = QtWidgets.QAction("Remove", self)
        icon = resources.get_icon(('icons.gui', 'remove-symbol'))
        icon.addPixmap(QtGui.QPixmap(resources.get('icons.gui', 'blank_overlay')), QtGui.QIcon.Disabled)
        self._remove_action.setIcon(icon)
        self._remove_action.setEnabled(False)
        self.addAction(self._remove_action)

        self._media_checker = None

        self.itemDoubleClicked.connect(self._edit_row)
        self.itemSelectionChanged.connect(self.handle_selection)
        self._add_action.triggered.connect(self._create_row)
        self._remove_action.triggered.connect(self._remove_row)

        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)

    def handle_selection(self):
        self._remove_action.setEnabled(self.currentItem() is not None)

    def showEvent(self, event):
        super(NewsTable, self).showEvent(event)
        self.update_content()

    def update_content(self):
        news_list = self.smks_news.get_all_news()

        self.clearContents()

        self.setRowCount(len(news_list))
        self.setHorizontalHeaderLabels(["Message", "Media Path", "Link"])
        self.horizontalHeader().setStretchLastSection(True)

        for i, news in enumerate(news_list):
            self.setItem(i, 0, QtWidgets.QTableWidgetItem(news["message"]))
            self.setItem(i, 1, QtWidgets.QTableWidgetItem(news["media_path"]))
            self.setItem(i, 2, QtWidgets.QTableWidgetItem(news["link"]))
            for j in range(3):
                self.item(i, j).setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)

    def _build_row_editor(self):
        self._row_editor_dialog = QtWidgets.QDialog()

        self._order_spin_box = QtWidgets.QSpinBox()
        self._message_line_edit = QtWidgets.QLineEdit()
        self._media_path_line_edit = QtWidgets.QLineEdit()
        self._link_line_edit = QtWidgets.QLineEdit()
        self._message_color_edit = ColorEditButton(QtGui.QColor(255,255,255))

        self._media_checker = QtMultimedia.QMediaPlayer()
        self._media_checker.setMuted(True)

        self._row_editor_dialog.setWindowTitle("Edit News")

        self._row_editor_dialog.setLayout(QtWidgets.QVBoxLayout())

        media_path_field = QtWidgets.QWidget()
        media_path_browse_btn = QtWidgets.QPushButton('...')

        media_path_field.setLayout(QtWidgets.QHBoxLayout())
        media_path_field.layout().addWidget(self._media_path_line_edit, 9)
        media_path_field.layout().addWidget(media_path_browse_btn, 1)
        media_path_field.layout().setContentsMargins(0, 0, 0, 0)

        form_layout = QtWidgets.QFormLayout()

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)

        form_layout.addRow("Order", self._order_spin_box)
        form_layout.addRow("Message", self._message_line_edit)
        form_layout.addRow("Message Color", self._message_color_edit)
        form_layout.addRow("Media", media_path_field)
        form_layout.addRow("Link", self._link_line_edit)

        buttons.accepted.connect(self._row_editor_dialog.accept)
        buttons.rejected.connect(self._row_editor_dialog.reject)
        media_path_browse_btn.clicked.connect(self._browse_media_file)
        self._media_path_line_edit.returnPressed.connect(self._check_media_path)
        self._media_checker.mediaStatusChanged.connect(self._check_status)

        self._row_editor_dialog.layout().addLayout(form_layout, 7)
        self._row_editor_dialog.layout().addStretch(2)
        self._row_editor_dialog.layout().addWidget(buttons)
        self._row_editor_dialog.adjustSize()

    def _check_media_path(self):
        self._media_path_line_edit.setStyleSheet("")
        path = self._media_path_line_edit.text()
        base, ext = os.path.splitext(path)
        if ext not in (".png", ".jpg", ".gif"):
            self._media_checker.setMedia(QtMultimedia.QMediaContent(path))
        # self._media_checker.play()

    def _check_status(self):
        status = self._media_checker.mediaStatus()
        if status == QtMultimedia.QMediaPlayer.InvalidMedia:
            self._media_path_line_edit.setStyleSheet("background: red;")
            self._media_path_line_edit.setToolTip(self._media_checker.errorString())
        elif status in (QtMultimedia.QMediaPlayer.LoadedMedia, QtMultimedia.QMediaPlayer.LoadingMedia) :
            self._media_path_line_edit.setStyleSheet("background: green;")

    def _browse_media_file(self):
        url = QtWidgets.QFileDialog.getOpenFileUrl(self, "Select Media", QtCore.QUrl(self._media_path_line_edit.text()),
                                                   "*.jpg;*.jpeg;*.png;*.gif;*.mp4;*.amv;*.avi")
        if url[0] and url[0].isValid():
            self._media_path_line_edit.setText(url[0].toDisplayString())
        self._check_media_path()

    def _edit_row(self, index):
        if not self._row_editor_dialog:
            self._build_row_editor()
        news = self.smks_news.get_news(index.row())

        self._order_spin_box.setRange(1, self.rowCount())
        self._order_spin_box.setValue(index.row()+1)
        self._media_path_line_edit.setText(news.get("media_path", ''))
        self._link_line_edit.setText(news.get("link", ''))
        self._message_line_edit.setText(news.get("message", ''))
        self._message_color_edit.set_color(QtGui.QColor(news.get("message_color", 0xffffff)))
        result = self._open_row_editor()
        if result == QtWidgets.QDialog.Accepted:
            self.smks_news.change_news(index.row(), self._message_line_edit.text(), self._media_path_line_edit.text(),
                                    self._link_line_edit.text(), message_color=self._message_color_edit.color().rgb())
            if (self._order_spin_box.value()-1) != index.row():
                self.smks_news.switch_news(index.row(), self._order_spin_box.value()-1)
            self.update_content()

    def _create_row(self):
        if not self._row_editor_dialog:
            self._build_row_editor()
        result = self._open_row_editor()
        if result == QtWidgets.QDialog.Accepted:
            self.smks_news.add_news(self._message_line_edit.text(), self._media_path_line_edit.text(),
                                    self._link_line_edit.text(), message_color=self._message_color_edit.color().rgb())
            self.update_content()

    def _open_row_editor(self):
        if not self._row_editor_dialog:
            self._build_row_editor()
        return self._row_editor_dialog.exec_()

    def _remove_row(self):
        current_row = self.currentRow()
        if current_row >= 0:
            self.smks_news.remove_news(current_row)
        self.removeRow(current_row)


class NewsManagerDialog(QtWidgets.QDialog):

    def __init__(self, parent):
        super(NewsManagerDialog, self).__init__(parent)
        self.setWindowTitle("News")
        self.setLayout(QtWidgets.QVBoxLayout())

        self.session = parent.session

        self._table = NewsTable(self)
        self._actions_bar = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout()
        layout.setDirection(QtWidgets.QBoxLayout.RightToLeft)
        self._actions_bar.setLayout(layout)

        for action in self._table.actions():
            button = QtWidgets.QToolButton(self._actions_bar)
            button.setDefaultAction(action)
            layout.addWidget(button)
        layout.addStretch(10)

        self.layout().addWidget(self._actions_bar)
        self.layout().addWidget(self._table)
        self.resize(500, 200)


class SmksNewsFeed(ViewMixin, QtWidgets.QWidget):

    ANIM_FRAMES = 20
    ANIM_DURATION = 20000
    TRANSITION_DURATION = 1200

    class SmksSceneView(QtWidgets.QGraphicsView):

        def __init__(self, news_feed_parent):
            super(SmksNewsFeed.SmksSceneView, self).__init__(news_feed_parent)
            self._news_feed = news_feed_parent

        def mousePressEvent(self, event):
            super(SmksNewsFeed.SmksSceneView, self).mousePressEvent(event)
            if event.button() == QtCore.Qt.LeftButton and self._news_feed.current_link():
                os.startfile(self._news_feed.current_link())

    @classmethod
    def Actor(cls, session):
        return SmksNewsFeedActor(session)

    def __init__(self, session, view_id=None, hidden=False):
        try:
            parent = session.main_window_manager.main_window
        except AttributeError:
            raise TypeError(
                'The "%s" view cannont be used in a session without a main_window'%(
                    self.__class__.__name__
                )
            )
        ViewMixin.__init__(self, session, view_id)
        QtWidgets.QWidget.__init__(self, None)

        self.smks_news = self.session.get_actor(SmksNewsFeedActor.__name__)
        self._main_window_manager = session.main_window_manager
        self._news_manager_dialog = None

        self.setLayout(QtWidgets.QHBoxLayout())
        self.layout().setContentsMargins(1, 1, 1, 1)

        self._background_lbl = QtWidgets.QLabel()
        self._background_lbl.setLayout(QtWidgets.QHBoxLayout())

        self._view = self.SmksSceneView(self)
        self.layout().addWidget(self._view)

        self._scene = QtWidgets.QGraphicsScene()
        self._scene.setSceneRect(-1000, -1000, 2000, 2000)
        self._scene.setBackgroundBrush(QtGui.QColor(25,25,25))
        self._view.setScene(self._scene)
        self._view.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._view.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

        self._news = []
        self._current_news_index = 0
        self._media_path = ''

        self._media_group_item = QtWidgets.QGraphicsItemGroup()
        self._scene.addItem(self._media_group_item)

        if QtMultimediaWidgets:
            self._media_player = QtMultimedia.QMediaPlayer(self)
            self._media_player.setMuted(True)
            self._media_playist = QtMultimedia.QMediaPlaylist()
            self._media_playist.setPlaybackMode(QtMultimedia.QMediaPlaylist.CurrentItemInLoop)
            self._media_player.setPlaylist(self._media_playist)
            self._media_player.error.connect(self.player_error)

            self._media_item = QtMultimediaWidgets.QGraphicsVideoItem()
            self._media_item.setMediaObject(self._media_player)
            self._media_group_item.addToGroup(self._media_item)
            self._media_item.nativeSizeChanged.connect(self.adjust_media_size)
        else:
            self._media_player = None
            self._media_item = None

        self._media_pixmap = QtWidgets.QGraphicsPixmapItem()
        self._media_group_item.addToGroup(self._media_pixmap)

        self._transition_timer = QtCore.QTimeLine(self.TRANSITION_DURATION)
        # self._media_timer.setCurveShape(QtCore.QTimeLine.EaseInCurve)
        self._transition_timer.setUpdateInterval(33)
        self._transition_timer.setFrameRange(0, 100)
        self._transition_timer.frameChanged.connect(self.update_transition)
        self._transition_timer.finished.connect(self.end_transition)

        self._text_document = QtGui.QTextDocument(self)
        self._text_format = QtGui.QTextCharFormat()
        font = self.font()
        font.setPointSize(18)
        font.setWeight(QtGui.QFont.Bold)
        self._text_format.setFont(font)

        outlinePen = QtGui.QPen(QtGui.QColor(0, 0, 0), 1, QtCore.Qt.SolidLine)
        self._text_format.setTextOutline(outlinePen)

        self._information_item = QtWidgets.QGraphicsTextItem("")
        self._information_item.setDocument(self._text_document)

        self._update_timer = QtCore.QTimer(self)

        self._animation_timer = QtCore.QTimeLine(self.ANIM_DURATION)
        self._animation_timer.setCurveShape(QtCore.QTimeLine.LinearCurve)
        self._animation_timer.setLoopCount(0)
        self._animation_timer.setUpdateInterval(33)
        self._animation_timer.setFrameRange(0, self.ANIM_DURATION/32)

        self._text_animation = QtWidgets.QGraphicsItemAnimation(self._scene)
        self._text_animation.setTimeLine(self._animation_timer)
        self._text_animation.setItem(self._information_item)

        self._scene.addItem(self._information_item)

        self._news_timer = QtCore.QTimer(self)

        self._animation_timer.frameChanged.connect(self._player_update)
        self._animation_timer.valueChanged.connect(self._update_media_pixmap)

        self._manage_news_action = QtWidgets.QAction("Manage...", self)
        
        self._news_timer.timeout.connect(self.update_current_news)
        self._update_timer.timeout.connect(self._player_update)
        self._manage_news_action.triggered.connect(self.open_news_manager)

        from smks_studio.flow.common.user import UserType
        try:
            current_user = session.cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD):
            self.addAction(self._manage_news_action)
            self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)

        self._dock = self._main_window_manager.create_docked_view_dock(self, hidden=hidden, area=QtCore.Qt.TopDockWidgetArea)
        self._dock.setAllowedAreas(QtCore.Qt.TopDockWidgetArea)

        title_bar = self._dock.titleBarWidget()
        self._dock.setTitleBarWidget(GhostTitleBar(self._main_window_manager, self._dock, self))
        if title_bar:
            title_bar.deleteLater()
        self._dock.setMaximumSize(9999, 60)
        self._dock.setMinimumSize(0, 20)
        self.setMaximumSize(9999, 140)
        self.setMinimumSize(0, 35)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
        self._dock.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)

        # This is needed for layout state
        # Multi instance view types must use another policy
        self._dock.setObjectName(self.view_id())

        self._update_timer.start(66)

    def showEvent(self, event):
        super(SmksNewsFeed, self).showEvent(event)
        self.resize(self.sizeHint())
        self._dock.setMaximumSize(9999, 150)

    def receive_event(self, event, data):
        if event == "news_touched":
            id = data["id"]
            for news in self._news:
                if news["id"] == id:
                    news.update(self.smks_news.get_news(id))
                    return
            self._news.append(self.smks_news.get_news(id))
        elif event == "news_removed":
            id = data["id"]
            index = -1
            for i, news in enumerate(self._news):
                if news["id"] == id:
                    index = i
                    break
            if index >= 0:
                self._news.pop(index)

    def update_transition(self):
        self._media_group_item.setOpacity(self._transition_timer.currentValue())

    def set_media(self, media_path):
        self.resize(self.sizeHint())
        base, ext = os.path.splitext(media_path)

        if self._media_player:
            self._media_player.stop()
            self._media_player.playlist().clear()
        self._background_lbl.setPixmap(QtGui.QPixmap())
        self._background_lbl.setMovie(None)

        self._media_pixmap.setPixmap(QtGui.QPixmap())

        if not media_path:
            return
        self._media_path = media_path

        media_url = QtCore.QUrl(media_path)
        if not os.path.exists(media_url.toLocalFile()):
            return

        if ext in ('.png', '.jpg', '.jpeg'):
            pixmap = QtGui.QPixmap(media_url.toLocalFile())
            self._background_lbl.setFixedSize(pixmap.size())
            self._background_lbl.setPixmap(pixmap)
        elif ext in ('.gif',) or not self._media_player:
            movie = QtGui.QMovie(media_url.toLocalFile())
            movie.start()
            self._background_lbl.setFixedSize(movie.currentPixmap().size())
            self._background_lbl.setMovie(movie)
        else:
            self._media_player.playlist().addMedia(media_url)

    def end_transition(self):
        self._transition_timer.toggleDirection()
        if self._transition_timer.currentValue() <= 0.1:
            self.set_media(self._news[self._current_news_index].get("media_path", ''))
            if self.isVisible():
                self.start()
            if self._transition_timer.state() != QtCore.QTimeLine.Running:
                self._transition_timer.start()

    def start(self):
        self.resize(self.sizeHint())
        self._information_item.show()
        if self._media_player:
            self._media_player.play()
        if self._background_lbl.movie():
            self._background_lbl.movie().setPaused(False)
        if self._animation_timer.state() != QtCore.QTimeLine.Running:
            self._animation_timer.start()
        if not self._news_timer.isActive():
            self._news_timer.start(int(self.ANIM_DURATION*0.9))

    def stop(self):
        self._information_item.hide()
        if self._media_player:
            self._media_player.pause()
        if self._background_lbl.movie():
            self._background_lbl.movie().setPaused(True)
        self._animation_timer.stop()
        self._news_timer.stop()

    def _build_news_manager(self):
        self._news_manager_dialog = NewsManagerDialog(self)
        self._news_manager_dialog.finished.connect(self.update_news)

    def open_news_manager(self):
        if not self._news_manager_dialog:
            self._build_news_manager()
        self._news_manager_dialog.show()

    def update_news(self):
        self._news = self.smks_news.get_last_news()
        self._current_news_index = -1
        self.update_current_news()

    def update_current_news(self):
        if not self._media_player:
            return
        self._animation_timer.stop()
        self._information_item.hide()
        if not self._news:
            return
        self._current_news_index = (self._current_news_index + 1) % len(self._news)
        news = self._news[self._current_news_index]
        if news.get("link"):
            self._view.setCursor(QtCore.Qt.PointingHandCursor)
        else:
            self._view.setCursor(QtCore.Qt.ArrowCursor)

        media_path = news.get("media_path", '')
        if media_path:
            self._transition_timer.setDirection(QtCore.QTimeLine.Backward)
            if not self._media_player.media().isNull():
                self._transition_timer.setCurrentTime(self.TRANSITION_DURATION)
            else:
                self._transition_timer.setCurrentTime(100)
            self._transition_timer.start()
        else:
            self._media_player.playlist().clear()
            self._information_item.show()
            self._animation_timer.start()

        message = news.get("message", media_path)

        color = QtGui.QColor(news.get("message_color", 0xeeeeeeee))
        outlinePen = QtGui.QPen(QtGui.QColor(0xffffffff - color.rgb()).lighter(), 1, QtCore.Qt.SolidLine)
        self._text_format.setTextOutline(outlinePen)
        self._information_item.setDefaultTextColor(color)

        self._text_document.clear()
        QtGui.QTextCursor(self._text_document).insertText(message, self._text_format)

        self._text_animation.setPosAt(0, QtCore.QPoint(self.width()*0.6, self.height()*-0.3))
        self._text_animation.setPosAt(1, QtCore.QPoint(-self.width(), self.height()*-0.3))

    def current_link(self):
        if not self._news:
            return None
        return self._news[self._current_news_index].get("link")

    def player_error(self):
        media_path = self._media_player.media().request().url()
        self._media_player.stop()
        self._media_player.playlist().clear()

        QtCore.QTimer.singleShot(500,
                                 lambda *args: self._media_player.playlist().addMedia(media_path)
                                               and self._media_player.play())

    def resizeEvent(self, event):
        super(SmksNewsFeed, self).resizeEvent(event)

        sceneRect = self._scene.sceneRect()
        scroll_bar = self._view.horizontalScrollBar()
        length = scroll_bar.pageStep() + scroll_bar.maximum() - scroll_bar.minimum()
        scroll_bar.setValue(scroll_bar.minimum() +
                            (-sceneRect.x()) * length / sceneRect.width() +
                            (scroll_bar.pageStep() / -2))

        scroll_bar = self._view.verticalScrollBar()
        length = scroll_bar.pageStep() + scroll_bar.maximum() - scroll_bar.minimum()
        scroll_bar.setValue(scroll_bar.minimum() +
                            (-sceneRect.y()) * length / sceneRect.height() +
                            (scroll_bar.pageStep() / -2))
        self.adjust_media_size()

        self._text_animation.setPosAt(0, QtCore.QPoint(self.width()*0.6, self.height()*-0.3))
        self._text_animation.setPosAt(1, QtCore.QPoint(-self.width(), self.height()*-0.3))

    def sizeHint(self):
        return self.parentWidget().size()

    def adjust_media_size(self):
        if self._media_item:
            if self._media_item.nativeSize().width() != self._media_item.boundingRect().width():
                self._media_item.setSize(self._media_item.nativeSize())

        scale = 1
        self._media_group_item.setScale(scale)
        size = QtCore.QSize()
        for child in self._media_group_item.childItems():
            child_size = child.boundingRect()
            if child_size.width() > size.width():
                size = child_size.size()
        # width = bounding_rect.width() / self._media_group_item.scale()
        if size.width():
            if size.width() < self.width() * 0.95:
                scale = self.width() * 0.95/size.width()
            elif size.width() > self.width() * 1.05:
                scale = self.width() * 1.05/size.width()
            self._media_group_item.setScale(scale)
            size = size*scale

        self._media_group_item.setPos(-size.width()*0.5, -size.height()*0.5)

    def add_header_tool(self, tool_id, label, tooltip, f):
        return None

    def remove_header_tool(self, tool_id):
        return None

    def _update_media_pixmap(self):
        if self._background_lbl.pixmap():
            pixmap = self._background_lbl.pixmap()
        elif self._background_lbl.movie():
            if self._background_lbl.movie().state() == QtGui.QMovie.Running:
                size = self._background_lbl.size()
                pixmap = QtGui.QPixmap(size)
                painter = QtGui.QPainter(pixmap)
                self._background_lbl.render(painter, QtCore.QPoint(), QtGui.QRegion(self._background_lbl.rect()))
                painter.end()
            else:
                return
        else:
            self._media_pixmap.setPixmap(QtGui.QPixmap())
            return

        current_width = self._media_pixmap.boundingRect().width()
        self._media_pixmap.setPixmap(pixmap)
        if current_width != pixmap.width():
            self.adjust_media_size()

    def _player_update(self):
        if not self._media_player:
            return

        if self._media_player.state() == self._media_player.PlayingState or \
                (self._background_lbl.movie() and self._background_lbl.movie().state() == QtGui.QMovie.Running):
            if not self.window().isVisible() or not self.window().isActiveWindow():
                self.stop()
            elif self._media_player.position() >= self._media_player.duration()-180:
                self._media_player.pause()
                self._media_player.setPosition(1)
                self._media_player.play()
        else:
            if self.window().isActiveWindow():
                self.start()

    def on_show(self):
        self.update_news()
        self.start()

    def on_hide(self):
        self.stop()

    def about_to_delete(self):
        return None

    def delete_on_close(self):
        return False

    def flow_view(self):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
        return self.session.find_view(FlowView.view_type_name())
