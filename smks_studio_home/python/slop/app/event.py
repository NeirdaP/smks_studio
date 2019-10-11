class Event(object):

    class TYPES:
        NONE = 0
        CREATE = 'CREATE'
        UPDATE = 'UPDATE'
        DELETE = 'DELETE'
        RESET = 'RESET'

        def __init__(self):
            pass

    def __init__(self, source, event_type, data_id, **data):
        self.source = source
        self.event_type = event_type or self.TYPES.NONE
        self.data_id = data_id
        self.data = data
