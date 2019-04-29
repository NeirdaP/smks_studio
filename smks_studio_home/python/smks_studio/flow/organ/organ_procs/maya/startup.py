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
            type_name = self.main_window_manager.register_view_type(FlowContextView)
            self.main_window_manager.add_view(type_name)

            self.install_kabaret_menu()

    logging.getLogger('kabaret.smks_studio.client').info('Installing Kabaret Embedded Session')

    session = SmksMayaSession(session_name="SmksMaya")
    session.cmds.Cluster.connect_from_env()
    session.start()


def generic_init():
    '''
    Perform the generic init job.
    '''
    print("\n-= smks_studio organ maya =-\n")

    import maya.mel   #@UnresolvedImport
    
    print("Pre-Loading Alembic Plugins for everybody (to be able to reference abc files)")
    if not maya.cmds.pluginInfo('AbcImport', loaded=True, q=True):
        print('Loading AbcImport Plugin...')
        maya.cmds.loadPlugin('AbcImport')
    if not maya.cmds.pluginInfo('AbcExport', loaded=True, q=True):
        print('Loading AbcExport Plugin...')
        maya.cmds.loadPlugin('AbcExport')

    if not maya.cmds.pluginInfo('cgfxShader', loaded=True, q=True):
        print('Loading cgfxShader Plugin...')
        maya.cmds.loadPlugin('cgfxShader')

    print("VRay LAN Installation...")
    vray_setup_path = 'I:/bin/_OFFICIALVRAY/vraySetup.py'
    try:
        execfile(vray_setup_path)
    except:
        import traceback
        traceback.print_exc() 
        print('\nError Installing VRay from', vray_setup_path, '\n\n')

    print("Using SMKS_MAYA_PROJECT_PATH env var to set maya project...")
    try:
        maya_project = os.environ['SMKS_MAYA_PROJECT_PATH']
    except KeyError:
        print("env var not found :/ Using default.")
    else:
        print(' ->', maya_project)
        maya.mel.eval('setProject("%s")' % (maya_project,))

    print("Deferred Kabaret Client installation...")
    maya.utils.executeDeferred('import %s as startup; startup.install_kabaret_client()' % (__name__,) )

    print("Deferred SmkS Tools Installation...")
    tools_root = os.environ.get('SUPA_TOOLS_ROOT')
    if tools_root is not None:
        if os.path.exists(os.path.join(tools_root, 'supa_tools_install.py')):
            import sys
            sys.path.append(tools_root)
            maya.utils.executeDeferred('import supa_tools_install; supa_tools_install.install()' )
        else:
            print('  ERROR: SUPA_TOOLS_ROOT (set to %r) does not have a supa_tools_install.py file')
    else:
        print('  WARNING: SUPA_TOOLS_ROOT not defined in environ' )

    bcs_path = "T:/TOOLZ/SCRIPT/Maya/PLUGINS/DPK_BCS/1.3.3"
    os.environ["MAYA_MODULE_PATH"] = os.getenv("MAYA_MODULE_PATH", '') + bcs_path + ';'
    os.environ["MAYA_SCRIPT_PATH"] = os.getenv("MAYA_SCRIPT_PATH", '') + bcs_path + "/DPK_bcs/scripts;"
    os.environ["MAYA_PLUG_IN_PATH"] = os.getenv("MAYA_PLUG_IN_PATH", '') + bcs_path + "/DPK_bcs/plugin/2015/win64;"

    maya.utils.executeDeferred(
        "import maya.cmds as cmds\n"
        "if not cmds.pluginInfo('DPK_bcs', loaded=True, q=True):\n"
        "\tprint('Loading DPK_bcs Plugin...')\n"
        "\tcmds.loadPlugin('DPK_bcs.mll')"
    )
