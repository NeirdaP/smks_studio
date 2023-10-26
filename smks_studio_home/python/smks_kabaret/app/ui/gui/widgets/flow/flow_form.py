from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app.ui.gui.widgets import event_filters
from kabaret.app.ui.gui.widgets.editors import editor_factory
from kabaret.app.ui.gui.widgets.flow.flow_field import ObjectActionsMenu, FlowField
from kabaret.app.ui.gui.widgets.flow.flow_form import (
    FlowForm, ObjectField, ObjectSummary, ReferencesField,
    ParamField, ParentField, ActionField,
    ConnectionField, GroupField, ErrorField
)

from .flow_field import SmksActionsMenuButton, SmksSpaceField
from .map_field import SmksMapField


class SmksObjectField(ObjectField):

    def activated(self, col):
        if not super(ObjectField, self).activated(col):
            # It it did not open another window:
            if not isinstance(self.treeWidget().window(), QtWidgets.QDialog) \
                    and (col == 0 or not self.ui_config.get("expandable", True)):
                self.goto()
            else:
                if not self.isExpanded():
                    self.ensure_children_built()
                    self.setExpanded(True)
                else:
                    self.setExpanded(False)

    def build(self):
        self.setFlags(
            QtCore.Qt.ItemIsEnabled
        )
        tree = self.treeWidget()

        self.setText(0, self._label)
        self.setIcon(0, self._get_config_icon())

        w = QtWidgets.QWidget(tree)
        lo = QtWidgets.QHBoxLayout()
        lo.setContentsMargins(2, 2, 2, 2)
        w.setLayout(lo)

        actions_menu = SmksActionsMenuButton(
            self.session, self.oid, w, tree.show_action_dialog, 'Flow.menu'
        )
        w.layout().addWidget(actions_menu)
        tree.setFirstItemColumnSpanned(self, False)

        self._summary = ObjectSummary(self.session, w)
        self._summary.load_summary(self.oid)
        w.layout().addWidget(self._summary)

        w.layout().addStretch(100)

        self.setItemWidget(1, w)

        self.show_may_have_children()

    def update_content(self):
        self._summary.load_summary(self.oid)

    def _inspect_touch_event(self, oid):
        if oid == self.oid:
            self.build()
            if self.isExpanded():
                self.build_children()
            return True
        return False


class SmksActionField(ActionField):

    def __init__(self, parent, session, oid, ui_config=None):
        self.button = None
        self.summary = None
        super(SmksActionField, self).__init__(parent, session, oid, ui_config)

    def build(self):
        self.setFlags(QtCore.Qt.ItemIsEnabled)  # not selectable

        tree = self.treeWidget()
        w = QtWidgets.QWidget(tree)
        lo = QtWidgets.QHBoxLayout()
        lo.setContentsMargins(2, 2, 2, 2)
        w.setLayout(lo)

        self.button = ActionsButton(self._label, self.oid, self.session, w)
        self.button.clicked.connect(self.show_action_dialog)
        icon = self._get_config_icon()
        if icon is not None:
            self.button.setIcon(icon)

        self.button.setMinimumWidth(150)
        w.layout().addWidget(self.button, 100)

        if self.ui_config.get('tooltip'):
            try:
                if self.session.cmds.Flow.call(self.oid, "get_doc_url", [], {}):
                    self.button.setToolTip(self.ui_config.get('tooltip') + ' ...more  (F1)')
                    self.button.setStatusTip(self.ui_config.get('tooltip') + ' ...more  (F1)')
                else:
                    self.button.setToolTip(self.ui_config.get('tooltip'))
                    self.button.setStatusTip(self.ui_config.get('tooltip'))
            except AttributeError:
                print("No 'get_doc_url' attribute")
            else:
                pass
        else:
            try:
                if self.session.cmds.Flow.call(self.oid, "get_doc_url", [], {}):
                    self.button.setToolTip(self._label + ' ...more  (F1)')
                    self.button.setStatusTip(self._label + ' ...more  (F1)')
                else:
                    self.button.setToolTip(self._label)
                    self.button.setStatusTip(self._label)
            except AttributeError:
                print("No 'get_doc_url' attribute")
            else:
                pass

        actions_menu = SmksActionsMenuButton(
            self.session, self.oid, w, tree.show_action_dialog, 'Flow.menu'
        )
        w.layout().addWidget(actions_menu)
        self.summary = ObjectSummary(self.session, w)
        self.summary.load_summary(self.oid)
        w.layout().addWidget(self.summary)

        w.layout().addStretch(100)

        self.setItemWidget(1, w)

    def update_content(self):
        self.summary.load_summary(self.oid)


class UpdateDocUrl(QtWidgets.QInputDialog):
    def __init__(self, oid, session, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Update Doc URL ")
        self.resize(700, 400)
        self.oid = oid
        self.session = session

        buttons = QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel
        self.buttonBox = QtWidgets.QDialogButtonBox(buttons)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        self.setTextValue('')

    def accept(self):
        new_link = self.textValue()
        if new_link != '':
            self.session.cmds.Flow.call(self.oid, "set_doc_url", [new_link], {})
            super().accept()


class ActionsButton(QtWidgets.QPushButton):
    def __init__(self, label, oid, session, parent=None):
        super().__init__(label, parent)
        self.setMouseTracking(True)
        self.prev_focus = None
        self.session = session
        self.oid = oid

    def enterEvent(self, event):
        self.prev_focus = QtWidgets.QApplication.instance().focusWidget()
        self.setFocus()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.prev_focus:
            self.prev_focus.setFocus()
        super().leaveEvent(event)

    def execute_help(self):
        oid = self.oid
        result = self.session.cmds.Flow.call(oid + "/help__", "run", [""], dict())

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_F1:
            if self.session.cmds.Flow.call(self.oid, "get_doc_url", [], {}):
                self.execute_help()

    def contextMenuEvent(self, event):
        contextMenu = QtWidgets.QMenu(self)
        doc_url = self.session.cmds.Flow.call(self.oid, "get_doc_url", [], {})

        try:
            current_user = self.session.cmds.Flow.current_user()
            from smks_kabaret.flow.user import UserType
            if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP):
                if doc_url:
                    add_link = contextMenu.addAction("Modify doc link")
                else:
                    add_link = contextMenu.addAction("Add doc link")
        except AttributeError:
            pass

        open_doc = None
        if doc_url:
            open_doc = contextMenu.addAction("Open doc")

        action = contextMenu.exec_(self.mapToGlobal(event.pos()))

        if action == open_doc:
            if doc_url:
                self.execute_help()
        elif action == add_link:
            self.dlg = UpdateDocUrl(self.oid, self.session, self)
            self.dlg.show()


class SmksGroupField(GroupField):

    def build(self):
        from smks_kabaret.app.ui.utils import get_default_font
        tree = self.treeWidget()
        tree.setFirstItemColumnSpanned(self, True)
        self.setFlags(QtCore.Qt.ItemIsEnabled)

        self._layout = QtWidgets.QHBoxLayout()
        self._widget = QtWidgets.QWidget()
        self._widget.setLayout(self._layout)

        label = QtWidgets.QLabel(self._widget)
        label.setText(self._label)
        label.setAlignment(QtCore.Qt.AlignVCenter)
        label.setProperty("title", True)
        label.setFont(get_default_font(1))

        separator = QtWidgets.QWidget()
        separator.setMaximumHeight(1)
        separator.setStyleSheet("QWidget { border-bottom: 4px solid palette(mid); }")
        separator.setSizePolicy(QtWidgets.QSizePolicy.MinimumExpanding, QtWidgets.QSizePolicy.MinimumExpanding)

        self._layout.addWidget(label)
        self._layout.addSpacing(5)
        self._layout.addWidget(separator)

        self.setItemWidget(0, self._widget)


class NewSmksParamField(FlowField):

    def __init__(self, parent, session, oid, ui_config=None):
        self._editor = None
        super(NewSmksParamField, self).__init__(parent, session, oid, ui_config)
        self.setFlags(QtCore.Qt.ItemIsEnabled)  # not selectable

    def update_content(self):
        self.ui_config = self.session.cmds.Flow.get_object_ui(self.oid)
        self._editor.update_content(self._label or "", self.oid)
        self._editor.setToolTip(self.ui_config.get('tooltip', None))

        size = self._editor.sizeHint()
        if self.level():
            size.setWidth(size.width()+self.treeWidget().indentation()*self.level()*0.5)

        self.setSizeHint(0, size)

    def sizeHint(self, column):
        if not self._editor:
            return super(NewSmksParamField, self).sizeHint(column)
        return self._editor.sizeHint()

    def find_editor_type(self, editor_type_name):
        for T in reversed(editor_factory()._editor_types):
            if T.can_edit(editor_type_name):
                return T
        raise ValueError(
            'Could not find an editor for %r' % (
                editor_type_name,
            )
        )

    def build(self):
        """
        We override build to allow having an empty label and just the icon displayed
        This is crap cause only one line is changed from the super.build()
        """
        editor_type = self.ui_config.get('editor_type', None)
        editor_type = self.find_editor_type(editor_type)
        try:
            self._editor = editor_type(self, self.ui_config)
        except Exception as e:
            self._editor = editor_type(self.treeWidget(), self.ui_config)

    def apply_edit(self):
        if self._editor.is_edited():
            self._editor.apply()


class SmksParamField(ParamField):
    
    def __init__(self, parent, session, oid, ui_config=None):
        self._label_widget = None
        super().__init__(parent, session, oid, ui_config)

    def update_content(self):
        super(SmksParamField, self).update_content()
        self.ui_config = self.session.cmds.Flow.get_object_ui(self.oid)
        tooltip = self.ui_config.get("tooltip")
        tooltip = tooltip if tooltip is not None else "No Tooltip, ask the dev to add it !"
        self.setToolTip(0, tooltip)
        self.setToolTip(1, tooltip)
        icon = self._get_config_icon()
        if icon:
            self.setIcon(0, icon)
        pixel_metrics = QtGui.QFontMetrics(self.font(0))

        if self._label_widget:
            size = self._label_widget.sizeHint()
            self.setSizeHint(1, self._editor.sizeHint())

            if self._editor.isEnabled():
                self._label_widget.setEnabled(True)
                self._label_widget.setStyleSheet("")
            else:
                self._label_widget.setEnabled(False)
                self._label_widget.setStyleSheet("color: gray")
        else:
            size = self._editor.sizeHint()

        size.setWidth(size.width() + pixel_metrics.maxWidth()*2)  # margin
        if icon:
            size.setWidth(size.width()+icon.actualSize(size).width())
        if self.level() <= 1:
            size.setWidth(size.width()+self.treeWidget().indentation())
        else:
            size.setWidth(size.width()+self.treeWidget().indentation()*0.5)
        self.setSizeHint(0, size)

    def _get_config_icon(self):
        icon_name = self.ui_config.get('icon', 'object')
        if not icon_name or icon_name == "value":
            return None
        return self._get_icon(icon_name)

    def build(self):
        """
        We override build to allow having an empty label and just the icon displayed
        This is crap cause only one line is changed from the super.build()
        """
        self.setFlags(QtCore.Qt.ItemIsEnabled)  # not selectable

        tree = self.treeWidget()

        widget = QtWidgets.QWidget(tree)
        resizer = event_filters.MouseResizer(
            widget, self.update_height, horizontal=False)
        widget.installEventFilter(resizer)

        layout = QtWidgets.QHBoxLayout()
        widget.setLayout(layout)

        editor_type = self.ui_config.get('editor_type', None)
        self._editor = editor_factory().create(
            widget, editor_type, self.ui_config
        )

        getter = self._get_value
        if self._editor.needs_choices():
            getter = self._get_value_and_choices
        self._editor.configure(getter, self._set_value, self._get_icon_for)

        self._editor.set_editable(self.ui_config.get('editable', True))

        self._editor.setToolTip(self.ui_config.get('tooltip', None))

        widget.layout().addWidget(self._editor, stretch=100)

        actions_menu = ObjectActionsMenu(
            self.session, widget, tree.show_action_dialog, 'Flow.inline'
        )
        widget.layout().addWidget(actions_menu)
        widget.layout().addStretch()
        actions_menu.load_actions(self.oid)

        if self._label:
            layout.setContentsMargins(2, 4, 2, 4)
            self._label_widget = QtWidgets.QLabel(self._label, self.treeWidget())
            tree.setItemWidget(self, 0, self._label_widget)
            icon = self._get_config_icon()
            if icon:
                self.setIcon(0, self._get_config_icon())
            self.setItemWidget(1, widget)
        else:
            self.setIcon(0, QtGui.QIcon())
            self.setText(0, '')
            # self.setIcon(0, self._get_config_icon())
            self.setItemWidget(0, widget)

        try:
            self._editor.update_value()
        except AttributeError:
            self._editor.update()

    def _get_value_and_choices(self):
        choices = self.session.cmds.Flow.get_value_choices(self.oid)
        value = self._get_value()
        return value, choices


class SmksFlowForm(FlowForm):
    form_building_ended = QtCore.Signal()

    NO_GROUP = "_None_"

    def __init__(self, page, parent):
        super(SmksFlowForm, self).__init__(page, parent)
        self._builders = []
        self._build_timer = QtCore.QTimer()
        self._build_timer.setSingleShot(True)
        self._build_timer.timeout.connect(self._build_step)
        self.setUniformRowHeights(False)
        self._current_builds = set()
        self._built = dict()

    def dispatch_touch_event(self, oid):
        root = self.invisibleRootItem()
        update = False
        for i in range(root.childCount()):
            item = root.child(i)
            update = update or item.on_touch_event(oid=oid)
        if update:
            self.scheduleDelayedItemsLayout()

    def stop_building(self):
        self._builders = []
        if self._build_timer:
            self._build_timer.stop()

    def refresh(self):
        for child in range(self.topLevelItemCount()):
            child = self.topLevelItem(child)
            if isinstance(child, FlowField):
                child.update_content()

    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        session = self.page.session

        if is_action:
            return SmksActionField(parent_item, session, related_oid, ui_config)
        if is_map:
            return SmksMapField(parent_item, session, related_oid, ui_config)

        if relation_type in ('Param', 'Computed'):
            editor_type = ui_config.get('editor_type', None)
            if editor_type == "smks_multichoice":
                field = NewSmksParamField(
                    parent_item, session, related_oid, ui_config
                )
            else:
                field = SmksParamField(
                    parent_item, session, related_oid, ui_config
                )
                if relation_type == 'Computed':
                    field.set_read_only()
            field.update_content()
            return field

        if relation_type == 'Child':
            return SmksObjectField(parent_item, session, related_oid, ui_config)

        if relation_type == 'Relative':
            # cmds.Flow.LS only lists Relative fields when the relation
            # could not be resolved. Let's show it as an error:
            field = ErrorField(parent_item, session, related_oid, ui_config)
            field.set_message(
                'Invalid oid for Relative "{}": {}'.format(
                    name,
                    related_oid
                )
            )
            return field

        if relation_type == 'Connection':
            return ConnectionField(parent_item, session, related_oid, ui_config)
        raise ValueError(
            'Unsupported relation %r under %r' % (relation_type, related_oid)
        )

    def _build_generator(self, oid, parent_item):
        from collections import OrderedDict
        session = self.page.session

        context = 'Flow.details'
        if oid != self.page.current_oid():
            context = 'Flow.sub_form'
        relations, mapped_names = session.cmds.Flow.ls(
            oid,
            show_hidden=self._config['show_hidden_relations'],
            show_protected=self._config['show_protected_relations'],
            context=context
        )
        create_groups = self._config.get('group_relations', False)

        # Process Parent first so that layout is built top to bottom
        if oid == self.page.current_oid():
            for child_oid, name, relation_type, is_action, is_map, ui_config in relations:
                if relation_type == 'Parent':
                    ParentField(parent_item, session, child_oid, ui_config)

        grouped_relations = OrderedDict()

        if create_groups:
            for relation in relations:
                if relation[2] == 'Parent':
                    continue
                group = relation[5].get('group')  # ui_config.get
                if not group:
                    group = self.NO_GROUP
                else:
                    group = group
                if group not in grouped_relations:
                    grouped_relations[group] = []
                grouped_relations[group].append(relation)
        else:
            for relation in relations:
                if relation[2] == 'Parent':
                    continue
                grouped_relations[self.NO_GROUP].append(relation)

        for group, relations in grouped_relations.items():
            group_field = parent_item
            if len(grouped_relations) > 1:
                if self.topLevelItemCount() > 1:
                    SmksSpaceField(parent_item, 15)

                if group == self.NO_GROUP:
                    group_field = SmksGroupField(parent_item, "Main")
                else:
                    group_field = SmksGroupField(parent_item, group)
            for child_oid, name, type, is_action, is_map, ui in relations:
                self.create_field(parent_item, child_oid, name, type, is_action, is_map, ui)
            # group_field.setExpanded(True)
            yield

        if self._config['show_reference_relations']:
            ReferencesField(parent_item, session.cmds.Flow.refs(oid),
                            self.goto_connected, self.goto)
        self._current_builds.remove(oid)
        self._built[oid] = parent_item

    def _build_step(self):
        if self._builders:
            try:
                next(self._builders[-1])
            except StopIteration:
                self._builders.pop(-1)
                if not self._builders:
                    self.form_building_ended.emit()
                    self.scheduleDelayedItemsLayout()
                    return

            self._build_timer.start(30)

    def _build(self, oid, parent_item):
        if parent_item is self and not self.topLevelItemCount():
            self._built.clear()
            self._current_builds.clear()

        if oid in self._current_builds:  # avoid duplicates when refresh while building
            return
        if oid in self._built:  # avoid duplicates when refresh while building
            try:
                parent_item.update_content()
            except AttributeError:
                pass
            return

        self._current_builds.add(oid)

        if self._build_timer.isActive():
            self._build_timer.stop()
        if parent_item is self:
            self._builders = []
        self._builders.append(self._build_generator(oid, parent_item))
        self._build_timer.start(15)

    def sizeHint(self):
        """
        Process the recommended size for the dialog, it's calculated from children
        size hints.
        """
        height = 15

        columns_width = []

        for i in range(self.columnCount()):
            columns_width.append(50)

        for i in range(self.invisibleRootItem().childCount()):
            child = self.invisibleRootItem().child(i)
            row_height = 0
            sub_height = 0
            for column in range(self.columnCount()):
                widget = self.itemWidget(child, column)
                size_hint = child.sizeHint(column)
                if size_hint.isValid():
                    width = size_hint.width()
                else:
                    width = 0
                row_height = max(
                    row_height,
                    self.rowHeight(self.indexFromItem(child, column))
                )

                if widget:
                    widget.update()
                    w_size_hint = widget.sizeHint()
                    row_height = max(row_height, w_size_hint.height()+15)
                    width = (width + w_size_hint.width()) / 1.5

                total_sub_height = 0
                for j in range(child.childCount()):
                    sub_child = child.child(j)
                    sub_size_hint = sub_child.sizeHint(column)
                    total_sub_height += max(sub_size_hint.height(), 10)
                    width = (width + sub_size_hint.width()) / 1.5
                sub_height = max(sub_height, total_sub_height)

                columns_width[column] = max(columns_width[column], width)
            height += row_height + sub_height

        width = sum(columns_width) + 5 * len(columns_width) + 30  # add margins
        return QtCore.QSize(width, height)
