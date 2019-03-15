class Input(object):

    def __init__(self, title):
        self.title = title
        self.entries = []
        self.buttons = []
        self.result = None
        
        self.values = {}

    @staticmethod
    def message_box(app, title, message):
        inputs = Input(title)
        if '\n' in message and len(message) > 2000:
            inputs.add_field('message', 'multiline', message)
        elif '<' in message and '>' in message:
            inputs.add_field('message', 'html', message)
        else:
            inputs.add_text(message)
        inputs.add_button('Ok', 0)
        if not app.has_gui():
            print "%s: %s" % (title, message)
        app.plugins().get_gui().get_inputs(inputs)

    def add_button(self, label, value):
        if value is None:
            raise ValueError('You cannot use None as an input button value.')
        self.buttons.append((label, value))
    
    def add_text(self, text):
        self.entries.append((text, 'text'))
        
    def add_field(self, field_name, field_type, value=None):
        """
        :param field_name: name of input parameter
        :param field_type: One of following string: "hidden", "text", "pick_item", "select_one", "select_list", "label"
        "book", "multiline", "html", "browse_open", "browse_save"
        """
        if field_name not in self.values:
            self.entries.append((field_name, field_type))
        self.values[field_name] = value
    
    def has_value(self, field_name):
        return field_name in self.values
    
    def get_value(self, field_name):
        return self.values.get(field_name)
    
    def set_result(self, value):
        self.result = value
    
    def get_result(self):
        return self.result
    
    def pprint(self):
        print('---------')
        print(self.title)
        for n, t in self.entries:
            print('  %s: %r (%s)'%(n, self.values.get(n), t))
        print('|'.join([ '%s:%r'%b for b in self.buttons ]))
        print('Result:', self.result)
        print('---------')
        
        