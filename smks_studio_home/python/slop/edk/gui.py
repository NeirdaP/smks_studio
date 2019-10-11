'''



'''

from ..gui.qt import QtCore, QtWidgets
from ..gui.widgets.value_editor import ValueEditor


class GuiPlugin(object):
    
    def __init__(self):
        super(GuiPlugin, self).__init__()
        self.main_window = None
        self.app = None
        
    def install(self, slop_app, main_window):
        '''
        Subclasses must re-implement this to create their
        gui stuff. They MUST call the base class implementation.
        '''
        self.main_window = main_window
        self.app = slop_app
        
    def get_inputs(self, inputs):
        if not self.app.has_gui():
            raise RuntimeError('No GUI for input')
        return self.app.plugins().get_gui().get_inputs(inputs)


class WizardPlugin(object):
    
    def __init__(self):
        super(WizardPlugin, self).__init__()
        self.app = None

    def create_inputs(self, title):
        from slop.app.input import FormInput
        return FormInput(title)
    
    def get_inputs(self, inputs):
        #print "WIZARD GETS INPUTS", inputs
        if not self.app.has_gui():
            raise RuntimeError('No GUI for input')
        return self.app.plugins().get_gui().get_inputs(inputs)

    def set_app(self, app):
        '''
        Called by the plugin manager when a plugin file sets a Wizard.
        '''
        self.app = app
    
    def update_page(self):
        '''
        Called at wizard loading and after an action was done successfully and some other times...
        Must return the title to display on the page. 
        '''
        return '-= Wizard =-'
    
    def get_page_lists(self):
        '''
        Returns a list of (name, label), one per item list to display.
        '''
        return []
    
    def get_page_items(self, list_name):
        '''
        Returns a list of item id to display in the list with this name.
        '''
        return []

    def get_page_list_action(self, list_name):
        '''
        Returns a list of (name, label), one per action to show in the list contextual menu (when no
        item is under cursor).
        (Use (None, None) to add a separator)
        '''
        if list_name == 'Assets':
            return [
                ('create_asset', 'Create Asset'),
            ]
        elif list_name == 'Shaders':
            return [
                ('create_shader', 'Create Shader'),
            ]

    def get_page_item_action(self, list_name, item_id):
        '''
        Returns a list of (name, label), one per action to show in the item contextual menu.
        (Use (None, None) to add a separator)
        '''
        return []
    
    def do_page_item_action(self, list_name, item_id, action_name):
        '''
        Do the given action for the given item.
        '''
        raise NotImplementedError()
    
    def get_page_actions(self):
        '''
        Returns a list of (name, label), one for each action button to display.
        (Use (None, label) to add a separating header)
        '''
        return []
    
    def do_page_action(self, action_name):
        '''
        Do the given page action.
        '''
        raise NotImplementedError()
    
    