from __future__ import absolute_import

import logging
import os
import time

import kabaret.flow as flow
from kabaret import flow

import smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager
from kabaret.app import resources
from smks_kabaret.flow import SmksAction, SmksObject, indexed_relation
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.supalib.browser import LibraryView, LibraryFile, ModelsList, \
    ShadersList, ImagesList, ActorsList, LightsList, ImportFileAction, ThumbnailAction
from .images import PDPlayer
from .in_dcc_actions import SupaSaveClientAction
from .video import QuickTime

from smks_studio.utils.color import (
    GREEN_BUTTON_COLOR, GRAY_BUTTON_COLOR, ORANGE_BUTTON_COLOR, RED_BUTTON_COLOR,
    LIGHT_ORANGE_BUTTON_COLOR
)

# lib imports

def _do_add_selection_to_set(name):
    import sys
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
    maya_assets_module.add_selection_to_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


def _do_remove_selection_from_set(name):
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
    maya_assets_module.remove_selection_from_set(name)


class MayaToolActionScript(flow.Action):
    """
    WARNING: OBSOLETE CLASS
    """

    def __init__(self, parent, name):
        import logging

        super(MayaToolActionScript, self).__init__(parent, name)
        logging.getLogger('kabaret.smks_studio.maya').debug("WARNING: MayaToolActionScript should not be used anymore")


class ExportSelectionAction(flow.Action):
    _library = flow.Parent()
    _context = flow.Parent(2)  # type: MayaContext

    def __init__(self, parent, name):
        super(ExportSelectionAction, self).__init__(parent, name)

    def category(self):
        raise NotImplementedError()

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return True

    @classmethod
    def export_dependencies(cls, destination_folder, files_dependencies):
        import os
        import shutil
        import maya.cmds as cmds

        transfers = []
        if files_dependencies:
            try:
                os.makedirs(destination_folder)
            except OSError:
                pass
            for file_dep in files_dependencies:
                texture = cmds.getAttr(file_dep + '.fileTextureName')
                if not os.path.exists(texture):
                    continue

                new_path = os.path.join(destination_folder, os.path.basename(texture))
                shutil.copyfile(texture, new_path)
                transfers.append((file_dep, new_path))

            cmds.undoInfo(openChunk=True)
            try:
                for file_dep, new_path in transfers:
                    cmds.setAttr(file_dep + '.fileTextureName', new_path, type='string')
            finally:
                cmds.undoInfo(closeChunk=True)
        return transfers

    @classmethod
    def to_export(cls):
        import maya.cmds as cmds
        return cmds.ls(selection=True)

    @classmethod
    def validate_import(cls, data):
        exported = cls.to_export()
        if not exported:
            return False, 'Please select something'
        return True, ''

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.supalib.browser.file_dialog import ImportDialog

        main_window = self._context.get_main_window()
        dialog = ImportDialog(self._library, main_window, self.validate_import)
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_export(_dialog))
        self.configure_dialog(dialog)

    def configure_dialog(self, dialog):
        import maya.cmds as cmds

        dialog.file_edit.setEnabled(False)
        dialog.file_browse_btn.setEnabled(False)
        dialog.file_edit.setText(cmds.file(q=True, sn=True) or "Untitled.ma")
        dialog.fill_data()
        dialog.file_form.category_box.setItemText(dialog.file_form.category_box.currentIndex(), "Shaders")
        dialog.show()
        info = cmds.fileInfo(query=True)
        editor = None
        for i, item in enumerate(info):
            if item == 'version':
                editor = 'Maya ' + info[i + 1]
                break
        if editor:
            index = dialog.file_form.editor_box.findData(editor)
            if index < 0:
                dialog.file_form.editor_box.insertItem(0, editor, editor)
                index = 0
            dialog.file_form.editor_box.setCurrentIndex(index)

        index = dialog.file_form.category_box.findData(self.category())
        dialog.file_form.category_box.setCurrentIndex(index)

    def export_selected(self, destination_file, namespace, **kwargs):
        import maya.cmds as cmds
        return cmds.file(destination_file, force=True, exportSelected=True,
                         relativeNamespace=namespace, shader=True, constraints=False,
                         constructionHistory=False, type="mayaAscii")

    def export(self, destination_folder, destination_name, maya_objects, **kwargs):
        import os

        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_objects = maya_objects + (cmds.listRelatives(maya_objects) or [])
        objects, relativeNamespace = maya_utils.ls(maya_objects, showNamespace=True)
        relativeNamespace = ':' + relativeNamespace

        if not objects:
            raise RuntimeError("Cannot export %r", maya_objects)

        shaders = maya_utils.get_shaders_from_objects(maya_objects)

        dependencies = maya_utils.dependencies_of(shaders)
        to_export = objects + shaders + dependencies

        files_dependencies = [dependency for dependency in dependencies if 'file' in cmds.nodeType(dependency).lower()]

        if files_dependencies:
            dep_folder = os.path.join(destination_folder, destination_name + '.dependencies')
            self.export_dependencies(dep_folder, files_dependencies)

        if not destination_name.endswith('.ma'):
            destination_name = destination_name + '.ma'
        destination_file = os.path.join(destination_folder, destination_name)

        cmds.select(to_export)
        result = self.export_selected(destination_file, relativeNamespace)

        if files_dependencies:
            cmds.undo()
        return result, to_export

    def handle_export(self, dialog):
        import maya.cmds as cmds
        import tempfile
        import os

        current_selection = self.to_export()

        data = dialog.get_data()
        path = data.pop('path')
        category = data.pop('category')
        thumbnail = data.pop('thumbnail')
        data['tags'] += ' ' + self.root().project().name()

        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name
        category, file = self._library.add_file(tmp_file, category, data)
        self._library.get_file(category, file).original_path.set(path)
        os.remove(tmp_file)

        destination_dir, destination_name = os.path.split(file)
        self.export(destination_dir, destination_name, current_selection)
        cmds.select(current_selection)

        data['_original_path'] = cmds.file(q=True, sn=True)
        if thumbnail:
            self._library.update_file_thumbnail(category, file, thumbnail)
        self._library.get_library().touch()

    def set_thumbnail_from_playblast(self, dialog):
        import tempfile
        import shutil
        import os
        import maya.cmds as cmds

        from ..dcc_scripts.playblast import playblast_manager

        frame = cmds.currentTime(q=True)
        tmp_thumb_folder = tempfile.mkdtemp()
        manager = smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager.MayaBlastManager(None, None,
                                                                                                        None, None, '',
                                                                                                        tmp_thumb_folder,
                                                                                                        cmds.file(
                                                                                                            sn=True,
                                                                                                            q=True))

        to_export = self.to_export()
        hidden = cmds.ls(visible=True, geometry=True)
        cmds.hide(hidden)
        cmds.showHidden(to_export)
        blast = manager.blast(type=playblast_manager.SEQ, camera='', sound=None, start=frame, end=frame,
                              width=512, height=512,
                              scale=1, bg_color=None,
                              display_types='', display_options=[], hud_options=None)
        cmds.showHidden(hidden)
        cmds.select(to_export)
        dialog.file_form.set_thumbnail(os.path.join(blast.seq_path(), os.listdir(blast.seq_path())[0]))
        cmds.currentTime(frame)
        shutil.rmtree(tmp_thumb_folder)


class ExportSelectionAsModelAction(ExportSelectionAction):
    ICON = 'import_model_into_lib'

    @classmethod
    def to_export(cls):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_selection
        selection = get_selection()

        return cmds.ls(selection, shapes=True, geometry=True, materials=True, transforms=True)

    @classmethod
    def validate_import(cls, data):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_selection
        selection = get_selection()

        if not selection:
            return False, 'Please select something'

        selected = cmds.ls(selection, shapes=True, geometry=True, materials=True, transforms=True)
        if not selected:
            return False, 'Please select a geom'
        return True, ''

    def category(self):
        return ModelsList.CATEGORY

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ExportSelectionAsModelAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Set From Maya View', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_playblast(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)


class ExportSelectionAsSceneAction(ExportSelectionAction):
    ICON = 'import_actor_into_lib'

    @classmethod
    def to_export(cls):
        import maya.cmds as cmds
        return cmds.ls(selection=True)

    def export_selected(self, destination_file, namespace):
        import maya.cmds as cmds
        return cmds.file(destination_file, force=True, exportSelected=True,
                         relativeNamespace=namespace, shader=True, constraints=True,
                         constructionHistory=True, type="mayaAscii")

    def category(self):
        return ActorsList.CATEGORY

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ExportSelectionAsSceneAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Set From Maya View', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_playblast(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)


class ExportSelectionAsLightAction(ExportSelectionAction):
    ICON = 'import_light_into_lib'

    @classmethod
    def to_export(cls):
        import maya.cmds as cmds
        return cmds.ls(selection=True, lights=True, transforms=True)

    @classmethod
    def validate_import(cls, data):
        import maya.cmds as cmds

        selected = cmds.ls(selection=True)
        if not selected:
            return False, 'Please select something'

        selected = selected + (cmds.listRelatives(selected, children=True) or [])
        selected = cmds.ls(selected, lights=True)
        if not selected:
            return False, 'Please select a light'
        return True, ''

    def category(self):
        return LightsList.CATEGORY

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ExportSelectionAsLightAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Set From Maya View', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_playblast(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)


class ExportSelectionAsShaderAction(ExportSelectionAction):
    ICON = 'import_shader_into_lib'

    @classmethod
    def to_export(cls):
        import maya.cmds as cmds

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        current_selection = cmds.ls(selection=True)
        maya_objects = current_selection
        maya_objects = maya_objects + (cmds.listRelatives(maya_objects, shapes=True) or [])
        objects = cmds.ls(maya_objects, geometry=True, lights=True)
        shaders = maya_utils.get_shaders_from_objects(objects)
        return shaders

    def category(self):
        return ShadersList.CATEGORY

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ExportSelectionAsShaderAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Render Template Thumbnail', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_rendering(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)

    def set_thumbnail_from_rendering(self, dialog):
        import maya.cmds as cmds
        import tempfile
        import os

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        tmp_folder = tempfile.mkdtemp()
        shaders = self.to_export()
        if not shaders:
            cmds.confirmDialog(title='Fail', message="No shaders found !", button=['Ok'],
                               defaultButton='Ok', dismissString='Ok')
            return

        cmds.undoInfo(openChunk=True)
        hidden = cmds.ls(shapes=True, geometry=True)
        cmds.hide(hidden)
        created_objects = maya_utils.create_render_template_scene(shaders[0])
        created_objects += maya_utils.create_template_camera(created_objects)
        cmds.undoInfo(closeChunk=True)

        maya_utils.render_vray(os.path.join(tmp_folder, 'thumbnail'), 512, 512)

        cmds.delete(created_objects)
        cmds.showHidden(hidden)

        rendered = os.listdir(tmp_folder)
        if rendered:
            dialog.file_form.set_thumbnail(os.path.join(tmp_folder, rendered[0]))

        cmds.select(current_selection)


class ImportIntoSceneAction(flow.Action):
    ICON = 'import_in_maya'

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
        self._file.import_in_maya()


class SelectInMayaAction(flow.Action):
    ICON = 'maya_select'

    _file = flow.Parent()

    CANCEL = 'Cancel'

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return True

    def needs_dialog(self):
        return not self._file.exists_in_current_scene()

    def get_buttons(self):
        self.message.set("This resource was not imported or has been moved")
        return [self.CANCEL]

    def run(self, button):
        import maya.cmds as cmds

        if button == self.CANCEL:
            return

        objects = self._file.matching_maya_objects()
        cmds.select(objects)


class AssignInMayaAction(flow.Action):
    ICON = 'assign_material'

    _file = flow.Parent()

    CANCEL = 'Cancel'

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return isinstance(self._file._files, ShadersList)

    def needs_dialog(self):
        import maya.cmds as cmds
        return not cmds.ls(sl=True)

    def get_buttons(self):
        self.message.set("Please select the target to which you want to assign material")
        return [self.CANCEL]

    def run(self, button):
        import maya.cmds as cmds

        if button == self.CANCEL:
            return
        objects = cmds.ls(sl=True, l=True)
        if not self._file.exists_in_current_scene():
            self._file.import_in_maya()
        shaders = cmds.ls(self._file.matching_maya_objects())
        for shader in shaders:
            shader = cmds.ls(shader, materials=True)
            if not shader:
                continue
            shader = shader[0]
            cmds.select(shader)
            for object in objects:
                object_shd_group = cmds.sets(name='%sSG' % object, empty=True, renderable=True,
                                             noSurfaceShader=True)
                try:
                    shapes = cmds.listRelatives(object, shapes=True, fullPath=True)
                    if shapes:
                        for shape in shapes:
                            cmds.sets(shape, e=True, forceElement=object_shd_group)
                    cmds.sets(object, e=True, forceElement=object_shd_group)
                except ValueError as e:
                    print("Error when assign matertials: %r" % str(e))
                cmds.connectAttr('%s.outColor' % shader, '%s.surfaceShader' % object_shd_group)
                try:
                    cmds.connectAttr('%s.displacement' % shader, '%s.displacementShader' % object_shd_group)
                except RuntimeError:
                    pass
            break


class ShowAllImported(flow.Action):
    ICON = 'list_imported'

    _library = flow.Parent()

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
        try:
            imported = cmds.sets(MayaFile.LIBRARY_SET, q=True)
        except (ValueError, TypeError):
            return

        result = []
        objects = []

        if imported:
            attribute = "." + MayaFile.PATH_ATTR
            for object in imported:
                try:
                    result.append(cmds.getAttr(object + attribute))
                    objects.append(object)
                except ValueError:
                    pass
        cmds.select(objects)
        return self.get_result(goto=' '.join(['path:' + path for path in result]))


class RenderThumbnailAction(ThumbnailAction):

    def needs_dialog(self):
        return False

    def run(self, button):
        import maya.cmds as cmds
        import tempfile
        import os

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        tmp_folder = tempfile.mkdtemp()
        current_selection = cmds.ls(selection=True)
        if not self._file.exists_in_current_scene():
            self._file.import_in_maya()
        shaders = self._file.matching_maya_objects()

        hidden = cmds.ls(shapes=True, geometry=True)
        cmds.hide(hidden)
        for shader in shaders:
            shader = cmds.ls(shader, materials=True)
            if not shader:
                continue
            shader = shader[0]
            cmds.undoInfo(openChunk=True)
            created_objects = []
            try:
                created_objects = maya_utils.create_render_template_scene(shader)
                created_objects += maya_utils.create_template_camera(created_objects)
                cmds.undoInfo(closeChunk=True)
            except RuntimeError as e:
                cmds.undoInfo(closeChunk=True)
                cmds.undo()
            else:
                maya_utils.render_vray(os.path.join(tmp_folder, 'thumbnail'), 512, 512)
                cmds.undo()
                rendered = os.listdir(tmp_folder)
                if rendered:
                    self._file.set_thumbnail(os.path.join(tmp_folder, rendered[0]))
                    break
            if created_objects:
                cmds.delete(created_objects)

        cmds.showHidden(hidden)
        cmds.select(current_selection)


class BlastThumbnailAction(ThumbnailAction):

    def needs_dialog(self):
        return False

    def run(self, button):
        import tempfile
        import shutil
        import os
        import maya.cmds as cmds

        from ..dcc_scripts.playblast import playblast_manager

        frame = cmds.currentTime(q=True)
        tmp_thumb_folder = tempfile.mkdtemp()
        manager = smks_studio.flow.common.dcc_scripts.maya.playblast.playblast_manager.MayaBlastManager(None, None,
                                                                                                        None, None,
                                                                                                        None, None, '',
                                                                                                        tmp_thumb_folder,
                                                                                                        cmds.file(
                                                                                                            sn=True,
                                                                                                            q=True))

        selected = cmds.ls(selection=True)
        hidden = cmds.ls(visible=True, geometry=True)
        cmds.hide(hidden)
        cmds.showHidden(selected)
        blast = manager.blast(type=playblast_manager.SEQ, camera='', sound=None, start=frame, end=frame,
                              width=512, height=512,
                              scale=1, bg_color=None,
                              display_types='', display_options=[], hud_options=None)
        cmds.showHidden(hidden)
        cmds.select(selected)
        self._file.set_thumbnail(os.path.join(blast.seq_path(), os.listdir(blast.seq_path())[0]))
        self._file.touch()
        cmds.currentTime(frame)
        shutil.rmtree(tmp_thumb_folder)


class MayaFile(LibraryFile):
    LIBRARY_NAMESPACE = "LIBRARY"
    LIBRARY_GROUP = "LIBRARY:GROUP"
    LIBRARY_SET = "LIBRARY_SET"

    PATH_ATTR = "library_path"
    CATEGORY_ATTR = "library_category"

    import_action = flow.Child(ImportIntoSceneAction).ui(label='Import into current scene')
    select_in_maya = flow.Child(SelectInMayaAction)
    assign_material = flow.Child(AssignInMayaAction)
    render_thumbnail = flow.Child(RenderThumbnailAction)
    blast_thumbnail = flow.Child(BlastThumbnailAction)

    def import_in_maya(self):
        import maya.cmds as cmds

        path = self.path()
        imported = []
        if isinstance(self._files, (ModelsList, ShadersList, ActorsList, LightsList)):
            imported = cmds.file(path, i=True, groupReference=True, groupName=self.namespace.get(),
                                 mergeNamespacesOnClash=False, namespace=self.namespace.get(), returnNewNodes=True)
            imported_transform = cmds.ls(imported, transforms=True)

            if imported_transform:
                imported = [imported_transform[0]]
                if not cmds.ls(self.LIBRARY_GROUP):
                    cmds.group(empty=True, name=self.LIBRARY_GROUP)
                imported = cmds.parent(imported, self.LIBRARY_GROUP)

            for object in imported:
                try:
                    connections = cmds.listConnections(object + ".outColor")
                except ValueError:
                    pass
                else:
                    if not connections:
                        object_shd_group = cmds.sets(name='%sSG' % object, empty=True, renderable=True,
                                                     noSurfaceShader=True)
                        cmds.connectAttr('%s.outColor' % object, '%s.surfaceShader' % object_shd_group)
                        try:
                            cmds.connectAttr('%s.displacement' % object, '%s.displacementShader' % object_shd_group)
                        except RuntimeError:
                            pass

        elif isinstance(self._files, ImagesList):
            imported = [cmds.shadingNode('file', asTexture=True)]
            cmds.setAttr(imported[0] + '.fileTextureName', path, type='string')

        if imported:
            for object in imported:
                cmds.select(object)
                cmds.addAttr(longName=self.PATH_ATTR, dataType="string")
                cmds.addAttr(longName=self.CATEGORY_ATTR, dataType="string")
                cmds.setAttr("." + self.PATH_ATTR, path, type="string")
                cmds.setAttr("." + self.CATEGORY_ATTR, self._files.CATEGORY, type="string")

                try:
                    cmds.sets(object, addElement=self.LIBRARY_SET)
                except (ValueError, TypeError):
                    cmds.sets(name=self.LIBRARY_SET)

    def exists_in_current_scene(self):
        import maya.cmds as cmds
        namespace = self.namespace.get().split(':')[-1]
        try:
            cmds.select('%s:*' % namespace)
        except ValueError:
            return False
        imported = cmds.ls(selection=True)
        return len(imported) > 0

    def matching_maya_objects(self):
        import maya.cmds as cmds
        namespace = self.namespace.get().split(':')[-1]
        try:
            cmds.select('%s:*' % namespace)
        except ValueError:
            return []
        imported = cmds.ls(selection=True)
        return imported


class MayaLibraryView(LibraryView):
    _asset_task = flow.Parent(2)
    export_selection_geoms_into_library = flow.Child(ExportSelectionAsModelAction)
    export_selection_scene_into_library = flow.Child(ExportSelectionAsSceneAction)
    export_selection_lights_into_library = flow.Child(ExportSelectionAsLightAction)
    export_selection_shader_into_library = flow.Child(ExportSelectionAsShaderAction)
    import_file_into_library = flow.Child(ImportFileAction)
    show_all_imported = flow.Child(ShowAllImported)

    def __init__(self, parent, name):
        super(MayaLibraryView, self).__init__(parent, name)
        self.library = None

    def __del__(self):
        if self.library:
            self.library.root().remove_object_touched_handler(self.watch_library)

    @classmethod
    def file_type(cls):
        return MayaFile

    def get_library(self):
        if not self.library:
            parent = self._asset_task
            while parent:
                try:
                    self.library = parent.get_library()
                except AttributeError:
                    parent = parent._mng.parent
                else:
                    self.library.root().add_object_touched_handler(self.watch_library)
                    break
        return self.library

    def get_browser_categories(self):
        return self.get_library().get_browser_categories()

    def watch_library(self, object):
        if self.library.oid() == object.oid():
            self.touch()


class InitMayaSettings(flow.Action):
    ICON = 'settings'

    _task = flow.Parent(4)
    _maya_edit = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.utils import apply_maya_settings

        def messager(message):
            print(message)

        apply_maya_settings(self._task.get_maya_settings(), messager)


class OpenLibraryBrowserAction(flow.Action):
    ICON = 'supalib'

    _scene = flow.Parent(2)
    _context = flow.Parent()

    def __init__(self, parent, name):
        import uuid

        super(OpenLibraryBrowserAction, self).__init__(parent, name)
        self.target_id = str(uuid.uuid4())

    def needs_dialog(self):
        return False

    def run(self, button):
        from browser_view.view import BrowserView

        return self.get_result(
            goto=self._context.get_library().oid(),
            goto_target_type=BrowserView.view_type_name(),
            goto_target=self.target_id
        )


class MayaSupaSaveClientAction(SupaSaveClientAction):

    make_thumbnail = flow.BoolParam(False).ui(
        tooltip="Take an auto snapshot from viewport", icon="thumbnail"
    )

    def _save_before_publish(self):
        # NOTE: It is made by the MayaCheckAndPublish now
        # import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        # modifications = maya_utils.cmds.dgmodified() or []
        # if modifications and len(modifications) > 1:
        #     maya_utils.save_scene()
        return

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        if button == self.CANCEL:
            return

        publish_action = self._get_publish_action()
        try:
            publish_action.thumbnail.set("")
        except AttributeError:
            pass

        if self.make_thumbnail.get():
            scene_path = maya_utils.current_scene_path()
            thumbnail_file = os.path.join(
                os.path.dirname(scene_path),
                ".thumbnail", os.path.basename(scene_path)
            )
            thumbnail_file = maya_utils.take_snapshot(thumbnail_file)
            self._task.set_thumbnail(thumbnail_file)
            try:
                publish_action.thumbnail.set(thumbnail_file)
            except AttributeError:
                pass

        return super(MayaSupaSaveClientAction, self).run(button)


class SetStatusToWipAction(SmksAction):
    ICON = "safety_helmet"
    _context = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if button == self.CANCEL:
            return
        self._context.status.set(self.root().project().admin.task_statuses.work_in_progress.get().upper())


class SanityChecksAction(SmksAction):
    ICON = "report"
    _context = flow.Parent()
    _work = flow.Parent(2)
    _task = flow.Parent(4)

    def __init__(self, parent, name):
        super(SanityChecksAction, self).__init__(parent, name)
        self.maya_window = None
        self.to_check = None
        self.set_list = None
        self.sanity_ui = None

    def reset(self):
        self.set_list.delete_all_list()
        self.sanity_ui.reset()

    def check(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        with utils.not_undoable():
            self.sanity_ui.check()

    def result_per_status(self):
        """
        TODO: move this method into Sanity Checks classes
        :return: dict of sanity check results grouped by logging levels
        """
        from qtpy import QtCore

        result = dict({
            logging.NOTSET: [], logging.DEBUG: [], logging.INFO: [],
            logging.WARNING: [], logging.CRITICAL: []
        })
        for check_item, function_call in self.sanity_ui.checkbox_actor.items():
            name = check_item.text(0)
            if check_item.checkState(0) != QtCore.Qt.Checked or not check_item.return_log:
                status = logging.NOTSET
                log = ""
            else:
                log = check_item.return_log
                if check_item.return_log.startswith("Valid"):
                    status = logging.INFO
                elif check_item.return_log.startswith("Warning"):
                    status = logging.WARNING
                elif check_item.return_log.startswith("Blocking"):
                    status = logging.CRITICAL
                else:
                    status = logging.NOTSET
            if status != logging.NOTSET:
                result[status].append((name, log))
        return result

    def _update_flow_data(self):
        self._result = self.result_per_status()  # type: dict
        if not self._result:
            return
        self._result["timestamp"] = time.time()
        self._context.get_work().set_sanity_result(self._result)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui import find_main_window
        from smks_studio.flow.common.action import sanity_check_model as SCModel
        from smks_studio.flow.common.action import sanity_check_view as SCView

        sanity_checks = self._work.get_sanity_checks()

        self.maya_window = find_main_window()
        self.to_check = SCModel.filtered_check_list(sanity_checks)
        self.set_list = SCModel.SetList(self._work.mandatory_sets(),
                                        self._work.optional_sets(),
                                        self._work.root_group(),
                                        self._task.inputs.mapped_items(),
                                        self._work.get_task().name())

        self.sanity_ui = SCView.SanityUI(self.to_check, self.set_list, self.maya_window)

        # TODO: do refacto with sanity V2
        self.sanity_ui.check_all.clicked.connect(self.sanity_ui.check_all_lines)
        self.sanity_ui.uncheck_all.clicked.connect(self.sanity_ui.uncheck_all_lines)
        self.sanity_ui.run_checks.clicked.connect(self.check)
        self.sanity_ui.reset_checks.clicked.connect(self.reset)
        self.sanity_ui.check_ended.connect(self._update_flow_data)

        self.sanity_ui.refresh_log()
        self.sanity_ui.show()


class ShapeRenamer(SmksAction):
    ICON = "shaper"

    def get_buttons(self):
        self.message.set("You are about to rename some shapes")

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if button == self.CANCEL:
            return

        renamed_shapes = self.rename_shapes()

        maya_utils.cmds.select(d=True)

        if len(renamed_shapes) > 0:

            maya_utils.cmds.confirmDialog(
                title='Shapes Renamer',
                message="List of Renamed shapes : \n" + '\n'.join(renamed_shapes),
                button=['Ok'],
                defaultButton='Ok'
            )
        else:
            maya_utils.cmds.confirmDialog(
                title='Shapes Renamer',
                message="Nothing To rename",
                button=['Ok'],
                defaultButton='Ok'
            )

    @staticmethod
    def rename_shapes():
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        renamed_shapes = []
        maya_utils.cmds.select(hi=True)
        selection = maya_utils.cmds.ls(sl=True)

        if not selection:
            return []

        for sel in selection:
            if maya_utils.cmds.objExists(sel):
                if maya_utils.cmds.nodeType(sel) == "mesh":
                    print("{} is a Mesh".format(sel))
                    # if it's a mesh, detect parents for name
                    parents = maya_utils.cmds.listRelatives(sel, p=True, c=False)
                    if not parents:
                        continue

                    if (parents[0] + "Shape") != sel:
                        # name is different, rename it !
                        maya_utils.cmds.rename(sel, parents[0] + "Shape")
                        renamed_shapes.append(sel + "  ---->  " + parents[0] + "Shape")

                elif maya_utils.cmds.nodeType(sel) == 'transform':
                    print(sel + " is a Transform")
                    # if it's a Transform, detect shapes for renamed
                    children = maya_utils.cmds.listRelatives(sel, p=False, c=True, type="shape")
                    if not children:
                        continue
                    for i, shape in enumerate(children, 1):
                        if not maya_utils.cmds.nodeType(shape) == "mesh":
                            continue
                        name = sel + "ShapeOrig"
                        try:
                            intermediate = maya_utils.cmds.getAttr(
                                shape + '.intermediateObject'
                            )
                        except ValueError:
                            pass
                        else:
                            if not intermediate:
                                name = sel + "Shape"
                        maya_utils.cmds.rename(shape, name)
                        renamed_shapes.append(shape + "  ---->  " + name + "")

        return renamed_shapes
class AnimShaderMaker(SmksAction):

    def run(self, button):
        import sys
        script_path = r"T:\TOOLZ\SCRIPT\Maya\MAYA_2022\anim_shader_maker\script"
        sys.path.append(script_path)

        import anim_shader_maker_V03
        anim_shader_maker_V03.anim_shader_maker()


class SanityChecksShadingAction(SmksAction):
    ICON = "safety_helmet"
    _context = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.action import sanity_checks_shading as SCS

        SCS.sanity_checks_shading_V01()


class SanityChecksRigAction(SmksAction):
    ICON = "safety_helmet"
    _context = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.action import sanity_checks_rig as SCR

        SCR.sanity_checks_rig()


class SanityChecksFacialAction(SmksAction):
    ICON = "safety_helmet"
    _context = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.action import sanity_checks_facial as SCF

        SCF.sanity_checks_facial()


class SanityChecksModAction(SmksAction):
    _context = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.action import sanity_checks_modeling as SCM

        SCM.sanity_checks_modeling_V03()


class UpdateInputsAction(SmksAction):
    ICON = "update"
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    OK = "Update"
    DEFAULT_MESSAGE = "Import assets that are not in the scene"

    def needs_dialog(self):
        return True

    def run(self, button):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        import logging

        if button == self.CANCEL:
            return

        logger = logging.getLogger("kabaret.smks_studio.maya")
        asset_actor_inputs = {}
        inputs = self._task.inputs
        for ipt in inputs.mapped_items():
            if isinstance(ipt, AssetActorInput):
                asset_actor_inputs[ipt.name()] = ipt.actor.get_actor_type()
        self._work.pre_build_work()
        for ipt in inputs.mapped_items():
            if isinstance(ipt, AssetActorInput):
                actor_type = asset_actor_inputs.get(ipt.name())
                if not actor_type:
                    continue
                ipt.actor.set_actor_type(actor_type)

        self._work.update(only_missing=True)

        logger.info("Update Ended")


class ExportToPainterAction(SmksAction):
    """
    Convert the selection to fbx format and create a Substance Painter project with it.
    """

    ICON = "substance_painter"
    _context = flow.Parent()
    _work = flow.Parent(2)

    def __init__(self, parent, name):
        super().__init__(self, name)

        self.task = None
        self.asset = None
        self.texturing = None
        self.texture_work = None
        self.edit_action = None
        self.root_path = None
        self.export_path = None
        self.path_to_fbx = None
        self.painter_plugin_path = None

    @classmethod
    def get_object_selection(cls):
        import maya.cmds as cmds

        base_selection = set(cmds.ls(selection=True, long=True))
        intermediates = cmds.listRelatives(
            base_selection, allDescendents=True, shapes=True, path=True
        )
        intermediates = set(cmds.ls(intermediates, intermediateObjects=True))
        filter_intermediates = base_selection - intermediates

        if base_selection:
            obj_to_export = []
            obj_to_raise = []
            warning_message = None

            for node in filter_intermediates:
                transform_list = set()
                node_full_path = cmds.listRelatives(
                    node, allDescendents=True, type='mesh', fullPath=True
                    ) or []

                if not node_full_path:
                    item_shape = cmds.listRelatives(node, shapes=True, fullPath=True) or []
                    obj_to_raise.append(item_shape[0] if item_shape else node)

                for item in node_full_path:
                    transform = cmds.listRelatives(item, parent=True, fullPath=True)
                    transform_list.update(transform)

                for transform in list(transform_list):
                    shape = cmds.listRelatives(transform, shapes=True, fullPath=True)[0]
                    obj_to_export.append(shape)

            if not obj_to_export:
                # Stops the script and return a RuntimeError.
                cmds.error("No object of type 'mesh' found.\n"
                           "Please, select valid objects !")
            elif obj_to_raise:
                # Allow the script to continue and trigger a warning dialog.
                warning_message = "The following object{s} couldn't have been exported :\n\n" \
                                  "{obj_list}".format(
                                    s="" if len(obj_to_raise) < 2 else "s",
                                    obj_list=" - " + "\n - ".join(obj_to_raise))

                cmds.select(obj_to_export, replace=True)

            return base_selection, warning_message

        else:
            cmds.error("Nothing selected.\nPlease, select at least one object.")

    def export_selection_to_fbx(self):
        import maya.cmds as cmds
        import maya.mel as mel

        cmds.loadPlugin('fbxmaya.mll')
        mel.eval('FBXExport -f "{}" -s'.format(self.path_to_fbx))
        print("Object exported successfully at '{}' !".format(self.export_path))

    def generate_painter_project(self):
        import subprocess
        import time
        from ..dcc_scripts import substance_painter

        environ = os.environ.copy()
        environ["SMKS_TEXTURING_PATH"] = self.texture_work.file_path()
        environ["SUBSTANCE_PAINTER_PLUGINS_PATH"] = os.path.dirname(substance_painter.__file__)

        process = subprocess.Popen([
            self.edit_action, "--split-by-udim", "--mesh", self.path_to_fbx
        ], env=environ)
        print("Substance Painter project created successfully !")
        print("Opening project...")

        time.sleep(2)
        if process.poll() is not None:
            print("The program ended with code", process.poll())
        else:
            self.texture_work.file.do_publish("", True)

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.flow.burrow.project.asset.texturing import TexturingTask

        self.task = self._work.get_task()
        self.asset = self.task.get_asset()
        self.texturing = self.asset.get_task_of_type(TexturingTask, create=True)
        self.texture_work = self.texturing.get_default_work(create=True)
        self.edit_action = self.texture_work.edit._get_executable("")

        self.root_path = os.path.expanduser("~")
        self.export_path = "{root_path}/{asset_name}/{task_name}/".format(
            root_path=self.root_path,
            asset_name=self.asset.name(),
            task_name=self.task.name()
        )
        self.path_to_fbx = "{export_path}/{asset_name}_{task_name}.fbx".format(
            export_path=self.export_path,
            asset_name=self.asset.name(),
            task_name=self.task.name()
        )
        self.painter_plugin_path = "{}/Adobe/Adobe Substance 3D Painter/python/plugins/" \
                                   "save_painter_project.py".format(self.root_path)

        os.makedirs(self.export_path, exist_ok=True)

        base_selection, warning_message = self.get_object_selection()
        self.export_selection_to_fbx()
        # self.generate_painter_plugin()
        self.generate_painter_project()

        if warning_message:
            cmds.confirmDialog(title='Warning !', message=warning_message, button=['Ok'],
                               defaultButton='Ok', icon='warning')

        # Select back the originally selected items.
        cmds.select(base_selection, replace=True)


class MayaCheckAndPublish(SmksAction):

    ICON = "publish"
    VALIDATE_TEXT = "Publish"

    _context = flow.Parent()  # type: MayaContext

    def __init__(self, parent, name):
        super().__init__(parent, name)

        self._wait_message = None  # type: "None|QtWidgets.QMessageBox"
        self.sanity_ui = None  # type: "None|sanity_check_view.SanityUI"
        self._validate_btn = None  # type: "None|QtWidgets.QPushButton"
        self._force_btn = None  # type: "None|QtWidgets.QPushButton"
        self._result = dict()

    def _save_before_publish(self):
        from qtpy import QtCore

        import maya.utils
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils
        from smks_studio.utils.file import file_modification_date
        time.sleep(0.25)

        # modifications = maya_utils.cmds.dgmodified() or []
        # if modifications and len(modifications) > 1:
        maya_utils.save_scene()

        time.sleep(0.25)
        self._wait_message.close()
        self._wait_message.deleteLater()

        buttons = self._context.supa_save.get_buttons()
        if len(buttons) <= 1:  # error
            QtCore.QTimer.singleShot(500, self._run_publish)
            return

        current_sanity_result = self._context.get_work().get_sanity_result()
        current_scene_date = file_modification_date(maya_utils.current_scene_path())
        # if int(current_sanity_result.get("timestamp", 0)) + 5 >= current_scene_date\
        #         and not current_sanity_result.get(logging.CRITICAL):
        #     maya.utils.executeDeferred(self._run_publish)
        #     return

        QtCore.QTimer.singleShot(500, self.check_and_publish)

    def reset(self):
        self.sanity_ui.set_list.delete_all_list()
        self.sanity_ui.reset()

    def result_per_check(self):
        from qtpy import QtCore

        result = dict()
        for check_item, function_call in self.sanity_ui.checkbox_actor.items():
            name = check_item.text()
            if check_item.checkState(0) != QtCore.Qt.Checked:
                result[name] = (logging.NOTSET, "")
                continue

            if check_item.return_log.startswith("Valid"):
                status = logging.INFO
            elif check_item.return_log.startswith("Warning"):
                status = logging.WARNING
            elif check_item.return_log.startswith("Blocking"):
                status = logging.CRITICAL
            else:
                status = logging.DEBUG
            result[name] = (status, check_item.return_log)
        return result

    def result_per_status(self):
        """
        TODO: move this method into Sanity Checks classes
        :return: dict of sanity check results grouped by logging levels
        """
        from qtpy import QtCore

        result = dict({
            logging.NOTSET: [], logging.DEBUG: [], logging.INFO: [],
            logging.WARNING: [], logging.CRITICAL: []
        })
        for check_item, function_call in self.sanity_ui.checkbox_actor.items():
            name = check_item.text(0)
            if check_item.checkState(0) != QtCore.Qt.Checked or not check_item.return_log:
                status = logging.NOTSET
                log = ""
            else:
                log = check_item.return_log
                if check_item.return_log.startswith("Valid"):
                    status = logging.INFO
                elif check_item.return_log.startswith("Warning"):
                    status = logging.WARNING
                elif check_item.return_log.startswith("Blocking"):
                    status = logging.CRITICAL
                else:
                    status = logging.NOTSET
            if status != logging.NOTSET:
                result[status].append((name, log))
        return result

    def check(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        with utils.not_undoable():
            self.sanity_ui.check()

    def _set_validate_button_color(self, background, border="#000"):
        from qtpy import QtGui

        self._validate_btn.setStyleSheet(
            "QPushButton:!hover:!pressed {{ "
            "background-color: {}; "
            "border: 1px solid {};"
            "}}\n"
            "QPushButton:hover:!pressed {{ "
            "background-color: {}; "
            "}}"
            .format(
                background, border, QtGui.QColor(background).lighter(120).name()
            )
        )

    def _update_flow_data(self):
        self._result = self.result_per_status()  # type: dict
        if not self._result:
            return
        self._result["timestamp"] = time.time()
        self._context.get_work().set_sanity_result(self._result)

        self._update_validate_button()

    def _update_validate_button(self):
        self._validate_btn.setEnabled(False)
        self._validate_btn.setToolTip("Please run the sanity check first !")
        self._set_validate_button_color(GRAY_BUTTON_COLOR)
        self._validate_btn.setText(self.VALIDATE_TEXT)

        if not self._result:
            return

        if self._result.get(logging.CRITICAL):
            self._validate_btn.setEnabled(False)
            self._validate_btn.setToolTip("Cannot publish with errors !")
            self._validate_btn.setText(
                "{} ({} errors)".format(self.VALIDATE_TEXT, len(self._result.get(logging.CRITICAL)))
            )
            self._set_validate_button_color(GRAY_BUTTON_COLOR, RED_BUTTON_COLOR)
            self._force_btn.setVisible(True)
        elif self._result.get(logging.WARNING):
            self._validate_btn.setEnabled(True)
            self._validate_btn.setToolTip("The sanity reports some warnings !")
            self._validate_btn.setText(
                "{} ({} warnings)".format(self.VALIDATE_TEXT, len(self._result.get(logging.WARNING)))
            )
            self._set_validate_button_color(ORANGE_BUTTON_COLOR)
            self._force_btn.setVisible(False)
        elif self._result.get(logging.INFO):
            self._validate_btn.setEnabled(True)
            self._validate_btn.setToolTip("All good you can continue !")
            self._set_validate_button_color(GREEN_BUTTON_COLOR)
            self._force_btn.setVisible(False)

    def run_sanity_check(self):
        from qtpy import QtWidgets, QtGui, QtCore
        from smks_studio.flow.common.dcc_scripts.maya.gui import find_main_window
        from smks_studio.flow.common.action import sanity_check_model
        from smks_studio.flow.common.action import sanity_check_view
        from smks_studio.flow.common.action.sanity_check_view import UIColors

        from kabaret.app import resources

        work = self._context._work
        task = work.get_task()

        to_check = sanity_check_model.filtered_check_list(work.get_sanity_checks())
        set_list = sanity_check_model.SetList(
            work.mandatory_sets(),
            work.optional_sets(),
            work.root_group(),
            task.inputs.mapped_items(),
            work.get_task().name()
        )

        self._result = dict()
        self.sanity_ui = sanity_check_view.SanityUI(
            to_check, set_list, find_main_window()
        )

        self._validate_btn = QtWidgets.QPushButton(self.VALIDATE_TEXT)
        style = self._validate_btn.style()
        icon_size = int(style.pixelMetric(style.PM_LargeIconSize) / 1.5)
        self._validate_btn.setIcon(resources.get_icon(("icons.flow", self.get_ui_icon())))
        self._validate_btn.setIconSize(QtCore.QSize(icon_size, icon_size))
        self._validate_btn.setToolTip("Please run sanity check before publishing !")

        self._force_btn = QtWidgets.QPushButton("Force Publish")
        self._force_btn.setIcon(resources.get_icon(("icons.flow", "supa_kick")))
        self._force_btn.setStyleSheet(
            """
            QPushButton:!hover:!pressed {{
            border: 1px solid {};
            background-color: palette(button);
            color: {};
            font-weight: normal;
            }}""".format(LIGHT_ORANGE_BUTTON_COLOR, LIGHT_ORANGE_BUTTON_COLOR)
        )
        self._force_btn.setVisible(False)  # disable for now

        main_layout = self.sanity_ui.layout()
        main_widget = QtWidgets.QWidget(self.sanity_ui)
        main_widget.setLayout(main_layout)  # unparent main_layout

        new_layout = QtWidgets.QVBoxLayout(self.sanity_ui)
        new_layout.addWidget(main_widget)
        new_layout.addWidget(self._validate_btn)
        new_layout.addWidget(self._force_btn)
        self.sanity_ui.setLayout(new_layout)

        self.sanity_ui.check_all.clicked.connect(self.sanity_ui.check_all_lines)
        self.sanity_ui.uncheck_all.clicked.connect(self.sanity_ui.uncheck_all_lines)
        self.sanity_ui.run_checks.clicked.connect(self.check)
        self.sanity_ui.reset_checks.clicked.connect(self.reset)
        self._validate_btn.clicked.connect(self._run_publish)
        self._force_btn.clicked.connect(self._run_publish)

        self.sanity_ui.run_checks.setStyleSheet(
            "border: 2px solid {}; font-weight: bold;".format(GREEN_BUTTON_COLOR)
        )

        self.sanity_ui.check_ended.connect(self._update_flow_data)
        self.sanity_ui.check_ended.connect(self._update_validate_button)

        self.sanity_ui.refresh_log()
        size = self.sanity_ui.sizeHint()
        size.setHeight(
            size.height() + self._validate_btn.sizeHint().height()
            + self._force_btn.sizeHint().height()
        )
        self.sanity_ui.resize(size)
        self.sanity_ui.show()
        self._update_validate_button()

        self.sanity_ui.setStyleSheet(
            """
            QPushButton {{
                background-color: palette(button);
                border-radius: 5px;
                padding: 5px;
                border: 1px solid {border_color};
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
            }}
            """.format(
                border_color=UIColors.dark_gray,
                hover_color=UIColors.light_gray,
                pressed_color=UIColors.mid_gray
            )
        )
        QtCore.QTimer.singleShot(500, self.sanity_ui.check)

    def _run_publish(self):
        if self.sanity_ui:
            try:
                self.sanity_ui.close()
            except RuntimeError:  # ui deleted
                pass
            self.sanity_ui = None
        self.root().session().show_action_dialog(self._context.supa_save.oid())

    def check_and_publish(self):
        from qtpy import QtWidgets, QtCore, QtGui
        from smks_studio.flow.common.dcc_scripts.maya.gui import find_main_window
        from smks_studio.utils.color import (
            GREEN_BUTTON_COLOR, GRAY_BUTTON_COLOR, ORANGE_BUTTON_COLOR
        )
        time.sleep(0.5)

        work = self._context._work
        sanity_checks = work.get_sanity_checks()
        if not sanity_checks:
            return self._run_publish()

        # run sanity check in all cases, see old commits to get confirm dialog

        self.run_sanity_check()

    def run(self, button):
        import maya.utils
        from qtpy import QtWidgets, QtCore
        from smks_studio.flow.common.dcc_scripts.maya.gui import find_main_window

        self._wait_message = QtWidgets.QMessageBox(
            QtWidgets.QMessageBox.Information, "Save Before Publish",
            "Saving before publishing...",
            QtWidgets.QMessageBox.Ok, find_main_window()
        )
        self._wait_message.button(QtWidgets.QMessageBox.Ok).hide()
        self._wait_message.show()

        QtCore.QTimer.singleShot(200, self._save_before_publish)


class MayaContext(SmksObject):
    _work = flow.Parent()

    ICON = 'maya_tools'
    PARTIAL_LOAD = True

    _parent = flow.Parent()  # type: Task|Work
    status = SmksRelative().ui(hidden=True)
    # init_settings = flow.Child(InitMayaSettings)
    library = flow.Child(MayaLibraryView).ui(hidden=True)
    # open_library = flow.Child(OpenLibraryBrowserAction)

    with flow.group("Publish"):
        sanity_checks = flow.Child(SanityChecksAction)
        check_supa_save = flow.Child(MayaCheckAndPublish).ui(label="Supa Save")
        supa_save = flow.Child(MayaSupaSaveClientAction).ui(hidden=True)  # type: SmksAction

    def get_child_relative_oid(self, relation):
        if relation is MayaContext.status:
            task = self.get_task()
            return task.status.oid() if task else None

    def get_main_window(self):
        try:
            return self.root().session().main_window_manager.main_window
        except AttributeError as e:
            import logging
            logging.getLogger('kabaret.smks_studio.maya').warning("Cannot find MainWindow: %r", e)
        return None

    def get_edited_object(self):
        try:
            return self._parent.scene
        except AttributeError:
            return self._parent

    def get_library(self):
        return self.library

    def sanity_check(self):
        """
        :return: a boolean which indicate if the scene can be published or not and a
        message explaining why
        """
        return True, "No Sanity Check"

    def on_maya_save(self):
        """
        Called before maya save
        """
        import maya.cmds as cmds

        # clean the scene from useless plugin
        for plugin in (cmds.unknownPlugin(q=True, l=True) or []):
            print(plugin, cmds.unknownPlugin(plugin, q=True, nodeTypes=True))
            cmds.unknownPlugin(plugin, remove=True)

        for object in cmds.ls(type="unknown"):
            print("Unknown Object", object, cmds.unknownNode(object, q=True, plugin=True))

        try:
            self._parent.on_maya_save()
        except AttributeError:
            pass

    def on_maya_load(self):
        """
        Called after maya is opened
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        work = self.get_work()

        current_scene = maya_utils.current_scene_name()
        if not current_scene or current_scene.endswith("untitled.ma"):
            try:
                file_path = work.file_path()
            except AttributeError:
                file_path = work.path()

            if self.__class__.PARTIAL_LOAD:
                maya_utils.open_scene(file_path, loadReferenceDepth="topOnly")
            else:
                maya_utils.open_scene(file_path)

        try:
            self._parent.on_maya_load()
        except AttributeError:
            pass

    def get_task(self):
        """
        Return the working task if available
        :rtype: smks_studio.flow.common.task.Task|None
        """
        try:
            return self._work.get_task()
        except AttributeError:
            return None

    def get_work(self):
        return self._work


class MayaWorkContext(MayaContext):

    with flow.group("Inputs"):
        update_inputs = flow.Child(UpdateInputsAction)


class AddToSelectionSetAction(SmksAction):
    ICON = 'selection_set_add'
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_selection_set_name():
            _do_add_selection_to_set(self.get_selection_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_selection_set_name(self):
        raise NotImplementedError()


class AddToRenderActorAction(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_render_actor_set_name()


class AddToBifrostOutputAction(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_bifrost_actor_set_name()


class AddToModOutputAction(AddToSelectionSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_mod_output_set_name()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        super().run(button)
        try:
            utils.cmds.addAttr(
                self.get_selection_set_name(), ln="smooth", at="long",
                min=1, max=4, dv=1, k=1
            )
        except RuntimeError:
            # Attribute already exists
            pass


class AddSubstanceOutputAction(AddToSelectionSetAction):
    ICON = "substance"
    _set_name = None

    def get_selection_set_name(self):
        return self._set_name

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._set_name = self.find_available_set_name("output_", 1)
        super().run(button)
        try:
            utils.cmds.addAttr(
                self.get_selection_set_name(), ln="smooth", at="long",
                min=1, max=4, dv=1, k=1
            )
        except RuntimeError:
            # Attribute already exists
            pass

    def find_available_set_name(self, prefix, start_index):
        from smks_studio.flow.burrow.project.asset.mod import MayaSubstanceFBX
        from smks_studio.flow.common.dcc_scripts.maya import utils
        index = start_index
        set_name = "{}{}{}".format(prefix, start_index, MayaSubstanceFBX.SET_SUFFIX)
        if utils.cmds.objExists(set_name):
            index += 1
            return self.find_available_set_name(prefix, index)
        else:
            return set_name


class RemoveFromSetAction(SmksAction):
    ICON = 'selection_set_remove'

    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_selection_set_name():
            _do_remove_selection_from_set(self.get_selection_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_selection_set_name(self):
        raise NotImplementedError()


class AddToBakeOutputAction(AddToSelectionSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_bake_output_set_name()


class AddToBKSNAction(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_bksn_set_name()


class AddToPosingOutputAction(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_posing_output_set_name()


class AddToAdditionalOutputAction(AddToSelectionSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_additional_output_set_name()


class AddToAdditionalAnimOutputAction(AddToSelectionSetAction):
    def get_selection_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import AdditionalAnimOutput
        return AdditionalAnimOutput.SET_NAME


class AddToGPUControllerOutputAction(AddToSelectionSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_gpu_controller_set_name()


class RemoveFromGPUControllerOutputAction(AddToSelectionSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_gpu_controller_set_name()


class RemoveFromAdditionalAnimOutputAction(RemoveFromSetAction):

    def get_selection_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import AdditionalAnimOutput
        return AdditionalAnimOutput.SET_NAME


class RemoveFromRenderActorAction(RemoveFromSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_render_actor_set_name()


class RemoveFromBifrostOutputAction(RemoveFromSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_bifrost_actor_set_name()


class RemoveFromBakeOutputAction(RemoveFromSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_bake_output_set_name()


class RemoveFromBKSNAction(RemoveFromSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_bksn_set_name()


class RemoveFromModOutputAction(RemoveFromSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_mod_output_set_name()


class RemoveFromSmoothedModOutput(RemoveFromSetAction):
    def get_selection_set_name(self):
        return self._scene.asset.get_substance_output_set_name()


class RemoveFromAdditionalOutput(RemoveFromSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_additional_output_set_name()


class RemoveFromPosingOutputAction(RemoveFromSetAction):

    def get_selection_set_name(self):
        return self._scene.asset.get_posing_output_set_name()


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


class AddVRAYSelectionSet(flow.Action):
    _scene = flow.Parent(2)

    selection_tag = flow.Param("noSmooth")
    CANCEL, OK = "Cancel", "Apply"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Tag the current selection for Vray/Vrak\n"
                         "Example:\nselection tag='noSmooth' ->"
                         "\n\tSelection Set 'vray_sel_noSmooth' ->"
                         "\n\t\tVray attr 'noSmooth=sel'")
        return [self.CANCEL, self.OK]

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.utils import add_selection_to_set
        from smks_studio.flow.common.dcc_scripts.maya.shading import VRAY_SELECTION_SET_PREFIX

        if button is self.CANCEL:
            return
        add_selection_to_set("%s%s" % (VRAY_SELECTION_SET_PREFIX, self.selection_tag.get()))


# class OpenLibraryBrowserAction(flow.Action):
#
#     _scene = flow.Parent(2)
#     _context = flow.Parent()
#
#     def needs_dialog(self):
#         return False
#
#     def run(self, button):
#         from qtpy import QtCore
#
#         from browser_view.view import BrowserView
#
#         view = BrowserView(self.root().session(), oid=self._context.oid())
#         view.setAttribute(QtCore.Qt.WA_DeleteOnClose)
#         view.show()
#         view.on_show()


class ExportToAssetMod(flow.Action):
    _task = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Export !'

    def allow_context(self, context):
        try:
            import maya.cmds
        except ImportError:
            return False
        return self._task.is_workcase()

    def get_buttons(self):
        try:
            destination = self._task.get_case_asset()
        except Exception:
            destination = None
        if destination:
            destination = destination.mod.scene.path()
            ok, why = utils.can_write(destination, True, lambda x: None)
            if ok:
                self.message.set("You are about to export the current scene into %r" % destination)
                return [self.CANCEL, self.OK]
            self.message.set('Cannot save %s: %s' % (destination, why))
        else:
            self.message.set("Cannot find corresponding asset !")
        return [self.CANCEL]

    def run(self, button):
        import tempfile
        import os
        import logging

        import maya.cmds as cmds
        import smks_studio.flow.common.dcc_scripts.maya.utils as maya_module

        if button == self.CANCEL:
            return
        current_scene = cmds.file(q=True, sn=True)
        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name

        asset = self._task.get_case_asset()
        destination = asset.mod.scene.path()

        cmds.file(rename=tmp_file)
        cmds.file(save=True)

        parents = []
        bksn_content = []
        to_remove = set()
        for reference in cmds.ls(type='reference'):
            try:
                nodes = cmds.referenceQuery(reference, nodes=True)
            except RuntimeError:
                continue
            nodes = cmds.ls(nodes, long=True)
            sets = cmds.ls(nodes, type='objectSet') or []
            for object_set in sets:
                if not cmds.sets(object_set, q=True, renderable=True):
                    content = cmds.sets(object_set, q=True, nodesOnly=True) or []
                    bksn_content += cmds.ls(content, visible=True) or []
            parents.append(nodes[0])

        cmds.select(cmds.ls(visible=True))
        cmds.file(destination, exportSelected=True, constructionHistory=False, constraints=False, force=True,
                  type='mayaAscii')
        cmds.file(destination, ignoreVersion=False, open=True, options="v=0;", force=True, type="mayaAscii")

        to_select = []
        for object in bksn_content:
            if cmds.ls(object):
                to_select.append(object)
            else:
                logging.getLogger('kabaret.organ.maya').debug(" Cannot find %r !" % object)
        cmds.select(to_select)
        maya_module.add_selection_to_set(asset.asset_config.bksn_set_name.get(), lambda x: None)

        exported = []
        for obj in parents:
            parent = cmds.listRelatives(obj, parent=True, fullPath=True)
            if parent:
                obj = cmds.parent(obj, world=True)
                exported += obj
                to_remove.add(parent[0])

        asset_group = cmds.group(n='asset_group', empty=True)
        exported = cmds.parent(exported, asset_group)

        for obj in (exported + cmds.listRelatives(exported, allDescendents=True)):
            try:
                namespace = cmds.ls(obj, showNamespace=True)[1]
            except IndexError:
                continue
            if namespace:
                try:
                    cmds.rename(obj, obj.rsplit(':', 1)[-1])
                except RuntimeError:  # Read-Only
                    pass

        for obj in to_remove:
            if not cmds.ls(obj):
                continue
            parents = [obj]
            while cmds.listRelatives(parents[-1], parent=True):
                parents = parents + cmds.listRelatives(parents[-1], parent=True, fullPath=True)
            for parent in parents:
                try:
                    cmds.delete(parent)
                except (ValueError, RuntimeError):
                    pass
        cmds.file(save=True)
        asset.mod.scene.maya_edit.run('')

        cmds.file(tmp_file, open=True, options="v=0;", force=True, type="mayaAscii")
        cmds.file(rename=current_scene)

        os.remove(tmp_file)


class ExportVRayAttributesToAsset(flow.Action):
    _task = flow.Parent(2)

    to_mod = flow.Param(True).ui(editor="bool")
    to_setup = flow.Param(True).ui(editor="bool")

    open_scene_after_export = flow.Param(False).ui(editor="bool")
    publish_n_validate_after_export = flow.Param(False).ui(editor="bool", label="Publish & Validate After")

    CANCEL, OK = 'Cancel', 'Export !'

    def allow_context(self, context):
        try:
            import maya.cmds
        except ImportError:
            return False
        return self._task.is_workcase()

    def destinations(self):
        destinations = []
        destination = self._task.get_case_asset()
        if self.to_mod.get():
            destinations.append(destination.mod.scene)
        if self.to_setup.get():
            destinations.append(destination.setup.scene)
        return destinations

    def get_buttons(self):
        try:
            self.destinations()
        except Exception:
            self.message.set("Cannot find corresponding asset !")
        else:
            self.message.set("You are about to export VRay attributes to %s" % self._task.get_case_asset().name())
            return [self.CANCEL, self.OK]
        return [self.CANCEL]

    @staticmethod
    def get_vray_attributes():
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        user_attributes = dict()

        for node in maya.cmds.ls(transforms=True, geometry=True):
            try:
                usr_attr = maya.cmds.getAttr(node + '.vrayUserAttributes')
                if usr_attr:
                    user_attributes[node.rsplit(':', 1)[-1]] = usr_attr
            except ValueError:
                pass
        return user_attributes

    @classmethod
    def set_vray_attribute(cls, maya_ids, vray_attribute):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        for maya_id in maya_ids:
            try:
                maya.cmds.vray('addAttributesFromGroup', maya_id, "vray_user_attributes", 1)
            except AttributeError:
                if not maya.cmds.attributeQuery('vrayUserAttributes', node=maya_id, exists=True):
                    maya.cmds.addAttr(maya_id, ln='vrayUserAttributes', dt="string")
            maya.cmds.setAttr(maya_id + '.vrayUserAttributes', vray_attribute, type='string')

    def run(self, button):
        import tempfile
        import os

        import maya.cmds as cmds

        if button == self.CANCEL:
            return

        destinations = self.destinations()
        if not destinations:
            self.message.set("Please choose at least one destination !")
            return self.get_result(close=False)

        vray_attributes = self.get_vray_attributes()

        if not vray_attributes:
            self.message.set("No VRay attributes found !")
            return self.get_result(close=False)

        current_scene = cmds.file(q=True, sn=True)

        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name

        cmds.file(rename=tmp_file)
        cmds.file(save=True)

        message = []
        for destination in destinations:
            dest_path = destination.path()
            ok, why = utils.can_write(dest_path, True, lambda x: None)
            if not ok:
                message.append("<font color='orange'>Cannot save %s: %s</font>" % (dest_path, why))
                continue
            cmds.file(dest_path, open=True, options="v=0;", force=True, type="mayaAscii")

            for object, attribute in vray_attributes.items():
                found_object = cmds.ls(object)
                if not found_object:
                    continue
                self.set_vray_attribute(found_object, attribute)

            cmds.file(save=True)
            message.append("<font color='green'>Export of %s succeed</font>" % dest_path)
            if self.publish_n_validate_after_export.get():
                why, ok = utils.publish_file(dest_path, "Publish After updating VRay attributes", False, lambda x: None)
                if not ok:
                    message.append("<font color='orange'>Cannot Publish %s: %s</font>" % (dest_path, why))
                else:
                    rvs = utils.get_rvs(dest_path, lambda x: None)
                    rvs.validate_version('HEAD')
                    message.append("<font color='green'>%s Published !</font>" % dest_path)
            if self.open_scene_after_export.get():
                destination.maya_edit.run('')

        cmds.file(tmp_file, open=True, options="v=0;", force=True, type="mayaAscii")
        cmds.file(rename=current_scene)

        os.remove(tmp_file)

        self.message.set('<br/>\n'.join(message))
        return self.get_result(close=False)


class UseCurrentSceneAsWorkAction(flow.Action):
    ICON = "reset"
    CANCEL, OK = "No Don't Do That !", "Yes I Want !"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to bring this version as current <b>WORK</b>.<br/>\n"
                         "Want you continue ?")
        return self.CANCEL, self.OK

    def get_work_scene(self):
        raise NotImplementedError()

    def run(self, button):
        if button == self.CANCEL:
            return

        import maya.cmds as cmds
        scene = self.get_work_scene()
        cmds.file(rename=scene.path())
        cmds.file(save=True)
        return self.get_result(goto=scene._mng.parent.get_context_node().oid())


class PlayBlastPlaySeqAction(PDPlayer):

    def _get_edited_path(self, button):
        return button


class PlayBlastPlayMovAction(QuickTime):

    def _get_edited_path(self, button):
        return button


class CreateAdditionalAnimOutputAction(flow.Action):
    ICON = 'selection_set'

    def get_buttons(self):
        self.message.set("This will create the additional_anim_output selection set if needed.")
        return ['Go']

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        rigging_anim.create_additional_anim_output()


class ShowPlayBlastManager(flow.Action):
    ICON = "supa_prod"

    _anim = flow.Parent(2)

    montage_range = flow.Computed()
    _play_sequence = flow.Child(PlayBlastPlaySeqAction)
    _play_mov = flow.Child(PlayBlastPlayMovAction)

    def compute_child_value(self, child_value):
        if child_value == self.montage_range:
            self.montage_range.set(self._anim.get_montage().get_scene_range())
        else:
            super(ShowPlayBlastManager, self).compute_child_value(child_value)

    def get_publish_blast_action(self):
        return self._anim.blast._publish_blast

    def needs_dialog(self):
        return False

    def get_scene(self):
        return self._anim.scene

    def get_cameras(self):
        return self._anim.get_casting().get_blast_camera_names()

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.utils.file import get_app_data_folder
        from smks_studio.flow.common.dcc_scripts.playblast.gui.main_panel import PlayBlastPanel
        from ..dcc_scripts.maya.playblast.playblast_manager import MayaBlastManager
        from smks_studio.flow.common.dcc_scripts.maya import utils

        self.message.set(
            "<font colot='yellow'>This function is not yet implemented.\nContact support if needed.</font>")
        scene_path = self.get_scene().path()
        scene_dir, base = os.path.split(scene_path)

        user_disk = os.path.splitdrive(get_app_data_folder())[0] + os.sep
        blast_path = scene_dir.replace(os.path.dirname(self.root().project().path()), "LOCAL_STORE_P")

        local_path = os.path.join(user_disk, blast_path, str(base.split('.', 1)[0]))

        default_camera = ""
        cameras = self.get_cameras()
        if cameras:
            for camera in cameras:
                maya_cams = cmds.ls(camera)
                maya_cam = cmds.ls(maya_cams, cameras=True)
                if maya_cam:
                    default_camera = cmds.listRelatives(maya_cam[0], parent=True)[0]
                    break
                maya_cam = cmds.ls(cmds.listRelatives(maya_cams, shapes=True), cameras=True)
                if maya_cam:
                    default_camera = maya_cams[0]
                    break

        playblast_gui = PlayBlastPanel(utils.get_main_window(),
                                       MayaBlastManager,
                                       self.root().session(),
                                       self._anim.oid(),
                                       self.montage_range,
                                       self._play_sequence,
                                       self._play_mov,
                                       self.get_publish_blast_action(),
                                       default_camera,
                                       local_path,
                                       scene_path
                                       )

        playblast_gui.show()


class CreateTexturePreviewAction(SmksAction):
    """
    #-----------------------------------------------------------------------
    Updates:
        V01 - only working for animation scene
        V02 - detect the type of task scene
    #-----------------------------------------------------------------------
    """
    work = flow.Parent(2)
    ICON = "image"

    def run(self, button):
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.asset.rig import RigTask
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask

        task = self.work.get_task()
        count = 0

        if type(task) is AnimTask:
            # Detect all ref
            list_references = maya_utils.cmds.ls(type="reference")
            for reference in list_references:
                if "RN" not in reference:
                    continue
                try:
                    ref_filename = maya_utils.cmds.referenceQuery(reference, filename=True)
                except Exception:
                    continue
                if ref_filename is not None:
                    if "_CH_" not in ref_filename:
                        continue
                    list_reference_nodes = maya_utils.cmds.referenceQuery(reference, nodes=True)
                    for ref_node in list_reference_nodes:
                        try:
                            if maya_utils.cmds.nodeType(ref_node) == "file":
                                maya_utils.cmds.setAttr(ref_node + ".uvTileProxyQuality", 1)
                                maya_utils.cmds.ogs(regenerateUVTilePreview=ref_node)
                                count += 1
                        except Exception:
                            pass

        elif type(task) is RigTask or type(task) is MayaShadingTask:
            list_files = maya_utils.cmds.ls(type="file")
            for file in list_files:
                maya_utils.cmds.setAttr(file + ".uvTileProxyQuality", 1)
                maya_utils.cmds.ogs(regenerateUVTilePreview=file)
                count += 1

        maya_utils.cmds.DisplayShadedAndTextured()
        logging.getLogger("kabaret.smks_studio").info("{}: {} Textures Reloaded !".format(task, count))
