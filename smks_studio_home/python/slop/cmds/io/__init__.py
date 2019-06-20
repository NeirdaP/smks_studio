

import os

from slop.app.event import Event
from slop.app.input import FormInput, FileInput

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection


class New(Cmd):
    
    def run(self):
        stage = self.app.session().stage()
        if stage is not None and stage.need_save():
            inputs = FormInput('New Stage')
            inputs.add_text('The stage %r has modifications.'%(stage.display_name(),))
            inputs.add_button('Discard Changes', 1)
            inputs.add_button('Cancel', 0)
            inputs = self.get_inputs(inputs)
            if not inputs.result:
                return

        self.app.dispatch_event(
            Event(self, Event.TYPES.RESET, 'stage')
        )

        self.app.session().new()
        self.app.session().stage().scene().refresh()

        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'stage')
        )
        self.app.cmds.item.current.reset()


class Open(Cmd):
    
    def run(self, filename=None, force=True):
        stage = self.app.session().stage()
        if not force:
            if stage is not None and stage.need_save():
                inputs = FormInput('Open Stage')
                inputs.add_text('The current stage has some unsaved changes.\n'
                                'Do you still want to open another stage and discard all changes ?')
                inputs.add_button('Yes', 1)
                inputs.add_button('No, Cancel!', 0)
                inputs = self.get_inputs(inputs)
                if not inputs.result:
                    return

        if not filename:
            input = FileInput('Open Stage', mode=FileInput.Mode.OPEN, filter='*.vrak', start_path=stage.filename())
            inputs = self.get_inputs(input)
            filename = inputs.result
            if not filename:
                return

        protocol_file = self.app.session().get_read_protocol(filename)
        if not protocol_file.read_exists():
            self.app.message('Open Canceled (file does not exist: %r)' % (filename,))
        
        self.app.dispatch_event(
            Event(self, Event.TYPES.RESET, 'stage')
        )

        self.app.session().open(filename)
        self.app.session().stage().scene().refresh()

        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'stage')
        )
        self.app.cmds.item.current.reset()
        
        
class Save(Cmd):

    def run(self, filename=None):
        stage = self.app.session().stage()
        if stage is None:
            FormInput.message_box(self.app, 'Save Stage', 'No stage found?!?')
            return

        if not filename:
            input = FileInput('Save Stage', mode=FileInput.Mode.SAVE, filter='*.vrak', start_path=stage.filename())
            inputs = self.get_inputs(input)
            filename = inputs.result
            if not filename:
                return
        
        same = os.path.normpath(filename) == os.path.normpath(stage.filename())
        if same and  not stage.need_save():
            FormInput.message_box(self.app, 'Save Stage', 'No changes to save')
            return

        dirname = os.path.dirname(filename)
        try:
            os.makedirs(dirname)
        except:
            pass
        if not same:
            stage.rename(filename)
        
        try:
            stage.save(True)
        except stage.WriteLockedError as err:
             FormInput.message_box(self.app, 'Save Stage',
                                           'Could not save the file %r (Write Locked).'
                                           '\n%s' % (stage.filename(), str(err)))
        except Exception as err:
            FormInput.message_box(self.app, 'Save Stage',
                                          'There was an error saving the file %r.'
                                          '\n%s' % (stage.filename(), str(err)))

        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'stage')
        )


class IOCmds(CmdCollection):
    new = New
    open = Open
    save = Save
