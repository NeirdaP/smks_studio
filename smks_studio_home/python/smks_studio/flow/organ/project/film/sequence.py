# lib import

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.path import FolderMixin
from ...muster.submit import MusterSubmitSettings, ImageSettingsGroup, \
    VrakSettingsGroup, ExtensionValue, UpdateEidsFromVrakAction as _UpdateEidsFromVrakAction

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


class SetRangeFromSheetAction(flow.Action):

    _sequence = flow.Parent()
    shots_splitting = flow.SessionParam('').ui(editor="textarea")

    OK_BTN, CANCEL_BTN = "Set", "Cancel"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Copy the splitting data from the Sheet\nex:\n'P001\t\t10\t100\nP002\t\t101\t200'\n")
        return [self.CANCEL_BTN, self.OK_BTN]

    def split(self, input):
        lines = input.split('\n')
        for line in [l.split('\t') for l in lines]:
            line.remove('')
            shot_name, start, end = line
            try:
                shot = self._sequence.shots.get_mapped(shot_name)
                shot.montage.first.set(int(start))
                shot.montage.last.set(int(end))
            except flow.MissingChildError:
                print "WARNING: No shot for name: %r" % shot_name

    def run(self, button):
        if button == self.OK_BTN:
            if self.shots_splitting.get():
                self.split(self.shots_splitting.get())
                return self.get_result()
            else:
                self.message.set("<font color='red'>Please enter the splitting data</font>")
                return self.get_result(close=False)


class UpdateEidsFromVrakAction(_UpdateEidsFromVrakAction):

    _settings = flow.Parent()
    _sequence = flow.Parent(2)

    def get_eids_value(self):
        return self._settings.render_settings.vrak_render_eids

    def get_vrak_stage(self):
        return self._sequence.override_stage


class SequenceSettings(MusterSubmitSettings):

    update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)

    extension = flow.Param('exr', ExtensionValue)
    render_settings = flow.Child(VrakSettingsGroup)
    image_settings = flow.Child(ImageSettingsGroup)

    def reset(self):
        self.render_settings.reset()
        self.extension.reset()
        self.image_settings.reset()

    def as_dict(self):
        ret = dict({
            'sequence.extension': self.extension.resolved(),
        })
        ret.update(self.render_settings.as_dict('render'))
        ret.update(self.image_settings.as_dict('image'))
        return ret


class Sequence(flow.Object, FolderMixin):

    ICON = 'sequence'

    film = flow.Parent(2)

    layout = flow.Child(Layout)
    set_range = flow.Child(SetRangeFromSheetAction)
    shots = flow.Child(Shots)

    index = flow.Param(0)
    override_stage = flow.Child(SeqVrakStage)
    remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)

    settings = flow.Child(SequenceSettings)

    def get_settings(self):
        return self.settings
        
class CreateSequenceAction(flow.Action):

    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param('S001')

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
