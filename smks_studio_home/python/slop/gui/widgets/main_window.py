'''


'''
import sys
import traceback

from ..qt import QtCore, QtWidgets

from . import input_dialog

from .scene_view import SceneView
from .opinions_view import OpinionView
from .item_opinions_view import ItemOpinionView
from .console_view import ConsoleView
from .event_log_view import EventLog
from .wizard_view import WizardView


class ErrorCatcher(QtWidgets.QLineEdit):
    def __init__(self, parent=None):
        super(ErrorCatcher, self).__init__(parent)
        self.setReadOnly(True)
        
        self._orig_excepthook = sys.excepthook
        sys.excepthook = self.excepthook
    
        self.stack = []
        
    def excepthook(self, etype, evalue, etb):
        self.stack.append((etype, evalue, etb))
        self.show_err(etype, evalue, etb)
        self._orig_excepthook(etype, evalue, etb)
        
    def show_err(self, etype, evalue, etb):
        self.setText(str(evalue))
        self.setStyleSheet('QLineEdit { background-color: #FF8888; color: #000000; }')

    def clear(self):    
        self.setText('')
        self.setStyleSheet('')
        self.stack = []
          
    def contextMenuEvent(self, event):
        menu = QtWidgets.QMenu(self)
        menu.addAction('Clear', self.clear)
        
        for etype, evalue, etb in self.stack:
            sub = menu.addMenu(str(evalue)[:100])
            for line in traceback.format_exception(etype, evalue, etb, limit=50):
                sub.addAction(line)
            
        std_menu = self.createStandardContextMenu()
        std_menu.setTitle('Edit')
        menu.addSeparator()
        menu.addMenu(std_menu)
        menu.exec_(event.globalPos())
        menu.deleteLater()
        
class DockTitleBar(QtWidgets.QWidget):
    def __init__(self, main_window, dock, view):
        super(DockTitleBar, self).__init__(dock)
        self.mw = main_window
        self.dock = dock
        self.dock.topLevelChanged.connect(self.on_floating)
        self.view = view
        
        self.maximize_butt = None
        self.maximized = False
        self.installed = False

        try:
            self.view.set_on_view_title_change(self.on_view_title_change)
        except:
            self.installed = False
        else:
            try:
                self.install_tools()
            except:
                self.installed = False
            else:
                self.installed = True
                
    def sizeHint(self):
        return QtCore.QSize(5,5)
    
    def minimumSizeHint(self):
        return QtCore.QSize(5,5)
    
    def install_tools(self):        
        self.maximize_butt = self.view.add_header_tool(
            'titleBarMaximize', 
            self.maximized and '-' or '+',
            'Toggle Maximize', 
            lambda tb=self: self.mw.toggle_maximized_dock(tb)
        )
        self.view.add_header_tool(
            'titleBarFloat', '>', 'Detach View', self.float_dock
        )
        self.view.add_header_tool(
            'titleBarClose', 'X', 'Hide View', self.hide_dock
        )
        self.installed = True
    
    def uninstall_tools(self):
        #TODO: shouln't a Hide be enough?
        self.view.remove_header_tool('titleBarMaximize')
        self.view.remove_header_tool('titleBarFloat')
        self.view.remove_header_tool('titleBarClose')

    def on_view_title_change(self):
        self.dock.setWindowTitle(self.view.view_title())
        
    def on_floating(self, b):
        if b:
            self.dock.setTitleBarWidget(None)
            self.uninstall_tools()
        else:
            self.dock.setTitleBarWidget(self)
            self.install_tools()
                
    def float_dock(self):
        if self.maximized:
            self.mw.toggle_maximized_dock(self)
        self.dock.setFloating(True)
    
    def hide_dock(self):
        self.dock.hide()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, app, parent=None, title=None):
        super(MainWindow, self).__init__(parent)

        self.app = app

        self.resize(QtCore.QSize(800,800))

        self.status_bar = self.statusBar()
        if title is not None:
            self.setWindowTitle(title)
        self.status_bar.showMessage("Welcome to %s"%(title,))

        self._progress_bar = QtWidgets.QProgressBar()
        self._progress_bar.setMinimum(0)
        self._progress_bar.setMaximum(100)
        self._progress_bar.reset()
        self.status_bar.addPermanentWidget(self._progress_bar)

        self._error_handler = ErrorCatcher()
        self.status_bar.addPermanentWidget(self._error_handler)
        
        self.setDockNestingEnabled(True)
        self._docks = []
        self._maximised_to_restore = None
        
        self._toolbars = {}
        
        mb = self.menuBar()
        if not mb:
            mb = QtWidgets.QMenuBar(None)
            self.setMenuBar(mb)
        
        # Scene Menu
        scene_menu = mb.addMenu('Session')
        scene_menu.addAction('Quit', self.close)
        
        # View Menu
        view_menu = mb.addMenu('Views')
        view_menu.addAction('Add Event Log', lambda T=EventLog: self.add_view(Type=T, area=QtCore.Qt.BottomDockWidgetArea))
        view_menu.addAction('Add Console', lambda T=ConsoleView: self.add_view(Type=T, area=QtCore.Qt.BottomDockWidgetArea))
        
        # App config
        self.app.set_message(self._app_message)
        self.app.set_progress(self._app_progress)

        # Central and other Views
        self._central_view = SceneView(self.app, self)
        self._maximize_central_view_butt = self._central_view.add_header_tool(
            'centralViewMaximize', '+',
            'Toggle Maximize', 
            self.toggle_maximized_dock
        )
        self.setCentralWidget(self._central_view)
                
        self.add_view(Type=OpinionView, area=QtCore.Qt.LeftDockWidgetArea, visible=False)
        self.add_view(Type=ItemOpinionView, area=QtCore.Qt.RightDockWidgetArea, visible=True)
        self.add_view(Type=EventLog, area=QtCore.Qt.BottomDockWidgetArea, visible=False)
        self.add_view(Type=ConsoleView, area=QtCore.Qt.BottomDockWidgetArea, visible=False)
        self.add_view(Type=WizardView, area=QtCore.Qt.TopDockWidgetArea, visible=False)

        self.app.set_message(self._app_message)
        self.app.set_progress(self._app_progress)

        # Plugins GUI
        plugin_manager = self.app.plugins()
        plugin_manager._set_gui(self)
        plugin_manager.install_gui()

    def closeEvent(self, event):
        from qtpy.QtWidgets import QMessageBox

        super(MainWindow, self).closeEvent(event)
        current_stage = self.app.session().stage()
        stages = [current_stage] + current_stage.get_included_stages(True)
        stages_to_save = []
        for stage in stages:
            if stage.need_save():
                stages_to_save.append(stage.uid())
                break
        if not stages_to_save:
            event.accept()
            return
        result = QMessageBox.question(self, "Save ?",
                                      "There is some unsaved changes.\nSave stages before close ?",
                                      QMessageBox.Cancel | QMessageBox.No | QMessageBox.Yes)
        if result == QMessageBox.Cancel:
            event.ignore()
        else:
            event.accept()
            if result == QMessageBox.Yes:
                self.app.cmds.ctrl.item_opinions.save_stages(stages_to_save[0], stages_to_save)

    def get_scene_selected_items(self):
        return self._central_view._selected_items_id()

    def add_key_handler(self, key, callback):
        self._central_view.add_key_handler(key, callback)

    def _app_message(self, msg):
        print('SLOP Message:', msg)
        self.status_bar.showMessage(msg)

    def _app_progress(self, title, step, nb_step):
        self._app_message('%s %i/%i'%(title, step, nb_step))

    def get_toolbar(self, title):
        return self._toolbars.get(title, None)
    
    def add_toolbar(self, title):
        tb = self.addToolBar(title)
        tb.setObjectName('toolbar_'+title)
        self._toolbars[title] = tb
        return tb
        
    def add_view(self, Type=None, area=None, visible=True):        
        view = Type(self.app, self)
        
        dock = QtWidgets.QDockWidget(view.view_title(), self)
        dock.setObjectName('Dock_%s_%i'%(view.view_title(), len(self._docks),))
        self._docks.append(dock)
        
        dock.setWidget(view)
        tb = DockTitleBar(self, dock, view)
        if tb.installed:
            dock.setTitleBarWidget(tb)
        else:
            tb.deleteLater()
        
        area = area or QtCore.Qt.RightDockWidgetArea
        self.addDockWidget(area, dock)
        
        if not visible:
            dock.hide()
            
        return view

    def toggle_maximized_dock(self, titlebar=None, button=None):
        if titlebar is not None:
            button = titlebar.maximize_butt
            keeped = titlebar.dock
        else:
            button = self._maximize_central_view_butt
            keeped = self._central_view
            
        if self._maximised_to_restore is None:
            if button is not None:
                button.setText('-')
            self._maximised_to_restore = self.saveState()
            for d in self._docks:
                if d is keeped:
                    continue
                d.hide()
            if keeped is not self._central_view:
                self._central_view.hide()
            
        else:
            if button is not None:
                button.setText('+')
            self._central_view.show()
            self.restoreState(self._maximised_to_restore)
            self._maximised_to_restore = None
    
    def get_inputs(self, input_request):
        if 'form' in input_request.type:
            dialog = input_dialog.InputDialog(self.app, self, input_request)
            input_request = dialog.get_inputs()
            dialog.exec_()
            dialog.deleteLater()
        elif 'file' in input_request.type:
            if 'save' in input_request.mode:
                filename, ok = QtWidgets.QFileDialog.getSaveFileName(self,
                                                                     filter=input_request.filter,
                                                                     dir=input_request.start_path)
            else:
                filename, ok = QtWidgets.QFileDialog.getOpenFileName(self,
                                                                    filter=input_request.filter,
                                                                    dir=input_request.start_path)
            if ok is not False and filename:
                input_request.set_result(filename)
        return input_request
