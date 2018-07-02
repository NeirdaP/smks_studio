

import os

from slop.app.event import Event
from slop.app.input import Input

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection


class New(Cmd):
    
    def run(self):
        stage = self.app.session().stage()
        if stage is not None and stage.need_save():
            inputs = Input('New Stage')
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
        if not force:
            stage = self.app.session().stage()
            if stage is not None and stage.need_save():
                inputs = Input('Open Stage')
                inputs.add_text('The stage %r has modifications.'%(stage.display_name(),))
                inputs.add_button('Discard Changes', 1)
                inputs.add_button('Cancel', 0)
                inputs = self.get_inputs(inputs)
                if not inputs.result:
                    return

        if not filename:
            inputs = Input('Open Scene')
            inputs.add_text('Select a scene to open')
            inputs.add_field('File Name', 'browse_open', None)
            inputs.add_button('Ok', 1)
            inputs.add_button('Cancel', 0)
            self.get_inputs(inputs)
            if not inputs.get_result():
                self.app.message('Open Canceled')
                return
            
            filename = inputs.get_value('File Name')

        if not filename:
            self.app.message('Open Canceled (no file specified)')
            return

        protocol_file = self.app.session().get_read_protocol(filename)
        if not protocol_file.read_exists():
            self.app.message('Open Canceled (file does not exist: %r)'%(filename,))
        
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

    def run(self):
        stage = self.app.session().stage()
        if stage is None:
            inputs = Input('Save Stage')
            inputs.add_text('No stage found?!?')
            inputs.add_button('Ok', 0)
            inputs = self.get_inputs(inputs)
            return
            
        inputs = Input('Save Stage')
        if stage.need_save():
            ok_text = 'Save'
        else:
            inputs.add_text('The stage %r has no modifications.'%(stage.display_name(),))
            ok_text = 'Save Anyway'
        inputs.add_field('File Name', 'browse_save', stage.filename())
        inputs.add_button(ok_text, 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        
        filename = inputs.get_value('File Name')
        same = filename == stage.filename()

        if not filename:
            inputs = Input('Save Stage')
            inputs.add_text('Aborted')
            inputs.add_button('Ok', 0)
            self.get_inputs(inputs)
            return
        
        allow_overwrite = False
        dirname = os.path.dirname(filename)
        if not os.path.isdir(dirname):
            if os.path.exists(dirname):
                inputs = Input('Save Stage')
                inputs.add_text('The path %r exists but is not a folder.'%(dirname,))
                inputs.add_button('Ok, I suck', 0)
                inputs = self.get_inputs(inputs)
                return
            
            create_dir_inputs = Input('Save Stage')
            create_dir_inputs.add_text('The folder %r does not exists.'%(dirname,))
            create_dir_inputs.add_button('Create and Save', 1)
            create_dir_inputs.add_button('Abort', 0)
            create_dir_inputs = self.get_inputs(create_dir_inputs)
            if not create_dir_inputs.get_result():
                return
            os.makedirs(dirname)
            
        elif os.path.exists(filename):
            if not same:
                confirm_inputs = Input('Save Stage')
                confirm_inputs.add_text('The file %r exists.'%(filename,))
                confirm_inputs.add_button('Overwrite', 1)
                confirm_inputs.add_button('Abort', 0)
                confirm_inputs = self.get_inputs(confirm_inputs)
                if not confirm_inputs.get_result():
                    return
            allow_overwrite = True
            
        if not same:
            stage.rename(filename)
        
        try:
            stage.save(allow_overwrite)
        except stage.WriteLockedError, err:
            err_inputs = Input('Save Stage')
            err_inputs.add_text('Could not save the file %r (Write Locked).'%(stage.filename(),))
            err_inputs.add_text(str(err))
            err_inputs.add_text('Ok :/', 0)
            self.get_inputs(err_inputs)
            return
        except Exception as err:
            err_inputs = Input('Save Stage')
            err_inputs.add_text('There was an error saving the file %r'%(stage.filename(),))
            err_inputs.add_text(str(err))
            err_inputs.add_text('Damit!', 0)
            self.get_inputs(err_inputs)
            return
        
class IOCmds(CmdCollection):
    new = New
    open = Open
    save = Save
    