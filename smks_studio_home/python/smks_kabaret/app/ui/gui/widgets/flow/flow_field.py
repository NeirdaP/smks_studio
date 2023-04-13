import functools

import six

from qtpy import QtWidgets, QtCore, QtGui

from kabaret.app import resources

from kabaret.app.ui.gui.widgets.flow.flow_field import FlowField


class ActionsMenu(QtWidgets.QMenu):

    NO_GROUP = "_None_"

    def __init__(self, *args):
        super(ActionsMenu, self).__init__(*args)
        self._actions = dict()
        self.setMinimumWidth(150)

    def event(self, event):
        if event.type() == QtCore.QEvent.ToolTip:
            tooltip = self.activeAction().toolTip() if self.activeAction() else ''
            if tooltip:
                QtWidgets.QToolTip.showText(event.globalPos(), tooltip)
            return True
        else:
            QtWidgets.QToolTip.hideText()
        return super(ActionsMenu, self).event(event)

    def load_actions(self, actions_info, action_callback):
        main_menu = self

        main_menu.clear()
        actions = dict()
        result = []
        for index, group, path, data in actions_info:
            if not group:
                if len(path) > 1:
                    group = path[0].title()
                else:
                    group = self.NO_GROUP
            else:
                group = ' '.join((word.title() for word in group.split('_')))

            if group not in actions:
                actions[group] = []

            action_oid = data['oid']
            ui = data.get('ui', {})
            label = ui.get('label')
            if not label:
                label = ' '.join(word.title() for word in path[-1].split('_'))

            icon_ref = data['ui'].get('icon') or data.get('action_icon') or 'action'
            if isinstance(icon_ref, six.string_types):
                icon_ref = ('icons.flow', icon_ref)

            action = QtWidgets.QAction(resources.get_icon(icon_ref), label, self.parent())
            action.setEnabled(ui.get('enabled', True))
            action.setToolTip(ui.get('tooltip', ''))
            action.setStatusTip(ui.get('tooltip', ''))
            if isinstance(action_oid, list):
                for sub_oid in action_oid:
                    action.triggered.connect(functools.partial(action_callback, sub_oid))
                    self._actions[sub_oid] = action
            else:
                action.triggered.connect(functools.partial(action_callback, action_oid))
                self._actions[action_oid] = action

            actions[group].append(action)

        if self.NO_GROUP in actions:
            for action in actions[self.NO_GROUP]:
                result.append(action)
                main_menu.addAction(action)

        group_count = len(actions)
        for group, actions in actions.items():
            if group == self.NO_GROUP:
                continue
            menu = main_menu
            if group_count > 1:
                menu = ActionsMenu(group)
                try:
                    icon = resources.get_icon(('icons.flow', group.replace(' ', '_').lower()))
                except:
                    pass
                else:
                    menu.setIcon(icon)
                main_menu.addMenu(menu)
            for action in actions:
                result.append(action)
                menu.addAction(action)
        return result

    def update_actions(self, actions_info):
        for index, group, path, data in actions_info:
            action_oid = data['oid']
            action = self._actions.get(action_oid)
            if not action:
                continue
            ui = data.get('ui', {})
            label = ui.get('label')
            if not label:
                label = ' '.join(word.title() for word in path[-1].split('_'))

            icon_ref = data['ui'].get('icon') or data.get('action_icon') or 'action'
            if isinstance(icon_ref, six.string_types):
                icon_ref = ('icons.flow', icon_ref)

            action.setIcon(resources.get_icon(icon_ref))
            action.setText(label)
            action.setEnabled(ui.get('enabled', True))
            action.setToolTip(ui.get('tooltip', ''))
            action.setStatusTip(ui.get('tooltip', ''))


class SmksActionsMenuButton(QtWidgets.QToolButton):

    def __init__(self, session, oid, parent, action_callback, context):
        super(SmksActionsMenuButton, self).__init__(parent)
        self._context = context
        self._session = session
        self._action_callback = action_callback
        self.oid = oid
        self._actions_info = self._session.cmds.Flow.get_object_actions(self.oid, self._context)

        main_menu = ActionsMenu(self)
        main_menu.load_actions(self._actions_info, self._action_callback)
        self.setMenu(main_menu)
        self.setIcon(resources.get_icon(('icons.gui', 'tool_menu')))
        if not self._actions_info:
            self.setVisible(False)

    def paintEvent(self, event):
        p = QtWidgets.QStylePainter(self)
        opt = QtWidgets.QStyleOptionToolButton()

        self.initStyleOption(opt)
        opt.features &= (~ QtWidgets.QStyleOptionToolButton.HasMenu)
        p.drawComplexControl(QtWidgets.QStyle.CC_ToolButton, opt)

    def mousePressEvent(self, event):
        self._show_menu(event)

    def _show_menu(self, event):
        actions_info = self._session.cmds.Flow.get_object_actions(self.oid, self._context)
        if not actions_info:
            return
        menu = self.menu()
        if len(actions_info) != len(self._actions_info):
            self._actions_info = actions_info
            menu.load_actions(actions_info, self._action_callback)
        else:
            menu.update_actions(actions_info)

        menu.move(event.pos())
        menu.setMinimumWidth(QtGui.QFontMetrics(self.font()).width("Long Action Name")*1.5)
        menu.exec_(self.mapToGlobal(event.pos()))


class ObjectSummary(QtWidgets.QWidget):

    def __init__(self, session, parent, icon_provider=None):
        super(ObjectSummary, self).__init__()
        self.session = session
        self.icon_provider = icon_provider

        lo = QtWidgets.QHBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lo)

        self._tb = QtWidgets.QToolButton(self)
        self._tb.hide()
        self._lb = QtWidgets.QLabel(self)

        lo.addWidget(self._tb)
        lo.addWidget(self._lb)

    def load_summary(self, oid):
        summary = self.session.cmds.Flow.get_summary(oid)
        self._lb.setText(summary)
        if self.icon_provider is not None:
            icon = self.icon_provider(summary)
            self.set_icon(icon)

    def set_icon(self, icon):
        if icon is None:
            self._tb.hide()
            return
        self._tb.setIcon(icon)
        self._tb.show()


class SmksSpaceField(FlowField):

    def __init__(self, parent, height=30):
        self._height = height
        super(SmksSpaceField, self).__init__(parent, None, '/')

    def build(self):
        self.setFlags(QtCore.Qt.NoItemFlags)
        self.setText(0, "")
        self.setFirstColumnSpanned(True)
        # w = QtWidgets.QWidget()
        # w.setMinimumHeight(self._height)
        # self.setItemWidget(1, w)

    def build_children(self):
        return

    def sizeHint(self, column):
        return QtCore.QSize(1, self._height)

    def update_content(self):
        return

    def _dispatch_touch_event(self, oid):
        return
