'''

    UI configuration tools.
    
    This is not to be used in you init.py
    but can be used in menu.py

'''

import os, logging

from qtpy import QtCore, QtWidgets

import nuke  # @UnresolvedImport
import nukescripts.panels  # @UnresolvedImport

from kabaret.app.ui.gui.embedded import KabaretEmbeddedGUISession
from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView, FlowContextView

_SESSION = None
_CONTEXT_OID = None
_TICK_TIMER = None


class FlowContextPanel(FlowContextView):
    '''
    Overrides the FlowContextView to allow existing w/o a main_window and using the
    global client.
    '''

    def __init__(self):
        session = get_session()
        super(FlowContextPanel, self).__init__(session, session.main_window_manager, None)

    def delete_on_close(self):
        return True

    def duplicate_view(self, *extra_args, **extra_kwargs):
        raise NotImplementedError('yet...')

class FlowObjectPanel(FlowView):
    '''
    Overrides the FlowObjectView to allow existing w/o a main_window and using the
    global client.
    '''

    def __init__(self):
        session = get_session()
        super(FlowObjectPanel, self).__init__(session, session.main_window_manager, None)

    def delete_on_close(self):
        return True

    def duplicate_view(self, *extra_args, **extra_kwargs):
        raise NotImplementedError('yet...')


class SmksNukeSession(KabaretEmbeddedGUISession):

    def __init__(self, session_name='Kabaret', tick_every_ms=100):
        super(SmksNukeSession, self).__init__(session_name, tick_every_ms)
        self.flow_context_panel_type = None
        self.flow_object_panel_type = None

    def register_view_types(self):
        type_name = self.main_window_manager.register_view_type(FlowContextPanel)
        self.main_window_manager.add_view(type_name)
        type_name = self.main_window_manager.register_view_type(FlowObjectPanel)
        self.main_window_manager.add_view(type_name)

    def find_main_window(self):
        # NOTE: experimental
        app = QtWidgets.QApplication.instance()
        for widget in app.topLevelWidgets():
            if widget.metaObject().className() == 'Foundry::UI::DockMainWindow':
                return widget

    def start(self):
        menubar = nuke.menu("Nuke")
        k_menu = menubar.addMenu("-[ K ]-")

        widget = "__import__('smks_studio.flow.organ.organ_procs.nuke.config.ui', {}, {}, ['ui']).FlowContextPanel"
        name = 'Kabaret Context Tools'
        id = 'com.supamonks.kabaret.nuke.FlowContextPanel'
        self.flow_context_panel_type = my_registerWidgetAsPanel(widget, name, id)

        def addFlowContextPanel(widget=widget, name=name, id=id):
            pane = nuke.getPaneFor('Properties.1')
            self.flow_context_panel_type(widget, name, id).addToPane(pane)

        k_menu.addCommand(name, addFlowContextPanel)

        widget = "__import__('smks_studio.flow.organ.organ_procs.nuke.config.ui', {}, {}, ['ui']).FlowObjectPanel"
        name = 'Kabaret Browser'
        id = 'com.supamonks.kabaret.nuke.FlowObjectPanel'
        self.flow_object_panel_type = my_registerWidgetAsPanel(widget, name, id)

        def addFlowObjectPanel(widget=widget, name=name, id=id):
            pane = nuke.getPaneFor('Viewer.1')
            self.flow_object_panel_type(widget, name, id).addToPane(pane)

        k_menu.addCommand(name, addFlowObjectPanel)


def get_session():
    return _SESSION

def init_session():
    global _SESSION
    global _TICK_TIMER

    _SESSION = SmksNukeSession(session_name="SmksNuke")
    print('Installing Kabaret Embedded Session')
    _SESSION.cmds.Cluster.connect_from_env()
    logging.getLogger('kabaret.smks_studio.client').info('Session Start')
    timer = QtCore.QTimer()
    timer.timeout.connect(_SESSION.tick)
    timer.start(100)
    _SESSION.start()

    nuke.addOnScriptClose(uninit_session)

    return _SESSION

def uninit_session():
    session = get_session()
    session.close()

def get_context_oid():
    return _CONTEXT_OID

def set_context_oid(oid):
    global _CONTEXT_OID 
    _CONTEXT_OID = oid

class NoMainWindow(object):
    pass

def my_registerWidgetAsPanel(widget, name, id):
    '''
    Same as nukescript.panel.registerWidgetAsPanel()
    but returns the class of the python panel
    '''

    class Panel(nukescripts.panels.PythonPanel):

        def __init__(self, widget, name, id):
            nukescripts.panels.PythonPanel.__init__(self, name, id )
            self.customKnob = nuke.PyCustom_Knob( name, "", "__import__('nukescripts').panels.WidgetKnob(" + widget + ")" )
            self.addKnob( self.customKnob  )

    def addPanel():
        if get_session():
            return Panel(widget, name, id).addToPane()
        else:
            logging.getLogger('kabaret.smks_studio.client').info("Trying to installing panel while session is not yet "
                                                                 "initialized")
            return None

    menu = nuke.menu('Pane')
    menu.addCommand( name, addPanel)
    nukescripts.panels.registerPanel(id, addPanel)

    return Panel

def first_root_creation_callback(to_call):
    to_call()
    nuke.removeOnCreate(first_root_creation_callback)
    
def install_kabaret():
    try:
        set_context_oid(os.environ.get('KABARET_CONTEXT_OID'))
        init_session()
    except:
        import traceback
        print(traceback.format_exc())
        traceback.print_exc()
        raise


def generic_init():
    print('Installing Organ Nuke GUI.')

    print('Installing Supa Nodes')
    menu = nuke.menu("Nodes")
    smks_nodes_menu = menu.addMenu("S u p a m o n k S")
    #smks_nodes_menu.addCommand('Supa Read', '__import__("smks_nuke.supa_read", fromlist=["smks_nuke"]).create_supa_read()')
    smks_nodes_menu.addCommand('Supa Mattes', '__import__("smks_nuke.supa_matte", fromlist=["smks_nuke"]).create_supa_mattes()')
    #smks_nodes_menu.addCommand('Out', 'nuke.createNode("SMKS_Out")')
    #smks_nodes_menu.addCommand('ReadCheck', 'nuke.createNode("SMKS_ReadCheck")')

    print('Branding UI Colors')
    nuke.toNode("preferences")['DAGBackColor'].setValue(824123903)

    print('Installing Embedded Kabaret')
    install_kabaret()

