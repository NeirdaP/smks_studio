from __future__ import absolute_import


# lib imports
import traceback

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.supalib.browser import LibraryView, LibraryFile, ModelsList, ShadersList, ImagesList, ImportFileAction


def _do_add_selection_to_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.add_selection_to_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


def _do_remove_selection_from_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.remove_selection_from_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))



def supa_save(publish_action, publish_message_value, also_validate):
    from qtpy import QtWidgets

    try:
        import maya.cmds  # @UnresolvedImport
    except ImportError:
        QtWidgets.QMessageBox.critical(
            None, 'Supa Save',
            'Please run this in Maya\nError:\n' +
            traceback.format_exc()
        )
        return

    try:
        maya.cmds.file(save=True)
    except Exception as err:
        QtWidgets.QMessageBox.critical(
            None, 'Supa Save',
            'Something went wrong while saving:\n   %s\n\nPublish aborted. ' %err
        )
        return

    publish_message = publish_action.publish_message
    validate = publish_action.validate
    publish_message.set(publish_message_value)
    validate.set(also_validate)

    publish_action.run('Publish')


class MayaToolActionScript(flow.Action):
    """
    WARNING: OBSOLETE CLASS
    """

    def __init__(self, parent, name):
        import logging

        super(MayaToolActionScript, self).__init__(parent, name)
        logging.getLogger('kabaret.smks_studio.maya').debug("WARNING: MayaToolActionScript should not be used anymore")


class ImportSelectionAction(flow.Action):

    _library = flow.Parent()
    _context = flow.Parent(2)

    def __init__(self, parent, name):
        super(ImportSelectionAction, self).__init__(parent, name)

    def category(self):
        raise NotImplementedError()

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return True

    @classmethod
    def validate_import(cls, data):
        import maya.cmds as cmds

        selected = cmds.ls(selection=True)
        if not selected:
            return False, 'Please select something'
        return True, ''

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds

        from smks_studio.flow.supalib.browser.file_dialog import ImportDialog

        main_window = self._context.get_main_window()
        dialog = ImportDialog(self._library, main_window, self.validate_import)
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_import(_dialog))

        dialog.file_edit.setEnabled(False)
        dialog.file_browse_btn.setEnabled(False)
        dialog.file_edit.setText(cmds.file(q=True, sn=True))
        dialog.fill_data()
        dialog.show()
        info = cmds.fileInfo(query=True)
        editor = None
        for i, item in enumerate(info):
            if item == 'product':
                editor = info[i+1]
                break
        if editor:
            index = dialog.file_form.editor_box.findData(editor)
            if index < 0:
                dialog.file_form.editor_box.insertItem(0, editor, editor)
                index = 0
            dialog.file_form.editor_box.setCurrentIndex(index)

        index = dialog.file_form.category_box.findData(self.category())
        dialog.file_form.category_box.setCurrentIndex(index)


    def handle_import(self, dialog):
        import maya.cmds as cmds
        import tempfile
        import os

        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name
        current_selection = cmds.ls(selection=True)
        self.export(tmp_file, current_selection)
        cmds.select(current_selection)

        data = dialog.get_data()
        path = tmp_file
        category = data.pop('category')
        thumbnail = data.pop('thumbnail')
        category, file = self._library.add_file(path, category, data)
        if thumbnail:
            self._library.update_file_thumbnail(category, file, thumbnail)
        os.remove(tmp_file)

    def export(self, destination_file, maya_objects):
        raise NotImplementedError()


class ImportSelectionAsModelAction(ImportSelectionAction):

    ICON = 'import_model_into_lib'

    def category(self):
        return ModelsList.CATEGORY

    def export(self, destination_file, maya_objects):
        import maya.cmds as cmds
        cmds.select(cmds.ls(maya_objects, shapes=True, geometry=True, transforms=True))
        cmds.file(destination_file, options="v=0;", force=True, exportSelected=True,
                  shader=False, constraints=False, constructionHistory=False, type="mayaAscii")


class ImportSelectionAsShaderAction(ImportSelectionAction):

    ICON = 'import_shader_into_lib'

    def category(self):
        return ShadersList.CATEGORY

    def export(self, destination_file, maya_objects):
        import maya.cmds as cmds

        shaders = []
        for shape in cmds.listRelatives(maya_objects, shapes=True):
            shading = cmds.listConnections(shape, type='shadingEngine')
            if shading:
                connections = cmds.ls(cmds.listConnections(shading, d=False, s=True), materials=True)
                if connections:
                    shaders += connections

        if not shaders:
            raise RuntimeError("Cannot find any shaders !")
        cmds.select(shaders)
        cmds.file(destination_file, options="v=0;", force=True, exportSelected=True, shader=True,
                  constraints=False, constructionHistory=False, type="mayaAscii")


class ImportIntoSceneAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        else:
            return True

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds
        path = self._file.path.get()
        if isinstance(self._file._files, (ModelsList, ShadersList)):
            cmds.file(path, reference=True)
        elif isinstance(self._file._files, ImagesList):
            file_node = cmds.shadingNode('file', asTexture=True)
            cmds.setAttr(file_node + '.fileTextureName', path, type='string')


class MayaFile(LibraryFile):

    import_action = flow.Child(ImportIntoSceneAction).ui(label='Import into current scene')


class MayaLibraryView(LibraryView):

    _asset_task = flow.Parent(2)
    import_selection_geom_into_library = flow.Child(ImportSelectionAsModelAction)
    import_selection_shader_into_library = flow.Child(ImportSelectionAsShaderAction)
    import_file_into_library = flow.Child(ImportFileAction)

    def __init__(self, parent, name):
        super(MayaLibraryView, self).__init__(parent, name)
        self.library = None

    @classmethod
    def file_type(cls):
        return MayaFile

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


class MayaContext(flow.Object):

    ICON = 'maya_tools'

    _parent = flow.Parent()
    library = flow.Child(MayaLibraryView).ui(hidden=True)

    def get_main_window(self):
        try:
            return self.root().session().main_window_manager.main_window
        except AttributeError as e:
            import logging
            logging.getLogger('kabaret.smks_studio.maya').warn("Cannot find MainWindow: %r", e)
        return None

    def get_library(self):
        return self.library


class SupaSaveClientAction(flow.Action):

    _scene_parent = flow.Parent(2)

    publish_message = flow.Param('').ui(editor='textarea', wrap=True, editable=True)
    validate = flow.Param(True).ui(editor='bool')

    def get_buttons(self):
        self.message.set('Save you work!\nClick "Validate" to trigger pipeline actions.')
        return ['Run', 'Close']

    def _get_publish_action(self ,):
        return self._scene_parent.scene.publish

    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)

        if button == 'Run':
            publish_action = self._get_publish_action()
            supa_save(publish_action, self.publish_message.get(), self.validate.get())
            return self.get_result(close=True)


class AddToBKSNAction(flow.Action):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_bksn_set_name():
            _do_add_selection_to_set(self.get_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_bksn_set_name(self):
        return self._scene.asset.asset_config.get_bksn_set_name()


class RemoveFromBKSNAction(flow.Action):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_bksn_set_name():
            _do_remove_selection_from_set(self.get_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_bksn_set_name(self):
        return self._scene.asset.asset_config.get_bksn_set_name()


class AddToStaticBKSNAction(flow.Action):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_static_bksn_set_name():
            _do_add_selection_to_set(self.get_static_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_static_bksn_set_name(self):
        return self._scene.asset.asset_config.get_static_bksn_set_name()


class RemoveFromStaticBKSNAction(flow.Action):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_static_bksn_set_name():
            _do_remove_selection_from_set(self.get_static_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_static_bksn_set_name(self):
        return self._scene.asset.asset_config.get_static_bksn_set_name()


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
