import logging
import os
import datetime
import traceback

from collections import OrderedDict

from ..model import entities
from ..model import values


class Datetime(datetime.datetime):

    def __new__(cls, *args, **kwargs):
        if not args and not kwargs:
            return datetime.datetime.now()
        else:
            return super(cls).__new__(*args, **kwargs)

class PluginManager(object):
            
    def __init__(self, app):
        super(PluginManager, self).__init__()
        self._app = app
        
        self._resources = None
        
        self._entity_factories = entities.EntityFactories('Session Factories')
        self._entity_factories._app = app
        
        self._value_types_namespaces = values.NameSpace()
        self._value_types_namespaces._set('boolean', bool)
        self._value_types_namespaces._set('integer', int)
        self._value_types_namespaces._set('string', str)
        self._value_types_namespaces._set('datetime', Datetime)
        
        values.Expression.set_eval_context_getter(self._value_types_namespaces.as_context)

        self._default_value_editor_name = None
        self._value_editors = {}
        
        self._gui_main_window = None
        self._gui_plugins = OrderedDict()
        
        self._wizard = None
        
    def app(self):
        return self._app
    
    def session(self):
        return self._app.session()
    
    def set_resources(self, resources):
        self._resources = resources
    
    def resources(self):
        return self._resources
    
    def _get_scene(self):
        return self.session().stage().scene()
    
    def load_plugin(self, slop_plugin_init_filename):
        logging.getLogger('slop.app').debug("#--- Loading Slop plugins from", slop_plugin_init_filename)
        context = {'__file__': slop_plugin_init_filename, 'plugins': self}
        exec(open(slop_plugin_init_filename).read(), context)

    def init(self):
        # Load default plugins first:
        from .. import app
        default_plugin_init_filename = os.path.join(app.__file__, '../default_plugin_init.py')
        self.load_plugin(default_plugin_init_filename)
        
        # Load plugins in the environment variable SLOP_PLUGIN_PATH:
        def load_in_path(path):
            try: # path may not be a string
                plugin_file = os.path.join(path, 'slop_plugin_init.py')
            except TypeError:
                return
            if os.path.exists(plugin_file):
                self.load_plugin(plugin_file)
        
        plugin_path = os.environ.get('SLOP_PLUGIN_PATH', '')
        for path in plugin_path.split(';'):
            if not path:
                continue
            if os.path.isdir(path):
                load_in_path(path)
            else:
                try:
                    self.load_plugin(path)
                except:
                    logger = logging.getLogger('slop')
                    logger.warning('\n%s\n' % traceback.format_exc())
                    logger.warning('Could not load path from env var SLOP_PLUGIN_PATH: %r' % path)

    def add_entity_factory(self, factory):
        self._entity_factories.add_factory(factory)
        
    def entities(self):
        return self._entity_factories
    
    def get_entity_kinds(self):
        return self._entity_factories.get_kinds()
    
    def register_value_types(self, value_types):
        '''
        Registers some object types so that the values
        of the entities params can contain them.
        
        The value_types argument must be a mapping of
        name to type.
        '''
        for name, klass in value_types.items():
            self._value_types_namespaces.add(name, klass)            
    
    def get_value_type_namespace(self):
        return self._value_types_namespaces
    
    def set_default_value_editor_name(self, name):
        '''
        Change the name to lookup when an editor was not
        found for the given name.
        '''
        self._default_value_editor_name = name
        
    def register_value_editors(self, value_editors):
        '''
        Registers some editor types so that the values
        of the properties can be edited through GUI.
        
        The value_editors argument must be a mapping of
        name to editor class:
            {name: editor_class, name: editor_class}
        The editor_class must be a subclass of slop.edk.gui.ValueEditor
        '''
        self._value_editors.update(value_editors)
    
    def get_value_editor(self, editor_name, app, parent):
        try:
            editor_class = self._value_editors[editor_name]
        except KeyError:
            try:
                editor_class = self._value_editors[self._default_value_editor_name]
            except KeyError:
                return None
        return editor_class(app, parent)
    
    def register_file_protocols(self, protocols):
        '''
        Registers some file protocols to handle path/file related operations.
        
        The protocols argument must be a list of subclasses of
        slop.edk.file_protocol.FileProtocol
        Those classes will be instantiated when needed.
        
        /!\ BEWARE that protocol order matters: 
        the last one added will be ask to handle the url first.
        '''
        for protocol in protocols:
            self._app.session().add_file_protocol(protocol)
    
    def clear_file_protocols(self):
        self._app.session().clear_file_protocols()
        
    def get_cmd_collection(self):
        return self._app.cmds
    
    def has_gui(self):
        return self._app.has_gui()
    
    def add_gui_plugin(self, plugin):
        '''
        The plugin object should be a subclass of slop.edk.gui.GuiPlugin
        or have a compatible interface.
        '''
        self._gui_plugins[plugin] = False
    
    def set_wizard(self, wizard):
        '''
        The wizard object should be a subclass of slop.edk.gui.WizardPlugin
        or have a compatible interface.
        Only the last installed wizard will be in use.
        '''
        self._wizard = wizard
        self._wizard.set_app(self.app())
        
    def get_wizard(self):
        return self._wizard
    
    def _set_gui(self, main_window):
        '''
        Should only be called by the main_window
        '''
        if self._gui_main_window is not None:
            raise Exception('A GUI has already been set!!!')
        self._gui_main_window = main_window
    
    def get_gui(self):
        return self._gui_main_window
    
    def install_gui(self):
        '''
        Will install all the gui plugin not yet installed. 
        '''
        logger = logging.getLogger('slop')
        logger.debug('INSTALL GUI')
        for gui_plugin, installed in self._gui_plugins.items():
            logger.debug("\t %s %s", gui_plugin, installed)
            if not installed:
                self._gui_plugins[gui_plugin] = True
                gui_plugin.install(self._app, self._gui_main_window)
