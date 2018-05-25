'''

    smks_studio.organ Maya Startup Stuff

'''

import os

from .utils import get_main_window


# import sys
# for p in sys.path:
#    print '---------->', p
# print '-----?<'
# import kabaret
# print '-----?>'

def with_gui():
    return '_SMKS_FOR_RENDER_ENV_' not in os.environ

if with_gui():
    # UGLY HACK UNTIL WE CLEAN UP ALL THE MESS WE HAD TO PUT FOR SMEDGE :/
    from studio.clients.standalone.flow.object_view import FlowObjectView
    from studio.clients.maya.flow_context_view import FlowContextView
    from smks_studio.client.td_view import TDView

_MWW = None


def create_new_td_view():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot create a view.')
    
    view = _MWW.add_view(TDView.view_type_name())

def create_new_view():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot create a view.')

    view = _MWW.add_view(FlowObjectView.view_type_name())

    context_oid = os.environ.get('KABARET_CONTEXT_OID')
    view.form._navigator.goto(context_oid)

def toggle_context_view():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot create a view.')

    context_oid = os.environ.get('KABARET_CONTEXT_OID')
    view = _MWW.find_view(FlowContextView.view_type_name(), create=False)
    if view is None:
        _MWW.add_view(FlowContextView.view_type_name(), context_oid=context_oid)
        return
    
    view.update_context_oid(context_oid)
    
    dock = view.parentWidget() # ugly! check if the view has a method to get its dockwidget...
    if dock is None:
        raise Exception('The view does not have a parent (no DockWidget!). Cannot toggle it :/')
    
    if not dock.isVisible():
        dock.show()
    else:
        dock.hide()

def reload_context():
    '''
    Reload the project in kabaret (thus reloading the current context objectslib).
    Use this to actualize when context code changed.
    '''
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot create a view.')

    view = _MWW.find_view(FlowContextView.view_type_name(), create=False)
    if view is None:
        context_oid = os.environ.get('KABARET_CONTEXT_OID')
        _MWW.add_view(FlowContextView.view_type_name(), context_oid=context_oid)

    project_name = view.navigator.current_oid().split('/', 2)[1] 
    client = view.client
    with client.sync():
        client.cmds.Projects.unload_project(project_name)
    view.navigator.refresh()

def _on_connect_action():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot connect or disconnect.')

    if _MWW.client.is_running():
        _MWW.client.stop()
        _MWW._connect_action.setText('Connect')
    else:
        _MWW.client.start()
        _MWW._connect_action.setText('Connecting')
        
def _on_client_ready():
    if _MWW is None:
        raise Exception('No Main Window Manager, cannot handle client ready event.')

    _MWW.client.log('Maya Embedded Kabaret Client connects.')
    _MWW._connect_action.setText('Disconnect')
    
    if os.environ.get('KABARET_CONTEXT_OID'):
        toggle_context_view()

#def _get_main_window():
#    import shiboken
#    import maya.OpenMayaUI
#    
#    mw = None
#    ptr = maya.OpenMayaUI.MQtUtil.mainWindow()
#    if ptr is not None:
#        mw = shiboken.wrapInstance(long(ptr), QtGui.QMainWindow)
#    if not mw:
#        raise RuntimeError('Could not find the Main Window. Kabaret embedded installation aborted.')
#    return mw

def _about_to_show_admin_menu():
    if _MWW.client.is_running():
        _MWW._connect_action.setText('Disconnect')
    else:
        _MWW._connect_action.setText('Connect')
        
def install_kabaret_client():
    if not with_gui():
        print 'SKIPPING KABARET GUI INSTALLATION (are we a render farm here?)'
        return
    
    global _MWW

    from client.qt import embedded
    main_window_wrapper = embedded.install(get_main_window('Kabaret embedded installation aborted.'))
    _MWW = main_window_wrapper

    main_window_wrapper.register_view_type(FlowObjectView)
    main_window_wrapper.register_view_type(FlowContextView)
    main_window_wrapper.register_view_type(TDView)
    
    menu = main_window_wrapper.k_menu()
    menu.addAction('Toggle Context View', toggle_context_view)
    menu.addAction('Create TD View', create_new_td_view)
    menu.addAction('New Flow Browser', create_new_view)
    menu.addSeparator()

    admin_menu = menu.addMenu('Admin')
    admin_menu.addAction('Reload Context', reload_context)
    admin_menu.aboutToShow.connect(_about_to_show_admin_menu)
    _MWW._connect_action = admin_menu.addAction('Connection', _on_connect_action)
    
    _MWW.client.add_ready_handler(_on_client_ready)


def generic_init():
    '''
    Perform the generic init job.
    '''
    print "\n-= smks_studio organ maya =-\n"

    import maya.mel   #@UnresolvedImport
    
    print "Pre-Loading Alembic Plugins for everybody (to be able to reference abc files)"
    if not maya.cmds.pluginInfo('AbcImport', loaded=True, q=True):
        print 'Loading AbcImport Plugin...'
        maya.cmds.loadPlugin('AbcImport')
    if not maya.cmds.pluginInfo('AbcExport', loaded=True, q=True):
        print 'Loading AbcExport Plugin...'
        maya.cmds.loadPlugin('AbcExport')

    if not maya.cmds.pluginInfo('cgfxShader', loaded=True, q=True):
        print 'Loading cgfxShader Plugin...'
        maya.cmds.loadPlugin('cgfxShader')

    print "VRay LAN Installation..."
    vray_setup_path = 'I:/bin/_OFFICIALVRAY/vraySetup.py'
    try:
        execfile(vray_setup_path)
    except:
        import traceback
        traceback.print_exc() 
        print '\nError Installing VRay from', vray_setup_path, '\n\n'

    print "Using SMKS_MAYA_PROJECT_PATH env var to set maya project..."
    try:
        maya_project = os.environ['SMKS_MAYA_PROJECT_PATH']
    except KeyError:
        print "env var not found :/ Using default."
    else:
        print ' ->', maya_project
        maya.mel.eval('setProject("%s")' % (maya_project,))

    print "Deferred Kabaret Client installation..."
    maya.utils.executeDeferred('import %s as startup; startup.install_kabaret_client()' % (__name__,) )

    print "Deferred SmkS Tools Installation..."
    tools_root = os.environ.get('SUPA_TOOLS_ROOT')
    if tools_root is not None:
        if os.path.exists(os.path.join(tools_root, 'supa_tools_install.py')):
            import sys
            sys.path.append(tools_root)
            maya.utils.executeDeferred('import supa_tools_install; supa_tools_install.install()' )
        else:
            print '  ERROR: SUPA_TOOLS_ROOT (set to %r) does not have a supa_tools_install.py file'
    else:
        print '  WARNING: SUPA_TOOLS_ROOT not defined in environ' 
