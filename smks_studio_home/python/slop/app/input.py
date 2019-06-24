class Input(object):

    class Type:
        FORM_DIALOG = 'form'
        FILE_DIALOG = 'file'
        MSG_DIALOG = 'message'

    def __init__(self, type, title):
        self.type = type
        self.options = dict()
        self.title = title
        self.buttons = []

        self.result = None
        self.values = {}

    def set_result(self, value):
        self.result = value

    def get_result(self):
        return self.result

    def add_button(self, label, value):
        if value is None:
            raise ValueError('You cannot use None as an input button value.')
        self.buttons.append((label, value))


class FormInput(Input):

    def __init__(self, title):
        super(FormInput, self).__init__(Input.Type.FORM_DIALOG, title)
        self.entries = []

    @staticmethod
    def message_box(app, title, message):
        inputs = FormInput(title)
        if '\n' in message and len(message) > 2000:
            inputs.add_field('message', 'multiline', value=message)
        elif '<' in message and '>' in message:
            inputs.add_field('message', 'html', value=message)
        else:
            inputs.add_text(message)
        inputs.add_button('Ok', 0)
        if not app.has_gui():
            print "%s: %s" % (title, message)
        app.plugins().get_gui().get_inputs(inputs)

    def add_text(self, text):
        self.entries.append((text, 'text', dict()))
        
    def add_field(self, field_name, field_type, **kwargs):
        """
        :param field_name: name of input parameter
        :param field_type: One of following string: "hidden", "text", "pick_item", "select_one", "select_list", "label"
        "book", "multiline", "html", "browse_open", "browse_save"
        """
        if field_name not in self.values:
            self.entries.append((field_name, field_type, kwargs))
        self.values[field_name] = kwargs.get('value')
    
    def has_value(self, field_name):
        return field_name in self.values
    
    def get_value(self, field_name):
        return self.values.get(field_name)

    def pprint(self):
        print('---------')
        print(self.title)
        for n, t, args in self.entries:
            print('  %s: %r (%s)' % (n, self.values.get(n), t))
        print('|'.join(['%s:%r' % b for b in self.buttons]))
        print('Result:', self.result)
        print('---------')


class FileInput(Input):

    class Mode:
        OPEN = 'open'
        SAVE = 'save'
        MULTIPLE = 'multi'
        DIR_ONLY = 'dir_only'
        DIR_AND_FILE = 'dir_n_files'

    def __init__(self, title, mode=Mode.OPEN, filter='*', start_path=''):
        super(FileInput, self).__init__(Input.Type.FILE_DIALOG, title)
        self.mode = mode
        self.filter = filter
        self.start_path = start_path
