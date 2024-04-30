# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import importlib
import os

import kabaret.flow as flow
from smks_kabaret.values.choices import SmksMultiChoice

from smks_studio.flow.common.action.in_dcc_actions import SupaSaveClientAction
from smks_studio.flow.common.file.versioning import VersionChoice
from smks_studio.utils.python import get_call_script

from smks_studio.flow.supalib.browser import LibraryView, LibraryFile, ModelsList, \
    ShadersList, ImagesList, ImportFileAction
from smks_kabaret.flow import SmksRelative, SmksObject, SmksAction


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


class NukeToolActionScript(SmksAction):
    _comp = flow.Parent(2)


class SupaSaveAction(SupaSaveClientAction):

    def _save_before_publish(self):
        from smks_studio.flow.common.dcc_scripts.nuke import utils
        utils.save_scene()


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


class ShowReadManagerAction(NukeToolActionScript):

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.nuke import read_manager
        read_manager.show_panel()


class NukeWriteNodesChoices(SmksMultiChoice):
    """
    List of Write nodes to render
    """
    STRICT_CHOICES = False
    _work = flow.Parent(3)

    def __init__(self, *args, **kwargs):
        super(NukeWriteNodesChoices, self).__init__(*args, **kwargs)
        self._choices = []

    def reset(self):
        self.set([])

    def get_comp_scene(self):
        try:
            return self._work.file
        except AttributeError:
            raise NotImplementedError()

    def update_choices_from_scene(self):
        script = self.get_comp_scene().get_direct_read_path()
        if os.path.isfile(script):
            with open(script, 'r') as fh:
                lines = fh.readlines()
            names = []
            store = False
            for line in lines:
                stripped = line.strip()
                if stripped.startswith('Write {'):
                    store = True
                    continue
                if stripped.startswith('name '):
                    if store:
                        names.append(stripped.split(' ', 1)[-1].strip())
                    store = False
            self._choices = names
        else:
            self._choices = []
        self.touch()

    def unfiltered_choices(self):
        try:
            import nuke
        except ImportError:
            if not self._choices:
                self.update_choices_from_scene()
            choices = self._choices
        else:
            choices = [node.name() for node in nuke.allNodes("Write")]
        return choices


class CompVersionChoice(VersionChoice):
    _comp = flow.Parent(3)

    def get_versionable(self):
        return self._comp.script


class NukeLocalRenderFromNukeGUIAction(SmksAction):
    """
    Create a new version of the render folder and render all frames in this nuke instance.
    You can choose the Write nodes to render. It will publish the nuke file before
    rendering if possible.
    """

    _comp = flow.Parent(2)

    validate_scene = flow.BoolParam(True)  # type: flow.values.BoolValue

    nodes = flow.Param([], NukeWriteNodesChoices)  # type: NukeWriteNodesChoices
    version = flow.Param(CompVersionChoice.get_default_value(), CompVersionChoice)  # type: CompVersionChoice

    DEFAULT_MESSAGE = "Create or use a version of the render folder and render " \
                      "all frames in this nuke instance. It will publish" \
                      "the nuke script too."

    OK = "Render"

    def get_buttons(self):
        if not self.nodes.get():
            self.nodes.set(self.nodes.unfiltered_choices())
        return super(NukeLocalRenderFromNukeGUIAction, self).get_buttons()

    def run(self, button):
        import nuke
        if button == self.CANCEL:
            return

        script_object = self._comp.script  # type: NukeScript

        if nuke.root().modified():
            nuke.scriptSave()

        # Set the version on the files we render:
        if script_object.can_publish()[0]:
            script_object.do_publish("Publish before rendering", self.validate_scene.get())

        start, end = self._comp.get_shot().get_montage().get_range()

        script_object.render_local(
            self._comp.layers, self.nodes.get(), start, end, self.version.get_version()
        )


class NukeContextTools(flow.Object):
    _work = flow.Parent()
    _task = flow.Parent(4)

    library = flow.Child(NukeLibraryView).ui(hidden=True)
    # open_library = flow.Child(OpenLibraryBrowserAction)
    supa_save = flow.Child(SupaSaveAction)
    read_manager = flow.Child(ShowReadManagerAction)
    local_render = flow.Child(NukeLocalRenderFromNukeGUIAction)\
        .ui(label="Local Render...")  # type: NukeLocalRenderFromNukeGUIAction

    def get_library(self):
        return self.library

    def on_nuke_load(self):
        """
        Call when nuke is opened. Run on_nuke_load from NukeWork
        """
        import nuke
        from smks_studio.flow.common.dcc_scripts.nuke.settings import set_ocio_config
        try:
            self._work.on_nuke_load()
        except AttributeError as e:
            print(e)

        # Setup color space
        nuke_color_space = self._work.get_settings().image.color_space.nuke_color_space
        if not nuke_color_space.active.get():
            return

        config_path = nuke_color_space.config_path.get()
        color_space = nuke_color_space.color_space.get()
        display = nuke_color_space.display.get()
        view = nuke_color_space.view.get()
        int_8_bit_files = nuke_color_space.color_space.get()
        int_16_bit_files = nuke_color_space.color_space.get()
        log_files = nuke_color_space.color_space.get()
        float_files = nuke_color_space.color_space.get()

        nuke.thisNode()["colorManagement"].setValue("OCIO")
        nuke.thisNode()["OCIO_config"].setValue("custom")
        nuke.thisNode()["customOCIOConfigPath"].setValue(config_path.replace("\\", "/"))
        nuke.thisNode()["workingSpaceLUT"].setValue(color_space)
        nuke.thisNode()["monitorLut"].setValue("{}/{}".format(display, view))
        nuke.thisNode()["monitorOutLUT"].setValue("{} ({})".format(view, display))
        nuke.thisNode()["int8Lut"].setValue(int_8_bit_files)
        nuke.thisNode()["int16Lut"].setValue(int_16_bit_files)
        nuke.thisNode()["logLut"].setValue(log_files)
        nuke.thisNode()["floatLut"].setValue(float_files)

    def on_nuke_save(self):
        """
        Call before nuke save. Run on_nuke_save from NukeWork
        """
        try:
            self._work.on_nuke_save()
        except AttributeError as e:
            print(e)
