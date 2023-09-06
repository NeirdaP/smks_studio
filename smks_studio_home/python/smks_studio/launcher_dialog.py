import os

from qtpy import QtCore, QtWidgets, QtGui


class FlowLayout(QtWidgets.QLayout):

    def __init__(self, parent=None):
        super(FlowLayout, self).__init__(parent)
        self.itemList = []

    def __del__(self):
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

    def addItem(self, item):
        self.itemList.append(item)

    def count(self):
        return len(self.itemList)

    def itemAt(self, index):
        if 0 <= index < len(self.itemList):
            return self.itemList[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self.itemList):
            return self.itemList.pop(index)
        return None

    def expandingDirections(self):
        return QtCore.Qt.Orientations(QtCore.Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        height = self.doLayout(QtCore.QRect(0, 0, width, 0), True)
        return height

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self.doLayout(rect, False)

    def sizeHint(self):
        size = QtCore.QSize()
        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())
        size += QtCore.QSize(self.contentsMargins().top(), self.contentsMargins().top())
        min_height = max(size.height(), self.parentWidget().minimumSize().height())
        return QtCore.QSize(self.parentWidget().width(), min_height)

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())
        size += QtCore.QSize(self.contentsMargins().top(), self.contentsMargins().top())
        min_width = max(size.width(), self.parentWidget().minimumSize().width())
        min_height = max(size.height(), self.parentWidget().minimumSize().height())
        return QtCore.QSize(min_width, min_height)

    def doLayout(self, bounds, testOnly):
        line_start = bounds.x() + self.contentsMargins().left()
        x = line_start
        y = bounds.y() + self.contentsMargins().top()
        lineHeight = 0
        current_line_items = []

        for item in self.itemList:
            widget = item.widget()
            if widget:
                if widget.isHidden():
                    continue
                spaceX = self.spacing()
                spaceY = self.spacing()
            else:
                spaceX = spaceY = 0

            item_bounds = QtCore.QRect(QtCore.QPoint(x, y), item.sizeHint())
            if not testOnly:
                item.setGeometry(item_bounds)

            if item_bounds.right() > bounds.right():
                item_bounds.moveTo(QtCore.QPoint(line_start, y))
                for item_area in current_line_items:
                    if item_area.intersects(item_bounds):
                        if item_area.height() + item_bounds.height() + spaceY < lineHeight:
                            item_bounds.moveTo(QtCore.QPoint(item_area.x(), item_area.bottom() + spaceY))
                        else:
                            item_bounds.moveTo(QtCore.QPoint(item_area.right() + spaceX, y))
                if item_bounds.right() > bounds.right() or item_bounds.bottom() - y > lineHeight:
                    y = y + lineHeight + spaceY
                    item_bounds.moveTo(QtCore.QPoint(line_start, y))
                    lineHeight = 0
                    current_line_items = [item_bounds]
                else:
                    i = 0
                    for line_item in current_line_items:
                        if line_item.left() > item_bounds.left():
                            break
                        i = i + 1
                    current_line_items.insert(i, item_bounds)
            else:
                current_line_items.append(item_bounds)
            lineHeight = max(lineHeight, item_bounds.height())
            if not testOnly:
                item.setGeometry(item_bounds)
            x = item_bounds.right() + spaceX

        height = y + lineHeight + self.contentsMargins().bottom()
        return height


class LauncherDialog(QtWidgets.QDialog):

    def __init__(self, parent, session):
        from kabaret.app import resources
        import six

        super(LauncherDialog, self).__init__(parent)
        self.session = session

        main_layout = FlowLayout(self)
        main_layout.setSpacing(8)
        self.setLayout(main_layout)
        self.buttons = {}

        current_oid = self.flow_view().flow_page.current_oid()
        root_oid = current_oid.split('/', 2)
        if len(root_oid) < 2:
            raise RuntimeError("Cannot find Launcher ! Please open a valid project before.")
        root_oid = root_oid[1]
        actions = []
        try:
            actions = self.session.cmds.Flow.call('/'+root_oid, 'get_launcher_actions_oid', [], {})
        except (AttributeError, NotImplementedError):
            try:
                self.session.cmds.Flow.ls('/Appz')
            except:
                root_oid = 'Supalab'
                actions = self.session.cmds.Flow.call('/SupaLab', 'get_launcher_actions_oid', [], {})
            else:
                root_oid = 'Appz'
                actions = self.session.cmds.Flow.call('/Appz', 'get_launcher_actions_oid', [], {})

        if actions:
            groups = dict()

            if not isinstance(actions, list):
                actions = self.session.cmds.Flow.get_object_actions(actions)
            else:
                actions = [self.session.cmds.Flow.get_object_info(oid) for oid in actions]

            for id, group, name, info in actions:
                if group not in groups:
                    groups[group] = []
                groups[group].append(info)

            for group, actions in groups.items():
                group_box = QtWidgets.QGroupBox(self)
                group_box.setTitle(group)
                group_layout = FlowLayout()
                group_layout.setSpacing(4)
                group_layout.setContentsMargins(8, 4, 8, 8)
                group_box.setLayout(group_layout)

                main_layout.addWidget(group_box)
                for action_info in actions:
                    ui_info = action_info.get('ui', {})

                    if ui_info.get("hidden") is True:
                        continue

                    enabled = ui_info.get('enabled', True)
                    icon_name = ui_info.get('icon') or action_info.get('action_icon') or 'action'
                    if isinstance(icon_name, six.string_types):
                        if os.path.isfile(icon_name):
                            icon_path = icon_name
                        else:
                            icon_path = resources.get('icons.flow', icon_name)
                    else:
                        try:
                            icon_path = resources.get(*icon_name)
                        except:
                            icon_path = resources.get(('icons.flow', 'action'))
                    oid = action_info['oid']
                    label = action_info.get('ui', {}).get('label')
                    if not label:
                        label = self.session.cmds.Flow.split_oid(oid)[-1][0].title()

                    button = QtWidgets.QToolButton(self)
                    button.setMinimumSize(45, 45)
                    button.setText(label)
                    button.setToolTip(label)
                    button.setEnabled(enabled)
                    button.setIcon(QtGui.QIcon(icon_path))
                    button.setIconSize(button.minimumSize()*0.75)

                    button.clicked.connect(lambda _oid=oid, _self=self: _self.run_action(_oid))

                    self.buttons[oid] = button
                    group_layout.addWidget(button)

                group_box.setMinimumSize(150, 60)
                group_box.setMaximumSize(max(60 * len(actions), 200), 1000)
        self.resize(350, 150)
        self.adjustSize()
        self.setObjectName("App Launcher (%s)" % root_oid)
        self.setWindowTitle(self.objectName())

        QtCore.QTimer.singleShot(100, lambda dialog=self: dialog.setFixedSize(dialog.size()))

    def flow_view(self):
        return self.session.current_view()

    def run_action(self, oid):
        try:
            self.flow_view().flow_page.show_action_dialog(oid)
        except Exception as e:
            import traceback
            traceback.print_exc()
            button = self.buttons[oid]
            QtWidgets.QMessageBox.critical(self, "Launch Tool Error",
                                           "Cannot run %s:\n%r" % (button.text(), e))
            self.reject()
        else:
            self.accept()
        self.close()
