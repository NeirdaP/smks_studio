from qtpy import QtWidgets, QtGui, QtCore

from kabaret.app import resources

from kabaret.app.ui.gui.widgets.flow.flow_form import (
    FlowForm,
    ObjectField, ObjectSummary, ReferencesField,
    ParamField, ParentField, ActionField,
    ConnectionField, GroupField
)

from .flow_field import ActionsMenu, SmksActionsMenuButton, SmksSpaceField
from .map_field import SmksMapField

class SmksObjectField(ObjectField):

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
            if self.expanded():
                self.build_children()
            return True
        return False


class SmksActionField(ActionField):

    def __init__(self, parent, session, oid, ui_config=None):
        self.button = None
        super(SmksActionField, self).__init__(parent, session, oid, ui_config)

    def build(self):
        self.setFlags(QtCore.Qt.ItemIsEnabled)  # not selectable

        tree = self.treeWidget()
        w = QtWidgets.QWidget(tree)
        lo = QtWidgets.QHBoxLayout()
        lo.setContentsMargins(2, 2, 2, 2)
        w.setLayout(lo)

        self.button = QtWidgets.QPushButton('%s' % (self._label,), w)
        self.button.clicked.connect(self.show_action_dialog)
        icon = self._get_config_icon()
        if icon is not None:
            self.button.setIcon(icon)

        self.button.setMinimumWidth(150)
        w.layout().addWidget(self.button, 100)
        if self.ui_config.get('tooltip'):
            self.button.setToolTip(self.ui_config.get('tooltip'))
            self.button.setStatusTip(self.ui_config.get('tooltip'))

        actions_menu = SmksActionsMenuButton(
            self.session, self.oid, w, tree.show_action_dialog, 'Flow.menu'
        )
        w.layout().addWidget(actions_menu)

        summary = ObjectSummary(self.session, w)
        summary.load_summary(self.oid)
        w.layout().addWidget(summary)

        w.layout().addStretch(100)

        self.setItemWidget(1, w)


class SmksGroupField(GroupField):

    def build(self):
        tree = self.treeWidget()
        tree.setFirstItemColumnSpanned(self, True)
        self.setFlags(QtCore.Qt.ItemIsEnabled)

        label = QtWidgets.QLabel(tree)
        label.setText(self._label)
        label.setAlignment(QtCore.Qt.AlignVCenter)
        label.setProperty("title", True)
        label.setMaximumWidth(250)

        self.setItemWidget(0, label)

    def sizeHint(self, column):
        return super(SmksGroupField, self).sizeHint(column) * 1.2


class SmksFlowForm(FlowForm):

    NO_GROUP = "_None_"

    def __init__(self, page, parent):
        super(SmksFlowForm, self).__init__(page, parent)
        self._builders = []
        self._build_timer = QtCore.QTimer()
        self._build_timer.setSingleShot(True)
        self._build_timer.timeout.connect(self._build_step)
        self.setUniformRowHeights(False)

    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        session = self.page.session

        if is_action:
            return SmksActionField(parent_item, session, related_oid, ui_config)
        if is_map:
            return SmksMapField(parent_item, session, related_oid, ui_config)

        if relation_type in ('Param', 'Computed'):
            field = ParamField(parent_item, session,
                               related_oid, ui_config)
            if relation_type == 'Computed':
                field.set_read_only()
            field.update_content()
            return field

        if relation_type == 'Child':
            return SmksObjectField(parent_item, session, related_oid, ui_config)

        if relation_type == 'Connection':
            return ConnectionField(parent_item, session, related_oid, ui_config)

        raise ValueError(
            'Unsupported relation %r %r' % (relation_type, related_oid)
        )

    def _build_generator(self, oid, parent_item):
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
            for (
                relation_name, relation_type,
                is_action, is_map, ui_config,
            ) in relations:
                if relation_type == 'Parent':
                    related_oid = oid + '/' + relation_name
                    ParentField(parent_item, session, related_oid, ui_config)

        grouped_relations = dict()

        if create_groups:
            for relation in relations:
                if relation[1] == 'Parent':
                    continue
                group = relation[4].get('group')  # ui_config.get
                if not group:
                    group = self.NO_GROUP
                else:
                    group = group.title()
                if group not in grouped_relations:
                    grouped_relations[group] = []
                grouped_relations[group].append(relation)
        else:
            for relation in relations:
                if relation[1] == 'Parent':
                    continue
                grouped_relations[self.NO_GROUP].append(relation)

        if self.NO_GROUP in grouped_relations:
            for name, type, is_action, is_map, ui in grouped_relations[self.NO_GROUP]:
                related_oid = oid + '/' + name
                self.create_field(parent_item, related_oid, name, type, is_action, is_map, ui)
                yield

        for group, relations in grouped_relations.items():
            if group == self.NO_GROUP:
                continue
            SmksSpaceField(parent_item, 15)
            group_field = SmksGroupField(parent_item, group)
            for name, type, is_action, is_map, ui in relations:
                related_oid = oid + '/' + name
                self.create_field(group_field, related_oid, name, type, is_action, is_map, ui)
            group_field.setExpanded(True)
            yield

        if self._config['show_reference_relations']:
            ReferencesField(parent_item, session.cmds.Flow.refs(oid),
                            self.goto_connected, self.goto)

    def _build_step(self):
        if self._builders:
            try:
                next(self._builders[-1])
            except StopIteration:
                self._builders.pop(-1)
            self._build_timer.start(60)

    def _build(self, oid, parent_item):
        if self._build_timer.isActive():
            self._build_timer.stop()
        if parent_item is self:
            self._builders = []
        self._builders.append(self._build_generator(oid, parent_item))
        self._build_timer.start(30)
