'''

    UI configuration tools.
    
    This is not to be used in you init.py
    but can be used in menu.py

'''

import os, logging
import sys

from qtpy import QtCore, QtWidgets

import nuke  # @UnresolvedImport
import nukescripts  # @UnresolvedImport
import nukescripts.panels  # @UnresolvedImport

from kabaret.app.ui.gui.embedded import KabaretSession
from kabaret.app.ui.view import ViewMixin

from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials
from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager
from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksFlowPage
from smks_kabaret.flow.user import UserType
from smks_studio.gui.message_box_logger import MessageBoxLogger
from smks_studio.utils.python import rreload

_SESSION = None  # type: None|SmksNukeSession
_CONTEXT_OID = None
_TICK_TIMER = None


class NukeMessageBoxLogger(MessageBoxLogger):

    def message_box(self, msg, info_level, namespace, details=''):
        if "progress:" in msg:
            return
        return super().message_box(msg, info_level, namespace, details)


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

    def set_show_navigation_bar(self, visible):
        pass

    def build_page(self, main_parent):
        self.flow_page = SmksFlowPage(
            main_parent, self, self.context_oid, self.context_oid
        )

        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0, 0, 0, 0)
        lo.addWidget(self.flow_page)
        self.flow_page.show()

        main_parent.setLayout(lo)
        self.flow_page.refresh()
        self.layout().setContentsMargins(10, 0, 10, 5)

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

    def __init__(self):
        super(FlowContextPanel, self).__init__(get_context_oid())
        if not _SESSION:
            get_session()

    def on_action_result_close(self):
        pass

    def updateValue(self, *args, **kwargs):
        """
        needed by nuke ?
        """
        pass


def module_import():
    moduleName = __name__
    if moduleName == '__main__':
        moduleName = ''
    else:
        moduleName = "__import__(\"%s\", globals(), locals(), [\"%s\"])." % (moduleName, moduleName.split('.')[-1])
    return moduleName


class NukeWindowManager(SmksWindowManager):

    def __init__(self, session):
        super(NukeWindowManager, self).__init__(session, self.find_main_window(), True)

    def find_main_window(self):
        from qtpy import QtWidgets
        stack = QtWidgets.QApplication.instance().topLevelWidgets()
        while stack:
            widget = stack.pop()
            if widget.windowTitle():
                return widget
            stack.extend(c for c in widget.children() if c.isWidgetType())
        logging.getLogger("kabaret.smks_studio.nuke").warning("Cannot find any Main Window !")
        return None

    def create_docked_view_dock(self, view, hidden=False, area=None):

        class WrapperWidget(QtWidgets.QWidget):

            VIEW = view

            def __init__(self, parent=None):
                super(WrapperWidget, self).__init__(parent)
                layout = QtWidgets.QVBoxLayout(self)
                self.setLayout(layout)

            def showEvent(self, event):
                super(WrapperWidget, self).showEvent(event)
                self.layout().addWidget(self.VIEW)

        setattr(self.__class__, view.view_type_name(), WrapperWidget)
        widget = module_import() + "NukeWindowManager." + view.view_type_name()
        name = view.view_title()
        id = 'com.supamonks.kabaret.nuke.' + view.__class__.__name__

        property_pane = nuke.getPaneFor('Properties.1')

        class Panel(nukescripts.panels.PythonPanel):

            def __init__(self, widget, name, id):
                nukescripts.panels.PythonPanel.__init__(self, name, id)
                self.customKnob = nuke.PyCustom_Knob(
                    name, "",
                    "__import__('nukescripts').panels.WidgetKnob(" + widget + ")"
                )
                self.addKnob(self.customKnob)

            def setObjectName(self, object_name):
                return

        def addPanel():
            return Panel(widget, name, id).addToPane()

        nukescripts.panels.registerPanel(id, addPanel)
        return Panel(widget, name, id).addToPane(property_pane)


class SmksNukeSession(KabaretSession):

    def __init__(self, session_name='Kabaret', tick_every_ms=100):
        super(SmksNukeSession, self).__init__(session_name, False)
        self.tick_every_ms = tick_every_ms
        self.flow_context_panel_type = None
        self.flow_object_panel_type = None
        menubar = nuke.menu("Nuke")
        self.k_menu = menubar.addMenu("-[ K ]-")
        self._view_types = {
            FlowContextPanel.view_type_name(): FlowContextPanel
        }
        self.main_window_manager = None  # type: None|NukeWindowManager
        self._timer = None
        self.kabaret_context = None
        self._context_loaded = False
        self._message_box_handler = None

        try:
            current_user = _SESSION.cmds.Flow.current_user()
        except AttributeError:
            self.debug_mode = False
        else:
            current_type = UserType.get_level_of(current_user['type'])
            self.debug_mode = current_type >= UserType.get_level_of(UserType.SUP)

        nuke.addOnScriptLoad(self.load_callback)
        nuke.addOnScriptSave(self.save_callback)

    def log(self, context, *words):
        if 'cluster' in context.lower():
            return
        super(SmksNukeSession, self).log(context, *words)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        ClusterWithCredentials(self)

    def _on_cluster_connected(self):
        '''
        Overridden to also dispatch a 'cluster_connection' event to GUI.
        '''
        super(SmksNukeSession, self)._on_cluster_connected()
        self.dispatch_event(
            'cluster_connection',
            cluter_name=self._cluster_actor.get_cluster_name()
        )
        context_oid = os.environ.get('KABARET_CONTEXT_OID')
        if context_oid:
            self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

    def reload_kabaret(self):
        global _SESSION
        import smks_studio.flow
        from kabaret.app.ui.gui.widgets import editors
        import smks_kabaret.app.ui.gui.widgets.editors as smks_editors

        editors._FACTORY = None
        self.cmds.Flow.flush_projects()
        rreload(smks_studio.flow, exclude_pattern="*config*")

        context_oid = os.environ.get('KABARET_CONTEXT_OID')
        set_context_oid(context_oid)

        if context_oid:
            self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

    def reload_and_show_kabaret_context(self):
        self.reload_kabaret()
        self.show_kabaret_context()

    def show_kabaret_context(self):
        widget = "__import__('smks_studio.flow.common.dcc_scripts.nuke.config.ui', {}, {}, ['ui']).FlowContextPanel"
        name = 'Kabaret Context Tools'
        id = 'com.supamonks.kabaret.nuke.FlowContextPanel'
        flow_context_panel_type = my_registerWidgetAsPanel(widget, name, id)

        pane = nuke.getPaneFor('Properties.1')
        flow_context_panel_type(widget, name, id).addToPane(pane)

    def installFlowContextView(self):
        self.k_menu.addCommand("Kabaret Context Tools", self.reload_and_show_kabaret_context)

    def save_callback(self, *args):
        if not self.kabaret_context:
            return

        print("Custom save %r" % self.kabaret_context.oid())
        try:
            self.kabaret_context.on_nuke_save()
        except Exception as e:
            import traceback
            traceback.print_exc()
        print("-----------------------------------------------")

    def load_callback(self):
        if self._context_loaded or not self.kabaret_context:
            return
        self.start()

        if not self.kabaret_context:
            return

        print("Custom load %r" % self.kabaret_context.oid())
        self.kabaret_context.on_nuke_load()
        print("-----------------------------------------------")
        self._context_loaded = True

    def start_log(self, debug):
        import logging

        print("Running smks logging...")

        loggers = [logging.getLogger(name) for name in logging.root.manager.loggerDict]
        for logger in loggers:
            for handler in logger.handlers:
                logger.removeHandler(handler)

        smks_logger = logging.getLogger('kabaret.smks_studio')

        self._message_box_handler = NukeMessageBoxLogger(self.main_window_manager)
        self._message_box_handler.setLevel(logging.INFO)
        smks_logger.addHandler(self._message_box_handler)

        if debug:
            smks_logger.setLevel(logging.DEBUG)

        smks_logger.debug("Start smks logging !")

    def tick(self):
        super().tick()
        self.main_window_manager.show_messages()
        self.main_window_manager.show_finished_jobs()

    def start(self):
        global _SESSION

        self.installFlowContextView()

        self.main_window_manager = NukeWindowManager(self)
        self.start_log(self.debug_mode)

        self._timer = QtCore.QTimer()
        self._timer.timeout.connect(self.tick)
        self._timer.start(self.tick_every_ms)
        if self.kabaret_context:
            self.show_kabaret_context()
        _SESSION = self


def get_session():
    global _SESSION
    if _SESSION is None:
        _init_session()
    return _SESSION


def _init_session():
    import time
    global _SESSION
    global _TICK_TIMER

    _SESSION = SmksNukeSession(session_name="SmksNuke")
    logging.getLogger('kabaret.smks_studio.client').debug('Installing Kabaret Embedded Session')
    i = 0
    while i < 3:
        try:
            _SESSION.cmds.Cluster.supa_connect_from_env()
        except Exception as e:
            logging.getLogger('kabaret.smks_studio.client').debug('Error while connecting Kabaret: %r' % e)
            time.sleep(1)
            i = i + 1
        else:
            logging.getLogger('kabaret.smks_studio.client').debug('Session Start')
            break

    nuke.addOnScriptClose(uninit_session)

    return _SESSION


def uninit_session():
    global _SESSION
    if _SESSION is not None:
        del _SESSION
        _SESSION = None



def get_context_oid():
    return _CONTEXT_OID


def set_context_oid(oid):
    global _CONTEXT_OID
    _CONTEXT_OID = oid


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
            logging.getLogger("kabaret.smks_studio.nuke").debug("Trying to installing panel while session is not yet "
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
    from smks_studio.utils.python.install_env import install_maya_python_environment

    install_maya_python_environment()
    try:
        set_context_oid(os.environ.get('KABARET_CONTEXT_OID'))
        get_session()
    except:
        import traceback
        logging.getLogger('kabaret.context.nuke').error(traceback.format_exc())
        raise
    sys.stdin.flush()
    sys.stdout.flush()
    sys.stderr.flush()


def generic_init():
    install_kabaret()

