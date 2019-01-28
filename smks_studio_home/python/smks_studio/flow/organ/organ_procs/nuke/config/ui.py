'''

    UI configuration tools.
    
    This is not to be used in you init.py
    but can be used in menu.py

'''

import os, logging

from qtpy import QtCore, QtWidgets

import nuke  # @UnresolvedImport
import nukescripts.panels  # @UnresolvedImport

from kabaret.app.ui.gui.widgets.flow.flow_view import FlowPage
from kabaret.app.ui.gui.embedded import KabaretSession
from kabaret.app.ui.view import ViewMixin

_SESSION = None
_CONTEXT_OID = None
_TICK_TIMER = None


class FlowObjectPanel(QtWidgets.QWidget, ViewMixin):
    '''
    Overrides the FlowContextView to allow existing w/o a main_window and using the
    global client.
    '''

    @classmethod
    def view_type_name(cls):
        return 'Flow'

    def __init__(self, oid=None):
        session = get_session()
        QtWidgets.QWidget.__init__(self, None)
        ViewMixin.__init__(self, session, None)
        self.flow_page = None
        self.context_oid = oid

        self._build(self)

    def delete_on_close(self):
        return True

    def build_page(self, main_parent):
        self.flow_page = FlowPage(
            main_parent, self, self.context_oid, self.context_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()

    def _build(self, main_parent):
        self.build_page(main_parent)

    def create_view(self, oid=None):
        raise NotImplementedError('yet...')

    def duplicate_view(self, *extra_args, **extra_kwargs):
        raise NotImplementedError('yet...')

    def receive_event(self, event, data):
        # print('   --- FlowView got event', event, data)
        if self.flow_page and event == 'flow_touched':
            self.flow_page.receive_event(event, data)


class FlowContextPanel(FlowObjectPanel):
    '''
    Overrides the FlowContextView to allow existing w/o a main_window and using the
    global client.
    '''

    @classmethod
    def view_type_name(cls):
        return 'Context'

    def __init__(self):
        super(FlowContextPanel, self).__init__(get_context_oid())


class SmksNukeSession(KabaretSession):

    def __init__(self, session_name='Kabaret', tick_every_ms=100):
        super(SmksNukeSession, self).__init__(session_name, tick_every_ms)
        self.flow_context_panel_type = None
        self.flow_object_panel_type = None
        menubar = nuke.menu("Nuke")
        self.k_menu = menubar.addMenu("-[ K ]-")
        self._view_types = [FlowContextPanel, FlowObjectPanel]
        self._timer = None

    def _on_cluster_connected(self):
        '''
        Overridden to also dispatch a 'cluster_connection' event to GUI.
        '''
        super(SmksNukeSession, self)._on_cluster_connected()
        self.dispatch_event(
            'cluster_connection',
            cluter_name=self._cluster_actor.get_cluster_name()
        )

    def installFlowContextView(self):

        widget = "__import__('smks_studio.flow.organ.organ_procs.nuke.config.ui', {}, {}, ['ui']).FlowContextPanel"
        name = 'Kabaret Context Tools'
        id = 'com.supamonks.kabaret.nuke.FlowContextPanel'
        flow_context_panel_type = my_registerWidgetAsPanel(widget, name, id)

        def addFlowContextPanel(widget=widget, name=name, id=id):
            pane = nuke.getPaneFor('Properties.1')
            flow_context_panel_type(widget, name, id).addToPane(pane)

        self.k_menu.addCommand(name, addFlowContextPanel)

    def installFlowObjectView(self):
        widget = "__import__('smks_studio.flow.organ.organ_procs.nuke.config.ui', {}, {}, ['ui']).FlowObjectPanel"
        name = 'Kabaret Browser'
        id = 'com.supamonks.kabaret.nuke.FlowObjectPanel'
        flow_object_panel_type = my_registerWidgetAsPanel(widget, name, id)

        def addFlowObjectPanel(widget=widget, name=name, id=id):
            pane = nuke.getPaneFor('Viewer.1')
            flow_object_panel_type(widget, name, id).addToPane(pane)

        self.k_menu.addCommand(name, addFlowObjectPanel)

    def start(self):
        self._timer = QtCore.QTimer()
        self._timer.timeout.connect(_SESSION.tick)
        self._timer.start(100)

def get_session():
    global _SESSION
    if _SESSION is None:
        _init_session()
    return _SESSION

def _init_session():
    global _SESSION
    global _TICK_TIMER

    _SESSION = SmksNukeSession(session_name="SmksNuke")
    print('Installing Kabaret Embedded Session')
    _SESSION.cmds.Cluster.connect_from_env()
    logging.getLogger('kabaret.smks_studio.client').info('Session Start')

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
        session = get_session()
        session.installFlowObjectView()
        session.installFlowContextView()
        session.start()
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

