'''

    smks_studio.organ Maya Startup Stuff

'''

import os
import logging

_MWW = None

def install_kabaret_client():
    from kabaret.app.ui.gui.embedded import MayaEmbeddedSession

    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowContextView
    from smks_studio.flow.organ.utils.python import get_call_script

    class SmksMayaSession(MayaEmbeddedSession):

        def __init__(self, session_name='Embedded Kabaret', tick_every_ms=100):
            super(SmksMayaSession, self).__init__(session_name, tick_every_ms)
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
                              label="Show Kabaret Context", command=def_script+'\n'+call_script)
            except RuntimeError:
                print "Error occured when installing Kabaret Menu:"
                raise

        def register_view_types(self):
            type_name = self.register_view_type(FlowContextView)
            self.add_view(type_name)

            self.install_kabaret_menu()

    logging.getLogger('kabaret.smks_studio.client').info('Installing Kabaret Embedded Session')

    session = SmksMayaSession(session_name="SmksMaya")
    session.cmds.Cluster.connect_from_env()
    session.start()


def install_env():
    from kabaret.app.session import KabaretSession
    from kabaret.app.session import Cluster

    import maya  # @UnresolvedImport

    class InstallEnvSession(KabaretSession):

        def __init__(self, session_name='MayaInitialisation'):
            # create this before base init bc self.log might be called uppon init
            super(InstallEnvSession, self).__init__(session_name)
            self._cluster_actor = Cluster(self)

        def log(self, context, *words):
            pass

    session = InstallEnvSession()
    session.cmds.Cluster.connect_from_env()
    environment = session.get_actor('Flow').get_object(os.environ['KABARET_ENVIRONMENT_OID'])
    environment.install(maya)
    session.close()


def generic_init():
    '''
    Perform the generic init job.
    '''
    print("\n-= smks_studio organ maya =-\n")

    import maya.mel  # @UnresolvedImport

    install_env()

    for plugin in ['AbcImport', 'AbcExport', 'cgfxShader']:
        if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
            print('Loading %s Plugin...' % plugin)
            maya.cmds.loadPlugin(plugin)

    print("Deferred Kabaret Client installation...")
    maya.utils.executeDeferred('import %s as startup; startup.install_kabaret_client()' % (__name__,) )

