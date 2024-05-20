from kabaret.app import resources
from qtpy import QtWidgets, QtCore, QtGui


ARROW_ICON = resources.get_icon(("icons.flow", "arrow"))
ARROW_PIXMAP = resources.get_pixmap("icons.flow", "arrow")


class CastingManager(QtWidgets.QWidget):

    def __init__(self, ref_entity, managed_entity, parent=None):
        from kabaret.app import resources
        super().__init__(parent, QtCore.Qt.Window)

        self.setWindowTitle("Casting Manager")
        self.setWindowIcon(resources.get_icon(("icons.flow", "casting")))

        self.setLayout(QtWidgets.QVBoxLayout())
        casting_manager_widget = CastingManagerWidget(ref_entity, managed_entity)
        self.layout().addWidget(casting_manager_widget)


class CastingList(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super(CastingList, self).__init__(parent)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self._item_context_menu_callback = None
        self.setLayout(QtWidgets.QVBoxLayout())

        self.filter_field = QtWidgets.QLineEdit(self)
        self.list_widget = QtWidgets.QListWidget(self)

        self.filter_field.setPlaceholderText("Filter...")
        self.filter_field.editingFinished.connect(self._filter_casting)
        self.filter_field.setShortcutEnabled(QtGui.QKeySequence.Undo, False)

        self.layout().addWidget(self.filter_field)
        self.layout().addWidget(self.list_widget)

    def _filter_casting(self):
        self.apply_filter(self.filter_field.text())

    def apply_filter(self, name_filter):
        name_filter = name_filter.lower()
        items = [self.list_widget.item(i) for i in range(self.list_widget.count())]
        if not name_filter:
            for item in items:
                item.setHidden(False)
        else:
            for item in items:
                if name_filter in item.text().lower():
                    item.setHidden(False)
                else:
                    item.setHidden(True)

    def set_item_context_callback(self, callback):
        self._item_context_menu_callback = callback

    def contextMenuEvent(self, event):
        pos = event.pos()
        item_widget = self.itemAt(pos)
        if item_widget and self._item_context_menu_callback:
            self._item_context_menu_callback(item_widget)

    def selectionChanged(self, selected, deselected):
        super(CastingList, self).selectionChanged(selected, deselected)

        try:
            import maya.cmds as cmds
            len(cmds.fileInfo(query=True))  # handle completion kit
        except (ImportError, TypeError):
            pass
        else:
            from ..utils import list_objects_in_namespace
            selected_contents = []
            for selected in self.selectedItems():
                meshes = []
                for mesh in cmds.ls(cmds.namespaceInfo(selected.text(), ls=True), visible=True):
                    shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)
                    if shape:
                        shape = shape[-1]
                        shape_type = cmds.nodeType(shape) or ''
                        try:
                            if 'mesh' in (cmds.nodeType(shape) or ''):
                                meshes.append(mesh)
                            if 'gpu' in shape_type:
                                meshes.append(mesh)
                                meshes += cmds.listRelatives(mesh, p=True)
                        except RuntimeError as e:
                            print(e)
                        else:
                            if len(meshes) > 10:
                                break
                selected_contents += meshes
            cmds.select(list(selected_contents))


class CastingLists(QtWidgets.QWidget):

    def __init__(self, casting_manager):
        super(CastingLists, self).__init__(casting_manager)
        self.setStyleSheet("QListWidget, QLineEdit {"
                           "    background: rgb(30, 30, 50);"
                           "    color: rgb(255, 255, 224);"
                           "}"
                           
                           
                           "QToolTip {"
                           "   background-color: rgb(255, 255, 255"
                           "   color: rgb(255, 255, 224);"
                           "}"
                           )
        self._items = []
        self._casting_manager = casting_manager

        layout = QtWidgets.QHBoxLayout()
        self.setLayout(layout)
        self._uncasted_list = CastingList()
        self._casted_list = CastingList()
        self._add_button = QtWidgets.QPushButton()
        self._add_button.setToolTip("Add to casting")
        self._add_button.setIcon(ARROW_ICON)
        self._remove_button = QtWidgets.QPushButton()
        self._remove_button.setToolTip("Remove from casting")
        t = QtGui.QTransform()
        t.rotate(180)
        _image = QtGui.QPixmap(ARROW_PIXMAP)
        _transformed_image = _image.transformed(t)
        self._remove_button.setIcon(_transformed_image)

        buttons = QtWidgets.QWidget()
        buttons.setStyleSheet("QAbstractButton {"
                              "     background: rgb(50, 50, 80);"
                              "}"
                              "QAbstractButton::checked {"
                              "     background: rgb(20, 20, 50);"
                              )

        buttons_layout = QtWidgets.QVBoxLayout()
        buttons.setLayout(buttons_layout)

        casted_group = QtWidgets.QGroupBox("Casted")
        casted_group.setLayout(QtWidgets.QVBoxLayout())
        casted_group.layout().addWidget(self._casted_list)

        uncasted_group = QtWidgets.QGroupBox("Uncasted")
        uncasted_group.setLayout(QtWidgets.QVBoxLayout())
        uncasted_group.layout().addWidget(self._uncasted_list)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self._add_button)
        buttons_layout.addWidget(self._remove_button)
        buttons_layout.addStretch()

        layout.addWidget(uncasted_group, 40)
        layout.addWidget(buttons, 10)
        layout.addWidget(casted_group, 40)

        self.configure_widgets()

    def configure_widgets(self):
        for list_widget in (self._uncasted_list.list_widget, self._casted_list.list_widget):
            list_widget.setSortingEnabled(True)
            list_widget.setSelectionMode(list_widget.ExtendedSelection)
        self._add_button.clicked.connect(self.cast_selected)
        self._remove_button.clicked.connect(self.uncast_selected)

    def cast_selected(self):
        casted = dict()
        for selected in self._uncasted_list.list_widget.selectedItems():
            self._uncasted_list.list_widget.takeItem(self._uncasted_list.list_widget.row(selected))
            self._casted_list.list_widget.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        self._casting_manager.cast(casted)

    def uncast_selected(self):
        casted = dict()
        for selected in self._casted_list.list_widget.selectedItems():
            self._casted_list.list_widget.takeItem(self._casted_list.list_widget.row(selected))
            self._uncasted_list.list_widget.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        self._casting_manager.uncast(casted)

    def clear(self):
        self._uncasted_list.list_widget.clear()
        self._casted_list.list_widget.clear()

    def set_casting(self, casting):
        self._items = []

        for namespace, info in casting.items():
            item = QtWidgets.QListWidgetItem()
            self._uncasted_list.list_widget.addItem(item)
            item.setText(namespace)
            item._casting_info = info
            item._namespace = namespace
            self._items.append(item)

    def enable(self):
        self._add_button.setEnabled(True)
        self._remove_button.setEnabled(True)

    def disable(self):
        self._add_button.setEnabled(False)
        self._remove_button.setEnabled(False)

    def update_casted(self, casting):
        to_cast = []
        to_uncast = []

        count = self._casted_list.list_widget.count()
        row = 0
        while row < count:
            item = self._casted_list.list_widget.item(row)
            if item.text() not in casting:
                item = self._casted_list.list_widget.takeItem(row)
                count -= 1
                to_uncast.append(item)
            else:
                row += 1

        count = self._uncasted_list.list_widget.count()
        row = 0
        while row < count:
            item = self._uncasted_list.list_widget.item(row)
            if item.text() in casting:
                item = self._uncasted_list.list_widget.takeItem(row)
                count -= 1
                to_cast.append(item)
            else:
                row += 1

        for item in to_cast:
            self._casted_list.list_widget.addItem(item)
        for item in to_uncast:
            self._uncasted_list.list_widget.addItem(item)


class CastingManagerWidget(QtWidgets.QWidget):

    def __init__(self, ref_entity, managed_entity, parent=None):
        super().__init__(parent)
        self.ref_entity_with_casting = ref_entity
        self.managed_entity = managed_entity
        self._casting_info = None

        self.setLayout(QtWidgets.QVBoxLayout())
        self.casting_lists = CastingLists(self)

        self.layout().addWidget(self.casting_lists)

        self.init_casting()

    def init_casting(self):
        self.update_casting()
        self.casting_lists.update_casted(self.managed_entity.casting.mapped_names())

    def apply_filter(self, string_filter):
        self.casting_lists.apply_filter(string_filter)

    def cast(self, casted):
        for item in casted.values():

            kabaret_object = self.managed_entity.root().get_object(item["asset_oid"])

            self.managed_entity.casting.add(
                kabaret_object,
                item["ref_id"]
            )

    def uncast(self, casted):
        print(casted)
        for item in casted.values():
            if self.managed_entity.casting.has_mapped_name(item["namespace"]):
                self.managed_entity.casting.remove(item["namespace"])

    def update_casting(self):
        self.casting_lists.clear()

        if not self._casting_info:
            self._casting_info = self.ref_entity_with_casting.get_casting_info()
        self.casting_lists.set_casting(self._casting_info)

    def get_casting_info(self):
        return self._casting_info
