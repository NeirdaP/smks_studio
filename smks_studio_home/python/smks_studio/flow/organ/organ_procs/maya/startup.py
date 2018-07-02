'''

    smks_studio.organ Maya Startup Stuff

'''

import os
import logging


_MWW = None


def _on_connect_action():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot connect or disconnect.')

    if _MWW.client.is_running():
        _MWW.client.stop()
        _MWW._connect_action.setText('Connect')
    else:
        _MWW.client.start()
        _MWW._connect_action.setText('Connecting')

def _about_to_show_admin_menu():
    if _MWW.client.is_running():
        _MWW._connect_action.setText('Disconnect')
    else:
        _MWW._connect_action.setText('Connect')
        
def install_kabaret_client():
    from kabaret.app.ui.gui.embedded import MayaEmbeddedSession

    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView, FlowContextView

    class SmksMayaSession(MayaEmbeddedSession):

        def register_view_types(self):
            type_name = self.main_window_manager.register_view_type(FlowContextView)
            self.main_window_manager.add_view(type_name)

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
