import os

from kabaret import flow

from smks_studio.flow.common.browsing.browser import Browser, ExploreEditAction, BrowserItem


class FolderExploreAction(ExploreEditAction):

    def _get_edited_path(self, button):
        return self._mng.parent.path()


class ProdFolderExploreAction(ExploreEditAction):

    def allow_context(self, context):
        return True

    def _get_edited_path(self, button):
        return self._mng.parent.path()

    def run(self, button):
        path = self._get_edited_path(button)
        if not os.path.isdir(path):
            self._mng.parent.initialize()
        super(ProdFolderExploreAction, self).run(button)


class ProdFolder(Browser):

    ICON = 'folder'

    _parent = flow.Parent()

    explore = flow.Child(ProdFolderExploreAction)  # type: ProdFolderExploreAction
    _show_sequences = flow.Param(False).ui(editor="bool")

    def get_root_path(self):
        return os.path.normpath(self._parent.path() + '/' + self.name().upper())

    def initialize(self):
        path = self.path()
        if not os.path.isdir(path):
            os.makedirs(path)


class WorkFolder(ProdFolder):

    def initialize(self):
        super(WorkFolder, self).initialize()

        path = self.path()
        os.makedirs(os.path.join(path, "SRC"))
        os.makedirs(os.path.join(path, "REF"))
        os.makedirs(os.path.join(path, "OUT"))


class WorkFolderItem(BrowserItem):

    ICON = 'folder'

    explore = flow.Child(ProdFolderExploreAction)  # type: ProdFolderExploreAction

    def initialize(self):
        path = self.path()
        os.makedirs(path)
        os.makedirs(os.path.join(path, "SRC"))
        os.makedirs(os.path.join(path, "REF"))
        os.makedirs(os.path.join(path, "OUT"))


class CreateWorkFolderAction(flow.Action):

    _folder = flow.Parent()

    folder_name = flow.Param("")

    CANCEL, OK = 'Cancel', 'Create'

    def _fill_ui(self, ui):
        name = self._folder.name()
        if name.endswith('s'):
            name = name[:-1]
        ui['label'] = "Create %s" % name

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == 'Cancel':
            return

        path = os.path.join(self._folder.path(), self.folder_name.get())
        if os.path.exists(path):
            self.message.set("<font color='#F05656'>%r already exists</font>" % path)
            return self.get_result(close=False)
        os.makedirs(path)
        os.makedirs(os.path.join(path, "SRC"))
        os.makedirs(os.path.join(path, "REF"))
        os.makedirs(os.path.join(path, "OUT"))
        self._folder.touch()


class WorkFolders(ProdFolder):

    create_subfolder = flow.Child(CreateWorkFolderAction)  # type: CreateWorkFolderAction

    def _get_mapped_item_type(self, mapped_name):
        if self._entry_cache[mapped_name].is_dir():
            return WorkFolderItem
        return super(WorkFolders, self)._get_mapped_item_type(mapped_name)


class CreateFoldersAction(flow.Action):

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        for child in [child for child in dir(self._parent) if not child.startswith('_')]:
            child_attr = getattr(self._parent, child)
            if isinstance(child_attr, ProdFolder):
                child_attr.initialize()

    def allow_context(self, context):
        for child in [child for child in dir(self._parent) if not child.startswith('_')]:
            child_attr = getattr(self._parent, child)
            if isinstance(child_attr, ProdFolder):
                if not os.path.isdir(child_attr.path()):
                    return True
        return False

