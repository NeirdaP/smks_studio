import six
import logging
from qtpy import QtWidgets, QtGui, QtCore

from kabaret.app.ui.gui.widgets.flow.map_field import MapField, MapFieldFilterLineEdit, MapFieldTree
from kabaret.app.ui.gui.widgets.flow.flow_field import FormField, ObjectSummary
from kabaret.app.ui.gui.widgets import event_filters

from .flow_field import ActionsMenu, SmksActionsMenuButton, SmksSpaceField


class _SmksMapField(FormField):

    def __init__(self, parent, map_widget):
        self.map_widget = map_widget
        super(_SmksMapField, self).__init__(parent)
        self.setFlags(QtCore.Qt.NoItemFlags)

    def build(self):
        self.treeWidget().setFirstItemColumnSpanned(self, True)
        self.setItemWidget(0, self.map_widget)

    def on_touch_event(self, oid):
        pass


class SmksMapField(MapField):

    def __init__(self, parent, session, oid, ui_config=None):
        self._summary = None
        self._item_menu = None
        super(SmksMapField, self).__init__(parent, session, oid, ui_config)

    def build(self):
        # self.setTextAlignment(0, QtCore.Qt.AlignCenter|QtCore.Qt.AlignRight)
        self.setFlags(QtCore.Qt.ItemIsEnabled)

        tree = self.treeWidget()
        self._mapped_action_menu = QtWidgets.QMenu(tree)

        top_w = QtWidgets.QWidget(tree)
        top_lo = QtWidgets.QHBoxLayout()
        top_lo.setContentsMargins(2, 2, 2, 2)
        top_w.setLayout(top_lo)

        actions_menu = SmksActionsMenuButton(
            self.session, self.oid, top_w, tree.show_action_dialog, 'Flow.menu'
        )
        top_lo.addWidget(actions_menu)

        self._item_menu = ActionsMenu(self.treeWidget())
        self._item_menu.hide()

        self._summary = ObjectSummary(self.session, top_w)
        self._summary.load_summary(self.oid)
        top_lo.addWidget(self._summary)
        top_lo.addStretch()

        self.setIcon(0, self._get_config_icon())
        self.setText(0, self._label)
        self.setItemWidget(1, top_w)
        self.show_may_have_children()

    def build_children(self):
        tree = self.treeWidget()

        w = QtWidgets.QWidget(tree)
        resizer = event_filters.MouseResizer(w, self.update_height, horizontal=False)
        resizer.propagate_events = False
        w.installEventFilter(resizer)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(2, 2, 2, 2)
        lo.setSpacing(0)
        w.setLayout(lo)

        self._map_tree = MapFieldTree(self, None)
        self._map_tree.itemDoubleClicked.connect(
            self._on_mapped_double_clicked
        )
        self._map_tree.customContextMenuRequested.connect(
            self._on_mapped_context_menu
        )
        self._map_tree.installEventFilter(
            event_filters.IgnoreMouseButton(self._map_tree)
        )
        self._map_tree.viewport().installEventFilter(
            event_filters.IgnoreMouseButton(self._map_tree)
        )

        self._map_tree.apply_options(self.ui_config)

        if self.ui_config.get('show_filter', False):
            fle = MapFieldFilterLineEdit(w, self._map_tree)
            fle.setVisible(True)
            fle.setPlaceholderText("Filter...")
            w.layout().addWidget(fle)

        lo.addWidget(self._map_tree)

        default_height = self.ui_config.get('default_height')
        if default_height:
            w.setFixedHeight(default_height)

        self.addChild(_SmksMapField(self, w))
        self.addChild(SmksSpaceField(self, 15))
        self.update_content()

    def _on_mapped_context_menu(self, point):
        if self._map_tree:
            selected = self._map_tree.selectedItems()
            # double check with itemAt bc there's a thing
            # going on when... whatever... trust me -__-"
            item = self._map_tree.itemAt(point)
            if not item:
                return

            try:
                selected[1]
            except IndexError:
                # fall back to single item when only one is selected:
                selected = None

            got_actions = None
            if not selected:
                actions_info = self.session.cmds.Flow.get_object_actions(item.oid, 'Flow.menu')
            else:
                actions_info = self.session.cmds.Flow.get_objects_actions([i.oid for i in selected], 'Flow.menu')

            got_actions = self._item_menu.load_actions(actions_info,
                                                       self.treeWidget().show_action_dialog)
            if got_actions:
                self._item_menu.exec_(self._map_tree.viewport().mapToGlobal(point))
