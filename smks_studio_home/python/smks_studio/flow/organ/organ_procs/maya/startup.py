'''

    smks_studio.organ Maya Startup Stuff

'''

import os
import logging

_SESSION = None


def install_kabaret_client():
    import maya.utils
    from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance
    from qtpy import QtCore, QtWidgets

    from kabaret.app.session import KabaretSession
    from kabaret.app.ui.gui.widgets.main_window import MainWindowManager
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView
    from smks_studio.flow.organ.utils.python import get_call_script

    global _SESSION

    class MayaDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

        def __init__(self, parent=None):
            super(MayaDock, self).__init__(parent)
            self.setLayout(QtWidgets.QVBoxLayout())
            self.workspace_control = ""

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
                self.hide()

                workspaces = cmds.lsUI(type='workspaceControl')
                sibling_workspace = ''
                for workspace in workspaces:
                    if 'main' in workspace.lower() or 'supa' in workspace.lower():
                        sibling_workspace = workspace
                        break
                if sibling_workspace:
                    cmds.workspaceControl(self.workspace_control, e=True,
                                          dockToPanel=[sibling_workspace, 'left', True])

            settings = QtCore.QSettings()
            showRepr = settings.value("kabaret/%s/showRepr" % self.workspace_control, '')
            if showRepr and 'left' not in showRepr:
                exec 'self.' + showRepr in globals(), locals()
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

    class SmksMayaSession(KabaretSession):

        class MayaWindowManager(MainWindowManager):

            def __init__(self, session):
                super(SmksMayaSession.MayaWindowManager, self).__init__(session, self.find_main_window(), True)

            def find_main_window(self):
                from maya import OpenMayaUI as omui
                from qtpy import QtWidgets

                main_window_ptr = omui.MQtUtil.mainWindow()
                main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
                return main_window

            def create_docked_view_dock(self, view, hidden=False, area=None):
                dock = MayaDock(self.main_window)
                dock.setObjectName('Kabaret_%i' % (len(self._docks),))
                dock.setWindowTitle("Kabaret Context")
                dock.setWidget(view)

                # Auto tabify views of matching type name:
                self._docks.append(dock)
                dock.show_dock()
                if hidden:
                    dock.hide()
                return dock

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            super(SmksMayaSession, self).__init__(session_name)
            self.main_window_manager = None
            self.tick_every_ms = tick_every_ms
            self.show_view_action = None

        def install_kabaret_menu(self):
            try:
                import maya.mel as mel  # UnresolvedImport
                import maya.cmds as cmds  # UnresolvedImport

                gMainWindow = mel.eval('$_=$gMainWindow')
                kMenu = cmds.menu("KabaretMenu", parent=gMainWindow, label="-[ K ]-")
                cmds.menuItem("ShowKabaretAction", parent=kMenu,
                              label="Show Kabaret Context", command=show_kabaret_context)
            except RuntimeError:
                print "Error occured when installing Kabaret Menu:"
                raise

        def register_view_types(self):
            type_name = self.register_view_type(FlowContextView)
            self.add_view(type_name)

            self.install_kabaret_menu()

        def start(self):
            from qtpy import QtCore

            view = show_kabaret_context()

            timer = QtCore.QTimer(view)
            timer.timeout.connect(self.tick)
            timer.start(self.tick_every_ms)

        def _on_cluster_connected(self):
            super(SmksMayaSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )

        def log(self, context, *words):
            if 'broadcast' in context.lower():
                return
            super(SmksMayaSession, self).log(context, *words)

    logging.getLogger('kabaret.smks_studio.maya').info('Installing Kabaret Embedded Session')
    _SESSION = SmksMayaSession(session_name="SmksMaya")
    _SESSION.cmds.Cluster.connect_from_env()

    maya.utils.executeDeferred('import %s as startup;startup._SESSION.start();' % __name__)


def install_env():
    if not _SESSION:
        logging.getLogger('kabaret.smks_studio.maya').warning("No Kabaret session found !")
        return

    _SESSION.cmds.Flow.call(os.environ['KABARET_ENVIRONMENT_OID'], 'install', (), {})


def generic_init():
    import maya.mel  # @UnresolvedImport
    from smks_studio.flow.organ.utils.python.install_env import install_maya_python_environment

    print "-" * 6 + " SMKS INITIALISATION " + "-" * 6

    install_maya_python_environment()

    for plugin in ['AbcImport', 'AbcExport', 'cgfxShader']:
        if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
            print('Loading %s Plugin...' % plugin)
            maya.cmds.loadPlugin(plugin)

    # prevent incremental save
    maya.cmds.optionVar(iv=("isIncrementalSaveEnabled", 0))

    install_kabaret_client()
    install_env()


def show_kabaret_context(*args):
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView

    global _SESSION

    session = _SESSION
    if not _SESSION:
        install_kabaret_client()
        return
    if not session.main_window_manager:
        session.main_window_manager = session.MayaWindowManager(session)
        session.main_window_manager.install()
    view = session.find_view(FlowContextView.view_type_name())
    view.reload_projects()
    view.show()
    view.parentWidget().show()
    return view
