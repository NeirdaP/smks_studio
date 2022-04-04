# import lib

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

    def _sync_with_disk(self, logger, recursive):
        import os

        path = self.path()
        if os.path.exists(path):
            folders = [
                name.rsplit('.')[0] for name in
                os.listdir(path)
                if (
                    '=' not in name
                    and
                    name.endswith('.vsl')
                    and
                    os.path.isfile(path+'/'+name)
                )
            ]
            for name in folders:
                if name not in self.mapped_names():
                    logger('Adding Extra Vsl', self.oid(), name)
                    self.do_create_vsl(name)
                else:
                    logger(' skipping creation of', name, '(already exists)')

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))


class BankVSLFolder(Folder):
    pass


class SharedVSL(SmksObject, FolderMixin):
    HELP_LINK = "https://sites.google.com/supamonks.com/vrak/vsl"
    ICON = 'vrak'

    bank_vsl = flow.Child(BankVSL)  # type: BankVSL
    bank_folder = flow.Child(BankVSLFolder)  # type: BankVSLFolder

    extra = flow.Child(ExtraVSLFiles).ui(sort_by="name")

    def get_all_vsl_paths(self):
        return [self.bank_vsl.filename.get()] + [
            self.extra.get_mapped(_name).filename.get()
            for _name in self.extra.mapped_names()
        ]

    def _sync_with_disk(self, logger, recursive):
        self.extra._sync_with_disk(logger, recursive)
