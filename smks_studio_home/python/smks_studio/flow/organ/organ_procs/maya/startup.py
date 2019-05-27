'''

    smks_studio.organ Maya Startup Stuff

'''

import os
import logging

_SESSION = None


def install_kabaret_client():
    import maya.utils
    from kabaret.app.session import KabaretSession
    from smks_studio.flow.organ.utils.python import get_call_script

    global _SESSION

    class SmksMayaSession(KabaretSession):

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            super(SmksMayaSession, self).__init__(session_name)
            self.main_window_manager = None
            self.tick_every_ms = tick_every_ms
            self.show_view_action = None

        def show_kabaret_context(self):
            from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView
            view = self.main_window_manager.find_view(FlowContextView.view_type_name())
            view.parent().show()
            view.show()

        def install_kabaret_menu(self):
            try:
                import maya.mel as mel  # UnresolvedImport
                import maya.cmds as cmds  # UnresolvedImport

                gMainWindow = mel.eval('$_=$gMainWindow')
                def_script, call_script = get_call_script(SmksMayaSession.show_kabaret_context, self=self)
                kMenu = cmds.menu("KabaretMenu", parent=gMainWindow, label="-[ K ]-")
                cmds.menuItem("ShowKabaretAction", parent=kMenu,
                              label="Show Kabaret Context", command=def_script + '\n' + call_script)
            except RuntimeError:
                print "Error occured when installing Kabaret Menu:"
                raise

        def register_view_types(self):
            from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView

            type_name = self.register_view_type(FlowContextView)
            self.add_view(type_name)

            self.install_kabaret_menu()

        def find_main_window(self):
            '''
            My attempt to get maya main window on all maya versions.
            But I only have 2015 right now so I'm kind of going blind
            for other version :p
            '''
            try:
                from shiboken import wrapInstance
            except ImportError:
                from shiboken2 import wrapInstance

            import maya.OpenMayaUI as omui
            from qtpy import QtWidgets

            main_window_ptr = omui.MQtUtil.mainWindow()
            main_window = wrapInstance(
                long(main_window_ptr), QtWidgets.QMainWindow)
            return main_window

        def start(self):
            from kabaret.app.ui.gui.widgets.main_window import MainWindowManager
            from qtpy import QtCore

            main_window = self.find_main_window()
            self.main_window_manager = MainWindowManager(
                self, main_window, embed_mode=True
            )
            self.main_window_manager.install()

            timer = QtCore.QTimer(self.main_window_manager.main_window)
            timer.timeout.connect(self.tick)
            timer.start(self.tick_every_ms)

        def _on_cluster_connected(self):
            super(SmksMayaSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )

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

    install_kabaret_client()
    install_env()
