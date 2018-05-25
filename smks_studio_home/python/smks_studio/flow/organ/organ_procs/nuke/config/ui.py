'''

    UI configuration tools.
    
    This is not to be used in you init.py
    but can be used in menu.py

'''

import os

import nuke  # @UnresolvedImport
import nukescripts.panels  # @UnresolvedImport

from client.qt import embedded
from kabaret.app.ui.gui.widgets.find_qt import QtCore
from studio.clients.maya.flow_context_view import FlowContextView
from studio.clients.standalone.flow.object_view import FlowObjectView

_CLIENT = None
_CONTEXT_OID = None
_TICK_TIMER = None

def get_client():
    global _CLIENT
    return _CLIENT

def on_client_ready():
    print 'Kabaret Client Connected!'
    
def init_client():
    global _CLIENT
    global _TICK_TIMER
    
    _CLIENT = embedded.create_client()
    _CLIENT.add_ready_handler(on_client_ready)
    
    _TICK_TIMER = QtCore.QTimer()
    _TICK_TIMER.timeout.connect(_CLIENT.tick)
    _TICK_TIMER.start(100)

    nuke.addOnScriptClose(uninit_client)

    return _CLIENT

def uninit_client():
    client = get_client()
    client.stop()
    
def get_context_oid():
    return _CONTEXT_OID

def set_context_oid(oid):
    global _CONTEXT_OID 
    _CONTEXT_OID = oid

class NoMainWindow(object):
    pass

class FlowContextPanel(FlowContextView):
    '''
    Overrides the FlowContextView to allow existing w/o a main_window and using the 
    global client.
    '''

    def __init__(self):
        client = get_client()
        context_oid = get_context_oid()
        super(FlowContextPanel, self).__init__(client, None, NoMainWindow(), context_oid)

    def delete_on_close(self):
        return True

    def duplicate_view(self, *extra_args, **extra_kwargs):
        raise NotImplementedError('yet...')

class FlowObjectPanel(FlowObjectView):
    '''
    Overrides the FlowObjectView to allow existing w/o a main_window and using the 
    global client.
    '''

    def __init__(self):
        client = get_client()
        context_oid = get_context_oid()
        super(FlowObjectPanel, self).__init__(client, None, NoMainWindow(), context_oid)

    def delete_on_close(self):
        return True

    def duplicate_view(self, *extra_args, **extra_kwargs):
        raise NotImplementedError('yet...')

#class TestPanel(QtGui.QWidget):
#    
#    def __init__(self):
#        print 'CREATING TEST PANEL WIDGET'
#        super(TestPanel, self).__init__()
#        
#        self.setLayout(QtGui.QVBoxLayout())
#        self.b = QtGui.QPushButton('TEST', self)
#        self.layout().addWidget(self.b)
#        
#        self.show()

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
        return Panel(widget, name, id).addToPane()

    menu = nuke.menu('Pane')
    menu.addCommand( name, addPanel)
    nukescripts.panels.registerPanel(id, addPanel)

    return Panel

def first_root_creation_callback(to_call):
    to_call()
    nuke.removeOnCreate(first_root_creation_callback)
    
def install_kabaret():
    set_context_oid(os.environ.get('KABARET_CONTEXT_OID'))
    init_client()

    menubar=nuke.menu("Nuke")
    k_menu=menubar.addMenu("-[ K ]-")
    
    widget = "__import__('smks_studio.organ.nuke.config.ui', {}, {}, ['ui']).FlowContextPanel"
    name = 'Kabaret Context Tools'
    id = 'com.supamonks.kabaret.nuke.FlowContextPanel'
    flow_context_panel_type = my_registerWidgetAsPanel(widget, name, id)

    def addFlowContextPanel(widget=widget, name=name, id=id):
        pane = nuke.getPaneFor('Properties.1')
        flow_context_panel_type(widget, name, id).addToPane(pane)
    k_menu.addCommand(name, addFlowContextPanel)

    widget = "__import__('smks_studio.organ.nuke.config.ui', {}, {}, ['ui']).FlowObjectPanel" 
    name = 'Kabaret Browser' 
    id = 'com.supamonks.kabaret.nuke.FlowObjectPanel' 
    flow_object_panel_type = my_registerWidgetAsPanel(widget, name, id)
    
    def addFlowObjectPanel(widget=widget, name=name, id=id):
        pane = nuke.getPaneFor('Viewer.1')
        flow_object_panel_type(widget, name, id).addToPane(pane)
    k_menu.addCommand(name, addFlowObjectPanel)

    nuke.addOnCreate(first_root_creation_callback, args=(addFlowContextPanel), nodeClass='Root')
    
def generic_init():
    print 'Installing Organ Nuke GUI.'

    print 'Installing Supa Nodes'
    menu = nuke.menu("Nodes")
    smks_nodes_menu = menu.addMenu("S u p a m o n k S")
    #smks_nodes_menu.addCommand('Supa Read', '__import__("smks_nuke.supa_read", fromlist=["smks_nuke"]).create_supa_read()')
    smks_nodes_menu.addCommand('Supa Mattes', '__import__("smks_nuke.supa_matte", fromlist=["smks_nuke"]).create_supa_mattes()')
    #smks_nodes_menu.addCommand('Out', 'nuke.createNode("SMKS_Out")')
    #smks_nodes_menu.addCommand('ReadCheck', 'nuke.createNode("SMKS_ReadCheck")')
    
    print 'Branding UI Colors'
    nuke.toNode("preferences")['DAGBackColor'].setValue(824123903)

    print 'Installing Embedded Kabaret'
    install_kabaret()

