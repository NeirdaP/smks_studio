from kabaret import flow


class BasicAction(flow.Action):

    MESSAGE = '# NOT IMPLEMENTED MESSAGE #'

    CANCEL, OK = 'Cancel', 'Run'

    BUTTONS = [CANCEL, OK]

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(self.MESSAGE)
        return self.BUTTONS
