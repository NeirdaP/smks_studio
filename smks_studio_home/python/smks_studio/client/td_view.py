import sys
import os

from client.qt.find_qt import QtGui, QtCore
from client.qt.widgets.view import View


class TDView(View):

    def __init__(self, client, parent, main_window, context_oid=None):
        self.context_oid = context_oid
        self._deleted = False
        self._tool_types = {}
        super(TDView, self).__init__(client, parent, main_window)

    def _build(self, top_parent, top_layout, scrolled_parent, header_parent, header_layout):
        # Rename the view menu (named after the default title which is the class name which is geeky...)
        self.view_menu.setTitle('TD Tools')

        # Options Menu

        self.options_menu = self.menubar.addMenu('Options')

        #        a = self.options_menu.addAction('Group Relations')
        #        a.setCheckable(True)
        #        a.setChecked(False)
        #        a.toggled.connect(self._toggle_group_relations)
        #
        #        self._toggle_hidden_members_action = self.options_menu.addAction('Show Hidden Members')
        #        self._toggle_hidden_members_action.setCheckable(True)
        #        self._toggle_hidden_members_action.setChecked(False)
        #        self._toggle_hidden_members_action.toggled.connect(self._toggle_hidden_members)
        #
        #        self._toggle_protected_members_action = self.options_menu.addAction('Show Protected Members')
        #        self._toggle_protected_members_action.setCheckable(True)
        #        self._toggle_protected_members_action.setChecked(False)
        #        self._toggle_protected_members_action.toggled.connect(self._toggle_protected_members)
        #
        #        a = self.options_menu.addAction('Show Geeky Tooltips')
        #        a.setCheckable(True)
        #        a.setChecked(False)
        #        a.toggled.connect(self._toggle_geek_tooltip)

        self.options_menu.addSeparator()
        self.options_menu.addAction('New View', self.duplicate_view)
        self.options_menu.addSeparator()
        self.options_menu.addAction('Reload TD Pluings', self.reload_plugins)

        # GUI

        self.toolbar = QtGui.QToolBar(top_parent)
        top_layout.addWidget(self.toolbar)

        scrolled_parent.setLayout(QtGui.QVBoxLayout())
        scrolled_parent.layout().setContentsMargins(1, 1, 1, 1)

        self.host = TDToolHost(self, scrolled_parent)
        scrolled_parent.layout().addWidget(self.host)

        # Handlers
        self.client.add_ready_handler(self.on_client_ready)
        # self.client.subscribe('Users.data_update.flow_bookmarks', self._on_flow_bookmarks_message)
        # self.client.subscribe('Projects.current_project', self._on_current_project_message)

        # self.add_header_tool('ID', 'Test', 'This is a test...', self.on_tool)

    def on_tool(self, *args, **kwargs):
        print 'on_tool', args, kwargs

    def on_client_ready(self):
        if self._deleted:
            return
        self.client.log('TDView connects')

        self.reload_plugins()

    def duplicate_view(self, *extra_args, **extra_kwargs):
        # TODO: show the same td widget on the new view...
        return self._main_window.add_view(self.view_type_name(), area=QtCore.Qt.RightDockWidgetArea, *extra_args,
                                          **extra_kwargs)

    def get_plugin_paths(self):
        path = []
        if 'SMKS_PROJECT_TOOLS_PATH' in os.environ:
            path.append(os.environ['SMKS_PROJECT_TOOLS_PATH'])
        return path

    def _load_plugin_path(self, path):
        print '-> TDView loading plugin path:', path
        remove_it = False
        if path not in sys.path:
            remove_it = True
            sys.path.insert(0, path)

        try:
            del sys.modules['td_tools_plugin']
        except KeyError:
            pass

        try:
            import td_tools_plugin  # @UnresolvedImport
        except Exception, err:
            import traceback
            traceback.print_exc()
            print 'WARNING: Could not import td_tools_plugin from path %r (%s)' % (path, err)
            return
        else:
            pass  # reload(td_tools_plugin)
        finally:
            if remove_it:
                sys.path.remove(path)

        try:
            tool_types = td_tools_plugin.get_tool_types()
        except Exception, err:
            import traceback
            traceback.print_exc()
            print 'WARNING: Could not call td_tools_plugin.get_tool_types() from path %r (%s)' % (path, err)
            return

        try:
            self._tool_types.update(tool_types)
        except Exception, err:
            import traceback
            traceback.print_exc()
            print 'WARNING: wrong return value (not a dict?) for td_tools_plugin.get_tool_types() from path %r (%s)' % (
            path, err)
            return

    def reload_plugins(self):
        # use env vars to find plugin packages, import them and call get_tool_classes()
        self.host.clear()

        for path in self.get_plugin_paths():
            self._load_plugin_path(path)

        self._update_menus()

    def _update_menus(self):
        self.view_menu.clear()
        for name, type in sorted(self._tool_types.items()):
            self.view_menu.addAction(name, lambda T=type: self.load_tool(T))

    def load_tool(self, tool_type):
        self.toolbar.clear()
        self.host.load(tool_type)

    def on_hide(self):
        '''
        Beware that consecutive hide/show happens when floating a view...
        '''
        # forward to plugin ? (so that it can stop listening to selection and stuff ?
        self.host.on_hide()

    def on_show(self):
        '''
        Beware that consecutive hide/show happens when floating a view...
        '''
        # forward to plugin ? (so that it can start listening to selection and stuff ?
        self.host.on_show()


class TDToolHost(QtGui.QWidget):

    def __init__(self, view, parent):
        super(TDToolHost, self).__init__(parent)
        self.view = view
        self.tool = None
        lo = QtGui.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lo)

    def clear(self):
        self.view.toolbar.clear()
        layout = self.layout()
        while layout.count():
            child = layout.takeAt(0)
            w = child.widget()
            if w:
                if w is self.tool:
                    w.on_die()
                child.widget().deleteLater()
        self.tool = None

    def on_hide(self):
        print 'TD Tool Hides', self

    def on_show(self):
        print 'TD Tool Shows', self

    def load(self, tool_type):
        if self.tool is not None:
            self.clear()
        self.tool = tool_type(self.view.client, self.view.toolbar, self)
        self.layout().addWidget(self.tool)

    def ensure_visible(self, w):
        self.view._scroll_area.ensureWidgetVisible(w)


class TDTool(QtGui.QWidget):

    def __init__(self, client, toolbar, parent):
        super(TDTool, self).__init__(parent)
        self.client = client
        self.toolbar = toolbar
        self.build()

    def build(self):
        pass

    def ensure_visible(self, w):
        self.parentWidget().ensure_visible(w)

    def on_hide(self):
        pass

    def on_show(self):
        pass

    def on_die(self):
        pass
