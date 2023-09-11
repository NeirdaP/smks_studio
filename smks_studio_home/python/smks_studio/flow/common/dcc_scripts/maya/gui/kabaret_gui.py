"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

try:
    from shiboken import wrapInstance
except ImportError:
    from shiboken2 import wrapInstance
from qtpy import QtCore, QtWidgets

from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager
from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksDialogView

from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView as _FlowContextView, FlowView
from kabaret.app.ui.gui.widgets.flow.flow_view import CustomPageHost, FlowDialogView

from smks_kabaret.app.ui.gui.widgets.flow.flow_form import SmksFlowForm, SmksActionField

from smks_studio.resources import gui as _  # Import resources, Do not remove


def exec_instruction(instruction_string, locals):
    exec(instruction_string, globals(), locals)


class MayaWindowManager(SmksWindowManager):

    def __init__(self, session):
        SmksWindowManager.__init__(self, session, self.find_main_window(), True)

    def find_main_window(self):
        from maya import OpenMayaUI as omui
        from qtpy import QtWidgets
        main_window_ptr = omui.MQtUtil.mainWindow()
        try:
            main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
        except NameError:  # python3
            main_window = wrapInstance(int(main_window_ptr), QtWidgets.QMainWindow)
        return main_window

    def dock_closed(self, dock, view):
        view.about_to_delete()
        self._docks.remove(dock)
        dock.deleteLater()
        if not self._docks:
            self.session.close()

    def create_docked_view_dock(self, view, hidden=False, area=None):
        dock = MayaDock(self.dock_closed, view, self.main_window)
        dock.setObjectName('Kabaret_%i' % (len(self._docks),))
        dock.setWindowTitle("Kabaret Context")
        # Auto tabify views of matching type name:
        self._docks.append(dock)
        dock.show_dock()
        if hidden:
            dock.hide()
        return dock


class MayaDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    def __init__(self, dock_closed_callback, view, parent=None):
        super(MayaDock, self).__init__(parent)
        self.setLayout(QtWidgets.QVBoxLayout())
        self.view = view
        self.setWidget(view)
        self.workspace_control = ""
        self._delete_callback = dock_closed_callback
    def setWidget(self, widget):
        child = self.layout().takeAt(0)
        while child:
            child.deleteLater()
            child = self.layout().takeAt(0)
        self.layout().addWidget(widget)

    def save_ui(self):
        settings = QtCore.QSettings()
        settings.setValue("kabaret/%s/showRepr" % self.workspace_control, self.showRepr())

    def show_dock(self):
        import maya.cmds as cmds

        self.show(dockable=True, area='left', floating=False, width=250)

        if int(cmds.about(version=True)) > 2015:
            # TODO: optimize this function to reduce the cmds.workspaceControl calls, maybe we can find directly
            # the good workspace

            self.workspace_control = self.objectName() + "WorkspaceControl"
            workspaces = cmds.lsUI(type='workspaceControl')
            sibling_workspace = ''

            if cmds.workspaceControl(self.workspace_control, q=True, exists=True):  # Check if workspace exists
                for workspace in workspaces:
                    if not cmds.workspaceControl(workspace, q=True, exists=True):
                        continue
                    if not cmds.workspaceControl(workspace, q=True, visible=True):
                        continue
                    if "ChannelBoxLayerEditor" in workspace:
                        sibling_workspace = workspace
                        break
                # Put the workspace_control into the ChannelBoxLayer tab
                if sibling_workspace:
                    cmds.workspaceControl(self.workspace_control, e=True,
                                          tabToControl=[sibling_workspace, -1])

        # settings = QtCore.QSettings()
        # showRepr = str(settings.value("kabaret/%s/showRepr" % self.workspace_control, ''))
        # if showRepr and 'left' not in showRepr:
        #     exec_instruction('self.' + showRepr, {'self': self})
        return self

    def moveEvent(self, event):
        super(MayaDock, self).moveEvent(event)
        self.save_ui()

    def resizeEvent(self, event):
        super(MayaDock, self).resizeEvent(event)
        self.save_ui()

    def floatingChanged(self, isFloating):
        self.save_ui()

    def dockCloseEventTriggered(self):
        self.delete_instances()

    def closeEvent(self, event):
        super(MayaDock, self).closeEvent(event)
        self.save_ui()
        self._delete_callback(self, self.view)

    def delete_instances(self):
        import maya.cmds as cmds

        if int(cmds.about(version=True)) > 2015:
            if self.workspace_control:
                cmds.deleteUI(self.workspace_control, control=True)
        self.setParent(None)


class MayaActionField(SmksActionField):
    def build(self):
        super(MayaActionField, self).build()
        self.setItemWidget(1, None)

        w = QtWidgets.QWidget()
        l = QtWidgets.QHBoxLayout()
        w.setLayout(l)
        l.setContentsMargins(0, 1, 0, 2)
        l.addWidget(self.button)

        self.setItemWidget(0, w)


class MayaFlowForm(SmksFlowForm):

    def __init__(self, page, parent):
        super(MayaFlowForm, self).__init__(page, parent)
        self.setIndentation(5)
        self.setStyleSheet(
            """
            QLabel[title="true"]  {
                font-weight: bold;
            }
            QTreeView[form_tree="true"] {
                border: 0;
                outline: none;
                background: palette(window);
            }
            QTreeView[form_tree="true"]:item:selected {background: palette(highlight);}
            """
        )

    def create_field(self, parent_item, related_oid, name,
                     relation_type, is_action, is_map, ui_config):
        session = self.page.session

        if is_action:
            return MayaActionField(parent_item, session, related_oid, ui_config)
        return super(MayaFlowForm, self).create_field(parent_item, related_oid, name,
                                                      relation_type, is_action, is_map, ui_config)


class MayaFlowPage(QtWidgets.QWidget):

    def __init__(self, parent, view, start_oid, root_oid):
        super(MayaFlowPage, self).__init__(parent)

        self._current_oid = start_oid
        self._current_oid = root_oid

        self.view = view
        self.session = view.session

        self.custom_page_host = CustomPageHost(self)
        self.custom_page_host.hide()
        self.form = MayaFlowForm(self, self)

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.setLayout(lo)
        lo.addWidget(self.form, 100)
        lo.addWidget(self.custom_page_host, 100)

        self._source_view_id = None

    def minimumSizeHint(self):
        return super().minimumSizeHint() * 1.2

    def root_oid(self):
        return self._root_oid

    def current_oid(self):
        return self._current_oid

    def set_source_view_id(self, source_view_id):
        '''
        Used by run_action to find affected vie by stuffs like 'goto' request
        '''
        self._source_view_id = source_view_id

    def open(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def goto(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def goto_connected(self, oid):
        self._current_oid = self.session.cmds.Flow.resolve_path(oid)
        self.refresh()

    def show_action_dialog(self, action_oid):
        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self.run_action(action_oid, None)
            return

        dialog = SmksDialogView(
            self.session,
            view_id=None,
            source_view_id=self.view.view_id(),
            parent_widget=self.view,
            start_oid=action_oid,
            root_oid=action_oid,
            form_config=self.form.config()
        )
        dialog.show()

    def run_action(self, action_oid, button):

        result = self.session.cmds.Flow.run_action(action_oid, button)
        result = result or {}

        if result.get('refresh', False):
            self.refresh()

        goto_oid = result.get('goto')
        if goto_oid is not None:
            target = result.get('goto_target', self._source_view_id)
            if target is None:
                target = self.view.view_id()
            view_type_name = result.get('goto_target_type', 'Flow')
            view = self.session.find_view(
                view_type_name=view_type_name,
                view_id=target
            )
            if view is None:
                new_view_id = None
                if target != '_NEW_':
                    new_view_id = target
                view = self.session.add_view(
                    view_type_name=view_type_name,
                    view_id=new_view_id
                )
            view.goto_request(goto_oid)

        next_oid = result.get('next_action')
        if next_oid is not None:
            if self.current_oid() == action_oid:
                self.goto(next_oid)
            else:
                self.show_action_dialog(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.view.on_action_result_close()

    def clear(self):
        self.form.clear()

    def refresh(self):
        from smks_studio.gui.map_browser_widget import MapBrowserPage

        oid = self.current_oid()
        view_title = self.session.cmds.Flow.get_source_display(oid)
        self.view.set_view_title(view_title)

        self.clear()

        ui = self.session.cmds.Flow.get_object_ui(oid)
        custom_page = ui.get('custom_page')
        if custom_page:
            self.custom_page_host.host(oid, custom_page)
            self.form.hide()
        elif self.session.cmds.Flow.is_map(oid):
            custom_page = MapBrowserPage.__module__ + '.' + MapBrowserPage.__name__
            self.custom_page_host.host(oid, custom_page)
            self.form.hide()
        else:
            self.custom_page_host.unhost()
            self.form.show()
            self.form.build_roots(oid)

    def receive_event(self, event, data):
        if event == 'flow_touched':
            oid = data['oid']
            if not oid:
                return
            self.custom_page_host.dispatch_touch_event(oid)
            root = self.form.invisibleRootItem()
            for i in range(root.childCount()):
                item = root.child(i)
                item.on_touch_event(oid=oid)


class MayaFlowContextView(_FlowContextView):

    @classmethod
    def view_type_name(cls):
        return FlowView.view_type_name()

    def build_top(self, top_parent, top_layout, header_parent, header_layout):
        pass

    def build_page(self, main_parent):
        self.flow_page = MayaFlowPage(
            main_parent, self, self._start_oid, self._root_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()
