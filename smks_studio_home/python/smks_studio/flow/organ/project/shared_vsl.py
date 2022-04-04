# kabaret.flow imports
import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.vrak import VSLFile


class GenericExtraVSL(VSLFile):

    pass

class BankVSL(GenericExtraVSL):

    shared_vsls = flow.Parent()
    bank = flow.Parent(2)

class ExtraVSL(GenericExtraVSL):

    shared_vsls = flow.Parent(2)
    bank = flow.Parent(3)

class CreateExtraVSLAction(flow.Action):

    _vsls = flow.Parent()

    extra_vsl_name = flow.Param('MaterialLib')

    def __init__(self, *args, **kwargs):
        super(CreateExtraVSLAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        self.message.set('Please enter the name of the extra vsl file.')
        return ['Create Exta VSL File']

    def needs_dialog(self):
        return True

    def run(self, button):
        name = self.extra_vsl_name.get()
        if '_' in name or ' ' in name:
            self.message.set('Invalid character in vsl name (Only letters and numbers).')
            return self.get_result(close=False)

        self._vsls.do_create_vsl(name)
        self._vsls.touch()
        return self.get_result()

class ExtraVSLFiles(flow.Map, FolderMixin):

    create_vsl = flow.Child(CreateExtraVSLAction)  # type: CreateExtraVSLAction

    @classmethod
    def mapped_type(cls):
        return ExtraVSL

    def do_create_vsl(self, name):
        name = str(name) # cant unicode in kwargs...
        vsl = self.add(name)
        self.touch() #TODO: this should occur automaticaly!!! >:/
        return vsl


class BankVSLFolder(Folder):
    pass

class SharedVSL(SmksObject, FolderMixin):

    ICON = 'vrak'

    bank_vsl = flow.Child(BankVSL)  # type: BankVSL
    bank_folder = flow.Child(BankVSLFolder)  # type: BankVSLFolder

    extra = flow.Child(ExtraVSLFiles).ui(sort_by="name")

    def get_all_vsl_paths(self):
        return [self.bank_vsl.filename.get()] + [
            self.extra.get_mapped(_name).filename.get()
            for _name in self.extra.mapped_names()
        ]
