# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import importlib

import kabaret.flow as flow

from smks_studio.utils.python import get_call_script

from smks_studio.flow.supalib.browser import LibraryView, LibraryFile, ModelsList, \
    ShadersList, ImagesList, ImportFileAction
from smks_kabaret.flow import SmksRelative


def nuke_supa_save(publish_action, publish_message_value, also_validate):
    try:
        nuke = importlib.import_module("nuke")
    except ImportError:
        import traceback
        traceback.print_exc()
        return

    try:
       nuke.scriptSave()
    except Exception as err:
        nuke.critical(
            'Something went wrong while saving:/n   %s/n/nPublish aborted. ' %err
        )
        return

    publish_message = publish_action.publish_message
    validate = publish_action.validate
    publish_message.set(publish_message_value)
    validate.set(also_validate)

    return publish_action.run('Publish')


class NukeToolActionScript(flow.Action):

    _comp = flow.Parent(2)

    def needs_dialog(self):
        return False


class SupaSaveAction(NukeToolActionScript):
    _comp_parent = flow.Parent(2)

    publish_message = SmksRelative()
    validate = SmksRelative()
    status = SmksRelative()
    CANCEL, OK = 'Cancel', 'Publish'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Save your work!\nClick "Validate" to trigger pipeline actions.')
        return [self.CANCEL, self.OK]

    def _get_publish_action(self, ):
        try:
            return self._comp_parent.script.publish
        except AttributeError:
            # It means that we are in Burrow and comp_parent is the comp work
            return self._comp_parent.publish

    def run(self, button):
        if button == self.CANCEL:
            return self.get_result(close=True)

        if button == self.OK:
            publish_action = self._get_publish_action()
            return nuke_supa_save(publish_action, self.publish_message.get(), self.validate.get())

    def get_child_relative_oid(self, relation):
        publish_action = self._get_publish_action()
        if relation is SupaSaveAction.publish_message:
            return publish_action.publish_message.oid()
        if relation is SupaSaveAction.validate:
            return publish_action.validate.oid()
        if relation is SupaSaveAction.status:
            return publish_action.status.oid()


class OpenLibraryBrowserAction(flow.Action):

    _scene = flow.Parent(2)
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        from qtpy import QtCore

        from browser_view.view import BrowserView

        view = BrowserView(self.root().session(), oid=self._context.oid())
        view.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        view.show()
        view.on_show()


class ImportIntoSceneAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            nuke = importlib.import_module("nuke")
        except ImportError:
            return False
        else:
            return True

    def needs_dialog(self):
        return False

    def run(self, button):
        self._file.import_in_nuke()


class SelectInNukeAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            nuke = importlib.import_module("nuke")
        except ImportError:
            return False
        return True

    def needs_dialog(self):
        return not self._file.exists_in_current_scene()

    def get_buttons(self):
        self.message.set("This resource was not imported or has been moved")
        return ['Ok']

    def run(self, button):
        nuke = importlib.import_module("nuke")

        nodes = self._file.matching_nuke_nodes()

        [n['selected'].setValue(False) for n in nuke.selectedNodes()]
        for node in nodes:
            node['selected'].setValue(True)
            nuke.show(node)


class NukeFile(LibraryFile):

    LIBRARY_GROUP = "LIBRARY_NODE"
    LIBRARY_KNOB = "imported"

    PATH_ATTR = "library_path"
    CATEGORY_ATTR = "library_category"

    import_action = flow.Child(ImportIntoSceneAction).ui(label='Import into current scene')
    select_in_nuke = flow.Child(SelectInNukeAction)

    @classmethod
    def library_node(cls):
        nuke = importlib.import_module("nuke")

        lib_node = nuke.toNode(cls.LIBRARY_GROUP)
        if not lib_node:
            lib_node = nuke.createNode("NoOp")
            lib_node.setName(cls.LIBRARY_GROUP)
        return lib_node

    def import_in_nuke(self):
        nuke = importlib.import_module("nuke")

        path = self.path()
        imported = []

        if isinstance(self._files, ImagesList):
            image = path.split('.')
            if len(image) < 3:
                pattern = path
            else:
                pattern = '.'.join(image[:-2] + ['#' * len(image[-2]), image[-1]])
            pattern.replace('\\', '/')
            r = nuke.nodes.Read(name=self.namespace.get(), file=pattern)
            imported = [r]

        if imported:
            for node in imported:
                attribute = nuke.String_Knob(self.PATH_ATTR)
                attribute.setValue(path)
                attribute.setEnabled(False)
                node.addKnob(attribute)
                attribute = nuke.String_Knob(self.CATEGORY_ATTR)
                attribute.setValue(self._files.CATEGORY)
                attribute.setEnabled(False)
                node.addKnob(attribute)

                lib_node = self.library_node()
                attribute = nuke.String_Knob(self.LIBRARY_KNOB)
                attribute.setValue(node.name())
                lib_node.addKnob(attribute)

    def exists_in_current_scene(self):
        nuke = importlib.import_module("nuke")

        path = self.path()
        lib_node = self.library_node()
        for knob in lib_node.allKnobs():
            if knob.name() == self.LIBRARY_KNOB:
                node = nuke.toNode(knob.value())
                if node and node.knob(self.PATH_ATTR).getValue() == path:
                    return True
        return False

    def matching_nuke_nodes(self):
        nuke = importlib.import_module("nuke")

        path = self.path()
        objects = []

        lib_node = self.library_node()
        for knob in lib_node.allKnobs():
            if knob.name() == self.LIBRARY_KNOB:
                node = nuke.toNode(knob.value())
                if node and node.knob(self.PATH_ATTR).getValue() == path:
                    objects.append(node)
        return objects


class ShowAllImported(flow.Action):
    ICON = 'list_imported'

    _library = flow.Parent()

    def allow_context(self, context):
        try:
            nuke = importlib.import_module("nuke")
        except ImportError:
            return False
        else:
            return True

    def needs_dialog(self):
        return False

    def run(self, button):
        nuke = importlib.import_module("nuke")
        result = []

        lib_node = NukeFile.library_node()
        for knob in lib_node.allKnobs():
            if knob.name() == NukeFile.LIBRARY_KNOB:
                node = nuke.toNode(knob.value())
                result.append(node.knob(NukeFile.PATH_ATTR).getValue())
                node['selected'].setValue(True)
        return self.get_result(goto=' '.join(['path:'+path for path in result]))


class NukeLibraryView(LibraryView):

    _asset_task = flow.Parent(2)
    import_file_into_library = flow.Child(ImportFileAction)
    show_all_imported = flow.Child(ShowAllImported)

    def __init__(self, parent, name):
        super(NukeLibraryView, self).__init__(parent, name)
        self.library = None

    @classmethod
    def file_type(cls):
        return NukeFile

    def get_library(self):
        if not self.library:
            parent = self._asset_task
            while parent:
                try:
                    self.library = parent.get_library()
                    break
                except AttributeError:
                    parent = parent._mng.parent
        return self.library

    def get_browser_categories(self):
        categories = super(NukeLibraryView, self).get_browser_categories()
        return [cat for cat in categories if cat['id'] not in (ModelsList.CATEGORY, ShadersList.CATEGORY)]


class NukeContextTools(flow.Object):
    _work = flow.Parent()
    _task = flow.Parent(4)

    library = flow.Child(NukeLibraryView).ui(hidden=True)
    open_library = flow.Child(OpenLibraryBrowserAction)
    supa_save = flow.Child(SupaSaveAction)

    def get_library(self):
        return self.library


    def on_nuke_load(self):
        """
        Run on_nuke_load from Works and add Blender Colorspace settings if it is set in the Film Settings
        """
        from smks_studio.flow.common.dcc_scripts.nuke.utils import set_blender_filmic_colorspace, add_on_script_load
        if self._task.get_settings().global_settings.init_filmic_colorspace.get():
            add_on_script_load(set_blender_filmic_colorspace)
        try:
            self._work.on_nuke_load()
        except AttributeError as e:
            print(e)
