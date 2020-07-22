'''
    smks_studio.organ Maya Startup Stuff
'''

import os
import logging
import getpass


_MWW = None
_SESSION = None


def exec_instruction(instruction_string, locals):
    exec(instruction_string, globals(), locals)


def install_kabaret_ui_client():
    import maya.utils
    from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance
    from qtpy import QtCore, QtWidgets

    from kabaret.app.session import KabaretSession
    from kabaret.app.ui.gui.widgets.main_window import MainWindowManager
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView as _FlowContextView, FlowView

    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    global _SESSION

    class MayaDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

        def __init__(self, dock_closed_callback, view, parent=None):
            super(MayaDock, self).__init__(parent)
            self.setLayout(QtWidgets.QVBoxLayout())
            self.view = view
            self.setWidget(view)
            self.workspace_control = ""
            self._delete_callback = dock_closed_callback

        def __del__(self):
            self.save_ui()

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
            from maya import OpenMayaUI as omui
            import maya.cmds as cmds

            self.show(dockable=True, area='left', floating=False, width=150)

            if int(cmds.about(version=True)) > 2015:
                self.workspace_control = self.objectName() + "WorkspaceControl"
                workspaces = cmds.lsUI(type='workspaceControl')
                sibling_workspace = ''

                if cmds.workspaceControl(self.workspace_control, q=True, exists=True):
                    for workspace in workspaces:
                        if not cmds.workspaceControl(workspace, q=True, exists=True):
                            continue
                        if not cmds.workspaceControl(workspace, q=True, visible=True):
                            continue
                        if 'main' in workspace.lower() or 'supa' in workspace.lower():
                            sibling_workspace = workspace
                            break
                    if sibling_workspace:
                        cmds.workspaceControl(self.workspace_control, e=True,
                                              dockToPanel=[sibling_workspace, 'left', True])

            settings = QtCore.QSettings()
            showRepr = str(settings.value("kabaret/%s/showRepr" % self.workspace_control, ''))
            if showRepr and 'left' not in showRepr:
                exec_instruction('self.' + showRepr, {'self': self})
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
            self.save_ui()
            self.delete_instances()

        def delete_instances(self):
            import maya.cmds as cmds

            if int(cmds.about(version=True)) > 2015:
                if self.workspace_control:
                    cmds.deleteUI(self.workspace_control, control=True)
            self.setParent(None)
            self._delete_callback(self, self.view)

    class FlowContextView(_FlowContextView):

        @classmethod
        def view_type_name(cls):
            return FlowView.view_type_name()

    class SmksMayaSession(KabaretSession):

        SAVE_DELAYS = [3600, 4000, 5000, 6000, 7000]
        SAVE_MESSAGES = [
            "Don't forget to save !",
            "<font color='orange'>Okay now</font>, you really should save "
            "<font color='#F05656'>if</font> <font color='white'>you</font> <font color='blue'>don't</font>"
            " want to <font color='green'>cry</font> by <font color='pink'>losing</font> your work !",
            "You have not yet saved your work. Are you joking with me ? ",
            "Seriously think about all these scenes made in Maya and "
            "which <b>didn't have the chance to be saved :'(</b> ! ",
            "Still unsaved ? Ok do whatever you want but I will remind you anyway !"
        ]

        REMINDER_GIFS = ["https://gph.is/10fDoPf", "https://gph.is/g/4o6B0Km", "https://gph.is/2vR69Fx",
                         "https://gph.is/2Lt89IS", "https://gph.is/1LFQFVn", "https://gph.is/1HXfnij",
                         "https://gph.is/1K3j1tM", "https://gph.is/17a18SE"]

        REMINDER_BLACK_LIST = (
            'llt',
            'max'
        )

        class MayaWindowManager(MainWindowManager):

            def __init__(self, session):
                MainWindowManager.__init__(self, session, self.find_main_window(), True)

            def find_main_window(self):
                from maya import OpenMayaUI as omui
                from qtpy import QtWidgets

                main_window_ptr = omui.MQtUtil.mainWindow()
                main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
                return main_window

            def dock_closed(self, dock, view):
                view.about_to_delete()
                self._docks.remove(dock)
                dock.deleteLater()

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

        @classmethod
        def file_modification_date(cls, path):
            """
            http://stackoverflow.com/a/39501288/1709587
            """

            import os
            import platform

            if not os.path.exists(path):
                return 0
            if platform.system() == 'Windows':
                return os.path.getmtime(path)
            else:
                stat = os.stat(path)
                return stat.st_mtime

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            import time

            super(SmksMayaSession, self).__init__(session_name, debug=True)
            self.main_window_manager = None
            self.tick_every_ms = tick_every_ms
            self.show_view_action = None
            self.last_save = time.time()
            self.last_reminder_time = time.time()
            self.kabaret_context = None

        def save_reminder(self, delay, message, next_reminder):
            import maya.cmds as cmds
            import time
            import functools

            file_path = cmds.file(q=True, sn=True)
            if file_path:
                self.last_save = max(self.last_save, self.file_modification_date(file_path))

            if cmds.file(q=True, modified=True) and (time.time() - self.last_reminder_time) > delay:
                if self.last_save > self.last_reminder_time:
                    print("Reset")
                    self.last_reminder_time = time.time()
                    self.call_save_reminder(0)
                    return
                if not next_reminder:
                    buttons = ['Save']
                else:
                    buttons = ['Later', "Let's Save Bro"]

                try:
                    button = cmds.confirmDialog(title='Save Reminder', message="<h3>%s</h3>" % message,
                                                 button=buttons,
                                                 defaultButton=buttons[-1], cancelButton='Later', dismissString='Later')
                except:
                    import traceback
                    traceback.print_exc()
                    QtCore.QTimer.singleShot(36000, functools.partial(self.save_reminder, delay, message, next_reminder))
                    return
                self.last_reminder_time = time.time()
                if not next_reminder or button == buttons[-1]:
                    cmds.file(save=True, type="mayaAscii")
                    self.last_save = time.time()
                    self.call_save_reminder(0)
                else:
                    QtCore.QTimer.singleShot(72000, next_reminder)
            else:
                QtCore.QTimer.singleShot(72000, functools.partial(self.save_reminder, delay, message, next_reminder))

        def call_save_reminder(self, reminder_number):
            import functools
            import time
            import maya.cmds as cmds

            if reminder_number == 3:
                file_path = cmds.file(q=True, sn=True)
                if file_path:
                    self.last_save = max(self.last_save, self.file_modification_date(file_path))
                if self.last_save < self.last_reminder_time:
                    self.save_last_reminder()
            if reminder_number >= len(self.SAVE_DELAYS):
                self.save_reminder(self.SAVE_DELAYS[-1] + (reminder_number-len(self.SAVE_DELAYS)) * self.SAVE_DELAYS[0],
                                   self.SAVE_MESSAGES[-1],
                                   functools.partial(self.call_save_reminder, reminder_number + 1))
            else:
                self.save_reminder(self.SAVE_DELAYS[reminder_number], self.SAVE_MESSAGES[reminder_number],
                                   functools.partial(self.call_save_reminder, reminder_number + 1))

        def save_last_reminder(self):
            import maya.cmds as cmds
            import random
            import time

            cmds.confirmDialog(title="Crash.",
                               message="Forbidden Memory Access. Segmentation fault occurred, Maya is about to close !",
                               icon="critical",
                               button=['OK'],
                               defaultButton='OK', cancelButton='OK', dismissString='OK'
                               )
            link_index = random.randint(0, len(self.REMINDER_GIFS)-1)
            os.startfile(self.REMINDER_GIFS[link_index])
            time.sleep(3)

        def install_kabaret_menu(self):
            try:
                import maya.mel as mel  # UnresolvedImport
                import maya.cmds as cmds  # UnresolvedImport

                gMainWindow = mel.eval('$_=$gMainWindow')
                kMenu = cmds.menu("KabaretMenu", parent=gMainWindow, label="-[ K ]-")
                cmds.menuItem("ShowKabaretAction", parent=kMenu,
                              label="Show Kabaret Context", command=restart_and_show_kabaret)
            except RuntimeError:
                logging.getLogger('kabaret.organ.maya').error("Error occured when installing Kabaret Menu")
                raise

        def register_view_types(self):
            self.register_view_type(FlowContextView)

            try:
                from browser_view.view import BrowserView
            except ImportError:
                pass
            else:
                self.register_view_type(BrowserView)
            self.install_kabaret_menu()

        def start(self):
            from qtpy import QtCore

            view = show_kabaret_context()
            if self.kabaret_context:
                print("CONTEXT LOADING %r" % self.kabaret_context.oid())
                self.kabaret_context.on_maya_load()
                print("-----------------------------------------------")
            timer = QtCore.QTimer(view)
            timer.timeout.connect(self.tick)
            timer.start(self.tick_every_ms)

            current_user = getpass.getuser()
            if current_user not in self.REMINDER_BLACK_LIST:
                self.call_save_reminder(0)

        def _on_cluster_connected(self):
            super(SmksMayaSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )
            context_oid = os.environ.get('KABARET_CONTEXT_OID')
            if context_oid:
                self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)

        def log(self, context, *words):
            if 'cluster' in context.lower():
                return
            super(SmksMayaSession, self).log(context, *words)

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.maya').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksMayaSession(session_name="SmksMaya")
    _SESSION.cmds.Cluster.connect_from_env()

    maya.utils.executeDeferred('import %s as startup;startup._SESSION.start();' % __name__)


def install_kabaret_batch_client():
    from kabaret.app.session import KabaretSession
    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    global _SESSION

    class SmksMayaSession(KabaretSession):

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)

        def log(self, context, *words):
            return

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.maya').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksMayaSession(session_name="SmksMaya")
    _SESSION.cmds.Cluster.connect_from_env()


def install_env():
    if not _SESSION:
        logging.getLogger('kabaret.smks_studio.maya').warning("No Kabaret session found !")
        return

    print("Install environment: %r" % os.environ['KABARET_ENVIRONMENT_OID'])
    try:
        _SESSION.cmds.Flow.call(os.environ['KABARET_ENVIRONMENT_OID'], 'install', (), {})
    except:
        import traceback
        traceback.print_exc()


def generic_init():
    import sys
    import time
    import maya.cmds  # @UnresolvedImport
    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

    install_maya_python_environment()

    if not maya.cmds.about(batch=True):
        for plugin in ['AbcImport', 'AbcExport', 'cgfxShader']:
            if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
                maya.cmds.loadPlugin(plugin)

    # prevent incremental save
    maya.cmds.optionVar(iv=("isIncrementalSaveEnabled", 0))

    if not maya.cmds.about(batch=True):
        install_kabaret_ui_client()
    else:
        install_kabaret_batch_client()
    install_env()

    for path in os.getenv("PYTHONPATH", "").split(';'):
        if path not in sys.path:
            sys.path.append(path)


def show_kabaret_context(*args):
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

    global _SESSION

    session = _SESSION
    if not _SESSION:
        install_kabaret_ui_client()
        return
    if not session.main_window_manager:
        session.main_window_manager = session.MayaWindowManager(session)
        session.main_window_manager.install()
    view = session.find_view(FlowView.view_type_name(), create=True)
    view.show()
    view.parentWidget().show()
    return view


def restart_and_show_kabaret(*args):
    global _SESSION

    if not _SESSION:
        install_kabaret_ui_client()
    _SESSION.cmds.Flow.reload_project(os.environ['KABARET_ENVIRONMENT_OID'])
    return show_kabaret_context()
