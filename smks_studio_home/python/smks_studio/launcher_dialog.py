from qtpy import QtCore, QtWidgets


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
        if index >= 0 and index < len(self.itemList):
            return self.itemList[index]
        return None

    def takeAt(self, index):
        if index >= 0 and index < len(self.itemList):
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
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())
        size += QtCore.QSize(self.contentsMargins().top(), self.contentsMargins().top())
        min_width = max(size.width(), self.parentWidget().minimumSize().width())
        min_height = max(size.height(), self.parentWidget().minimumSize().height())
        return QtCore.QSize(min_width, min_height)

    def doLayout(self, rect, testOnly):
        line_start = rect.x() + self.contentsMargins().left()
        x = line_start
        y = rect.y() + self.contentsMargins().top()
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

            area = QtCore.QRect(QtCore.QPoint(x, y), item.sizeHint())
            if not testOnly:
                item.setGeometry(area)
                area.setSize(item.sizeHint())

            if area.right() > rect.right():
                area.moveTo(QtCore.QPoint(line_start, y))
                for item_area in current_line_items:
                    if item_area.contains(area):
                        if item_area.height() + area.height() + spaceY < lineHeight:
                            area.moveTo(QtCore.QPoint(item_area.x(), item_area.bottom() + spaceY))
                        else:
                            area.moveTo(QtCore.QPoint(item_area.right() + spaceX, y))
                if area.right() > rect.right() or area.bottom() - y > lineHeight:
                    y = y + lineHeight + spaceY
                    area.moveTo(QtCore.QPoint(line_start, y))
                    lineHeight = 0
                    current_line_items = [area]
                else:
                    i = 0
                    for line_item in current_line_items:
                        if line_item.left() > area.left():
                            break
                        i = i + 1
                    current_line_items.insert(i, area)
            else:
                current_line_items.append(area)
            lineHeight = max(lineHeight, area.height())
            if not testOnly:
                item.setGeometry(area)
            x = area.right() + spaceX

        height = y + lineHeight + self.contentsMargins().bottom()
        return height


class LauncherDialog(QtWidgets.QDialog):

    def __init__(self, parent, session):
        from kabaret.app import resources
        import six

        super(LauncherDialog, self).__init__(parent)
        self.setObjectName("App Launcher")
        self.setWindowTitle(self.objectName())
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
        launcher_oid = ''
        try:
            launcher_oid = self.session.cmds.Flow.call('/'+root_oid, 'get_launcher_oid', [], {})
        except AttributeError:
            raise RuntimeError("Cannot fetch tools from %r" % root_oid)
        if launcher_oid:
            actions = self.session.cmds.Flow.get_object_actions(launcher_oid)
            groups = dict()
            for id, group, name, info in actions:
                if group not in groups:
                    groups[group] = []
                groups[group].append(info)
            for group, actions in groups.items():
                group_box = QtWidgets.QGroupBox(self)
                group_box.setTitle(group)
                group_layout = FlowLayout()
                group_layout.setSpacing(5)
                group_box.setLayout(group_layout)

                main_layout.addWidget(group_box)
                for action_info in actions:
                    enabled = action_info.get('ui', {}).get('enabled', True)
                    icon_name = action_info.get('action_icon') or 'action'
                    if isinstance(icon_name, six.string_types):
                        icon_ref = ('icons.flow', icon_name)
                    else:
                        icon_ref = icon_name
                    oid = action_info['oid']
                    label = action_info.get('ui', {}).get('label')
                    if not label:
                        label = self.session.cmds.Flow.split_oid(oid)[-1][0].title()

                    button = QtWidgets.QToolButton(self)
                    button.setMinimumSize(45, 45)
                    button.setText(label)
                    button.setToolTip(label)
                    button.setEnabled(enabled)
                    button.setIcon(resources.get_icon(icon_ref, for_widget=button))
                    button.setIconSize(button.minimumSize()*0.75)

                    button.clicked.connect(lambda _oid=oid, _self=self: _self.run_action(_oid))

                    self.buttons[oid] = button
                    group_layout.addWidget(button)

                group_box.setMinimumSize(165, 60)
                group_box.setMaximumSize(max(60 * len(actions), 200), 1000)
        self.resize(370, 150)
        QtCore.QTimer.singleShot(100, lambda dialog=self:dialog.setFixedSize(dialog.size()))

    def flow_view(self):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
        return self.session.find_view(FlowView.view_type_name())

    def run_action(self, oid):
        try:
            self.flow_view().flow_page.show_action_dialog(oid)
        except Exception as e:
            button = self.buttons[oid]
            QtWidgets.QMessageBox.critical(self, "Launch Tool Error",
                                           "Cannot run %s:\n%s" % (button.text(), e.message))
            self.reject()
        else:
            self.accept()
        self.close()
