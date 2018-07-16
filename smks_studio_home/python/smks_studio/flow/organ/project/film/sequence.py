# lib import

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.path import FolderMixin

from .shot import Shots
from .layout import Layout

class RemoveThisSequenceAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _sequence = flow.Parent()
    _sequences = flow.Parent(2)
    
    confirm = flow.Param('')
    
    def get_buttons(self):
        self.confirm.set('')
        self.message.set('NO UNDO!, please confirm by entering "CONFIRM" in the confirm field.')
        return ['Ok', 'Cancel']
        
    def run(self, button):
        if button == 'Cancel':
            return self.get_result(close=True)
        
        if self.confirm.get() != 'CONFIRM':
            self.message.set('Please enter "CONFIRM" in the confirm field!')
            self.confirm.set('')
            return self.get_result(close=False)
        
        if button == 'Ok':
            seqs = self._sequences # store it because the relation will no longer be valid after remove!
            seqs.remove(self._sequence.name())
            seqs.touch()

class SeqVrakStage(VrakStage):
    
    pass

class Sequence(flow.Object, FolderMixin):

    ICON = 'sequence'

    film = flow.Parent(2)

    layout = flow.Child(Layout)
    shots = flow.Child(Shots).ui(sort_by="name")

    index = flow.Param(0)
    override_stage = flow.Child(SeqVrakStage)
    remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)
        
class CreateSequenceAction(flow.Action):

    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param()

    def get_buttons(self):
        self.message.set('Enter Sequence name and click "Create".')
        return ['Create']
        
    def run(self, button):
        seq_name = str(self.sequence_name.get()) # cannot use unicode in **kwargs :/
        new_seq = self._sequences.add(seq_name)
        self._sequences.touch()
        self.message.set('Sequence %r created.' % (seq_name,))
        return self.get_result(goto=new_seq.oid())


class Sequences(flow.Map, FolderMixin):

    film = flow.Parent()

    create_sequence = flow.Child(CreateSequenceAction)

    @classmethod
    def mapped_type(cls):
        return Sequence

    def add(self, seq_name, object_type=Sequence):
        sequence = super(Sequences, self).add(seq_name, object_type)
        sequence.index.set(len(self))
        return sequence

    def path_basename(self):
        return ''
