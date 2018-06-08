'''


'''



from .abstract_app import AbstractApp

class ScriptApp(AbstractApp):
    
    def __init__(self, title, stage_to_open=None):
        super(ScriptApp, self).__init__(resources=None, title=title, argv=[])

        if stage_to_open is not None:
            self.cmds.io.open(stage_to_open, force=True)
        else:
            self.cmds.io.new()

    def has_gui(self):
        return False
