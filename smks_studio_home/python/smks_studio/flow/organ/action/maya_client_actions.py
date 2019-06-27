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

    return publish_action.run('Publish')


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
    def get_shaders_from_objects(cls, maya_objects):
        import maya.cmds as cmds

        shaders = (cmds.ls(maya_objects, materials=True) or [])
        for shape in maya_objects:
            shading = cmds.listConnections(shape, type='shadingEngine')
            if shading:
                connections = cmds.ls(cmds.listConnections(shading, d=False, s=True), materials=True)
                if connections:
                    shaders += connections
        return shaders

    @classmethod
    def ls(cls, filter, **kwargs):
        import maya.cmds as cmds

        objects = cmds.ls(filter, showNamespace=True, **kwargs)
        if not objects:
            return [], []
        result = []
        relativeNamespace = objects[1]
        for i in range(0, len(objects), 2):
            result.append(objects[i])
            if objects[i+1] in relativeNamespace:
                relativeNamespace = objects[i+1]
            else:
                relativeNamespace = ''
        return result, relativeNamespace

    @classmethod
    def dependencies_of(cls, objects):
        import maya.cmds as cmds

        dependencies = []
        for obj in objects:
            stack = [obj]
            while stack:
                current = stack.pop(0)
                connections = cmds.listConnections(current, d=False, s=True)
                if connections:
                    dependencies += connections
                    stack += connections
        return dependencies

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
    def validate_import(cls, data):
        import maya.cmds as cmds

        selected = cmds.ls(selection=True)
        if not selected:
            return False, 'Please select something'
        return True, ''

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.supalib.browser.file_dialog import ImportDialog

        main_window = self._context.get_main_window()
        dialog = ImportDialog(self._library, main_window, self.validate_import)
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_import(_dialog))
        self.configure_dialog(dialog)

    def configure_dialog(self, dialog):
        import maya.cmds as cmds

        dialog.file_edit.setEnabled(False)
        dialog.file_browse_btn.setEnabled(False)
        dialog.file_edit.setText(cmds.file(q=True, sn=True))
        dialog.fill_data()
        dialog.show()
        info = cmds.fileInfo(query=True)
        editor = None
        for i, item in enumerate(info):
            if item == 'version':
                editor = 'Maya ' + info[i+1]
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

        current_selection = cmds.ls(selection=True)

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

    def export(self, destination_folder, destination_name, maya_objects):
        raise NotImplementedError()


class ImportSelectionAsModelAction(ImportSelectionAction):

    ICON = 'import_model_into_lib'

    def category(self):
        return ModelsList.CATEGORY

    def export(self, destination_folder, destination_name, maya_objects):
        import os

        import maya.cmds as cmds

        maya_objects = maya_objects + (cmds.listRelatives(maya_objects) or [])
        objects, relativeNamespace = self.ls(maya_objects, shapes=True, geometry=True, transforms=True)
        relativeNamespace = ':' + relativeNamespace

        if not objects:
            raise RuntimeError("Cannot export %r", maya_objects)

        shaders = self.get_shaders_from_objects(maya_objects)

        dependencies = self.dependencies_of(shaders)
        to_export = objects + shaders + dependencies

        files_dependencies = [dependency for dependency in dependencies if 'file' in cmds.nodeType(dependency).lower()]

        if files_dependencies:
            dep_folder = os.path.join(destination_folder, destination_name + '.dependencies')
            self.export_dependencies(dep_folder, files_dependencies)

        if not destination_name.endswith('.ma'):
            destination_name = destination_name + '.ma'
        destination_file = os.path.join(destination_folder, destination_name)

        cmds.select(to_export)
        result = cmds.file(destination_file, force=True, exportSelected=True,
                           relativeNamespace=relativeNamespace, shader=True, constraints=False,
                           constructionHistory=False, type="mayaAscii")

        if files_dependencies:
            cmds.undo()
        return result, to_export

    @classmethod
    def validate_import(cls, data):
        import maya.cmds as cmds

        selected = cmds.ls(selection=True)
        if not selected:
            return False, 'Please select something'

        selected = selected + (cmds.listRelatives(selected, children=True) or [])
        selected = cmds.ls(selected, geometry=True)
        if not selected:
            return False, 'Please select something'
        print selected
        return True, ''

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ImportSelectionAsModelAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Set From Maya View', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_playblast(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)

    def set_thumbnail_from_playblast(self, dialog):
        import tempfile
        import shutil
        import os
        import maya.cmds as cmds

        from smks_studio.flow.organ.organ_procs.assets.maya import playblast_manager

        frame = cmds.currentTime(q=True)
        tmp_thumb_folder = tempfile.mkdtemp()
        manager = playblast_manager.PlayBlastManager(None, None, None, None, None, None, '',
                                                     tmp_thumb_folder, cmds.file(sn=True, q=True))

        selected = cmds.ls(selection=True)
        hidden = cmds.ls(visible=True, geometry=True)
        cmds.hide(hidden)
        cmds.showHidden(selected)
        blast = manager.blast(type=playblast_manager.SEQ, camera='', sound=None, start=frame, end=frame,
                              width=512, height=512,
                              scale=1, bg_color=None, supa_distord_compatible=False,
                              display_types='', display_options=[], hud_options=None)
        cmds.showHidden(hidden)
        cmds.select(selected)
        dialog.file_form.set_thumbnail(os.path.join(blast.seq_path(), os.listdir(blast.seq_path())[0]))
        cmds.currentTime(frame)
        shutil.rmtree(tmp_thumb_folder)


class ImportSelectionAsShaderAction(ImportSelectionAction):

    ICON = 'import_shader_into_lib'

    def category(self):
        return ShadersList.CATEGORY

    def export(self, destination_folder, destination_name, maya_objects):
        import os

        import maya.cmds as cmds

        maya_objects = maya_objects + (cmds.listRelatives(maya_objects) or [])
        objects, relativeNamespace = self.ls(maya_objects, shapes=True, geometry=True, materials=True)
        relativeNamespace = ':' + relativeNamespace

        if not objects:
            raise RuntimeError("Cannot export %r", maya_objects)

        shaders = self.get_shaders_from_objects(maya_objects)
        if not shaders:
            raise RuntimeError("Cannot find any shaders !")

        dependencies = self.dependencies_of(shaders)
        to_export = shaders + dependencies

        files_dependencies = [dependency for dependency in dependencies if 'file' in cmds.nodeType(dependency).lower()]

        if files_dependencies:
            dep_folder = os.path.join(destination_folder, destination_name + '.dependencies')
            self.export_dependencies(dep_folder, files_dependencies)

        if not destination_name.endswith('.ma'):
            destination_name = destination_name + '.ma'
        destination_file = os.path.join(destination_folder, destination_name)

        cmds.select(to_export)
        result = cmds.file(destination_file, force=True, exportSelected=True,
                           relativeNamespace=relativeNamespace, shader=True, constraints=False,
                           constructionHistory=False, type="mayaAscii")

        if files_dependencies:
            cmds.undo()
        return result, to_export

    def configure_dialog(self, dialog):
        from smks_studio.flow.supalib.browser.file_dialog import QtWidgets

        super(ImportSelectionAsShaderAction, self).configure_dialog(dialog)
        thumbnail_action = QtWidgets.QAction('Render Template Thumbnail', dialog.file_form.thumbnail_label)
        thumbnail_action.triggered.connect(lambda _dialog=dialog: self.set_thumbnail_from_rendering(_dialog))
        dialog.file_form.thumbnail_label.addAction(thumbnail_action)

    def watch_process(self, process):
        import time
        import sys
        while process.poll() is None:
            line = process.stdout.readline()
            while line:
                sys.stdout.write(line)
                line = process.stdout.readline()
            time.sleep(0.3)

    @classmethod
    def validate_import(cls, data):
        import maya.cmds as cmds

        selected = cmds.ls(selection=True)
        if not selected:
            return False, 'Please select something'

        selected = selected + (cmds.listRelatives(selected, children=True) or [])
        selected = cmds.ls(selected, shapes=True, geometry=True, materials=True)
        if not selected:
            return False, 'Please select something'
        return True, ''

    def create_template_scene(self, shaders):
        import maya.cmds as cmds

        sphere = cmds.polySphere(sx=15, sy=15, r=5)[0]
        cmds.setAttr(sphere+".translateY", 10)
        sphere_shape = cmds.listRelatives(sphere, shapes=True)[0]
        shdSG = cmds.sets(name='%sSG' % sphere_shape, empty=True, renderable=True, noSurfaceShader=True)
        cmds.connectAttr('%s.outColor' % shaders[-1], '%s.surfaceShader' % shdSG)
        cmds.sets(sphere_shape, e=True, forceElement=shdSG)

        plane = cmds.polyPlane(width=60, height=60, sx=15, sy=15)[0]
        plane_shape = cmds.listRelatives(plane, shapes=True)[0]
        shdSG = cmds.sets(name='%sSG' % plane_shape, empty=True, renderable=True, noSurfaceShader=True)

        plane_file = cmds.shadingNode('file', name=plane + '_file', asTexture=True)
        pattern_shader = cmds.createNode('VRayMtl')

        cmds.setAttr(plane_file + '.fileTextureName', r"L:\IMAGESBANK\Mire\hv10_mire.jpg", type='string')
        cmds.setAttr(plane_file + '.filterType', 0)

        cmds.connectAttr(plane_file + '.outColor', pattern_shader + '.color')
        cmds.connectAttr('%s.outColor' % pattern_shader, '%s.surfaceShader' % shdSG)

        # cmds.setAttr(pattern_shader + ".illumColor", 0.1, 0.1, 0.1, type="double3")

        cmds.sets(plane_shape, e=True, forceElement=shdSG)

        light = cmds.directionalLight(rotation=(-90, 15, 50), intensity=1, decayRate=1)
        return [sphere_shape, plane_shape, sphere, shdSG, light]

    def create_template_camera(self, targets):
        import maya.cmds as cmds

        cameras = cmds.camera()
        camera = cameras[0]
        box = cmds.exactWorldBoundingBox(targets)
        if not box:
            raise RuntimeError("Cannot find any object in the scene !")
        cmds.setAttr("%s.translateX" % camera, box[0] * 0.75)
        cmds.setAttr("%s.translateY" % camera, box[4] * 1.5)
        cmds.setAttr("%s.translateZ" % camera, box[2] * 0.75)
        cmds.viewLookAt(camera, pos=((box[0] + box[3]) * 0.5, 1 + (box[1] + box[4]) * 0.5, (box[2] + box[5]) * 0.5))
        panels = cmds.getPanel(visiblePanels=True)
        for model_panel in cmds.getPanel(type='modelPanel'):
            if model_panel in panels:
                panel = model_panel
                break
        cmds.modelPanel(panel, edit=True, camera=camera)
        return cameras

    def create_template_sky(self):
        import maya.cmds as cmds

        dome_light = cmds.shadingNode('VRayLightDomeShape', asLight=True)
        cmds.setAttr(dome_light + '.invisible', 0)
        cmds.setAttr(dome_light + '.domeSpherical', 1)
        cmds.setAttr(dome_light + '.locatorScale', 3)
        cmds.setAttr(dome_light + ".texResolution", 1024)

        dome_file = cmds.shadingNode('file', name=dome_light + '_file', asTexture=True)
        dome_texture = cmds.shadingNode('VRayPlaceEnvTex', name='vrayPlaceEnvTex', asUtility=True)

        # connect the selected image to the file node. Set filter type.
        cmds.setAttr(dome_file + '.fileTextureName',
                     r"L:\IMAGESBANK\ENV_HDRI\sIBL_collection\Sierra_Madre_B\Sierra_Madre_B_HiRes_TMap.jpg", type='string')
        cmds.setAttr(dome_file + '.filterType', 0)

        # set environment texture to sphereical
        cmds.setAttr(dome_texture + '.mappingType', 2)

        # connect VRayPlaceEnvTex node
        cmds.connectAttr(dome_texture + '.outUV', dome_file + '.uvCoord')
        cmds.connectAttr(dome_light + '.worldMatrix[0]', dome_texture + '.transform')

        # Turn on rect tex
        cmds.setAttr(dome_light + '.useDomeTex', 1)

        # Get Light Shape Node
        shapes = cmds.listRelatives(dome_light, shapes=True)

        # connect file to light
        cmds.connectAttr(dome_file + '.outColor', shapes[0] + '.domeTex')

        return [dome_light, dome_file, dome_texture]

    def render(self, output):
        import maya.cmds as cmds
        vray = cmds.ls('vraySettings')[0]
        cmds.undoInfo(openChunk=True)

        cmds.setAttr('%s.fileNamePrefix' % vray, output, type="string")
        cmds.setAttr('%s.imageFormatStr' % vray, 'png', type="string")
        name = cmds.createNode('VRaySettingsNode', name='vraySettings')
        cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
        cmds.setAttr(name + ".height", 512)
        cmds.setAttr(name + ".width", 512)
        cmds.undoInfo(closeChunk=True)
        cmds.vrend()

    def set_thumbnail_from_rendering(self, dialog):
        import maya.cmds as cmds
        import tempfile
        import os

        tmp_folder = tempfile.mkdtemp()
        current_selection = cmds.ls(selection=True)
        maya_objects = current_selection
        maya_objects = maya_objects + (cmds.listRelatives(maya_objects, shapes=True) or [])
        objects = cmds.ls(maya_objects, geometry=True, lights=True)
        shaders = self.get_shaders_from_objects(objects)

        cmds.undoInfo(openChunk=True)
        hidden = cmds.ls(shapes=True, geometry=True)
        cmds.hide(hidden)
        created_objects = self.create_template_scene(shaders)
        created_objects += self.create_template_camera(created_objects)
        created_objects += self.create_template_sky()
        cmds.undoInfo(closeChunk=True)

        self.render(os.path.join(tmp_folder, 'thumbnail'))

        cmds.delete(created_objects)
        cmds.showHidden(hidden)

        rendered = os.listdir(tmp_folder)
        if rendered:
            dialog.file_form.set_thumbnail(os.path.join(tmp_folder, rendered[0]))

        cmds.select(current_selection)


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
        self._file.import_in_maya()


class SelectInMayaAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return True

    def needs_dialog(self):
        import maya.cmds as cmds

        return not self._file.exists_in_current_scene()

    def get_buttons(self):
        self.message.set("This resource was not imported or has been moved")
        return ['Ok']

    def run(self, button):
        import maya.cmds as cmds

        objects = self._file.matching_maya_objects()
        cmds.select(objects)


class AssignInMayaAction(flow.Action):

    _file = flow.Parent()

    def allow_context(self, context):
        try:
            import maya.cmds as cmds
        except ImportError:
            return False
        return isinstance(self._file._files, ShadersList)

    def needs_dialog(self):
        return False

    def get_buttons(self):
        self.message.set("This resource was not imported or has been moved")
        return ['Ok']

    def run(self, button):
        import maya.cmds as cmds
        if not self._file.exists_in_current_scene():
            self._file.import_in_maya()
        objects = cmds.ls(self._file.matching_maya_objects())
        for obj in objects:
            if cmds.listConnections(obj, type="shadingEngine"):
                print obj, cmds.listConnections(obj, type="shadingEngine")
                cmds.hyperShade(assign=obj)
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
            imported = cmds.sets(self.LIBRARY_SET, q=True)
        except (ValueError, TypeError):
            return

        result = []
        objects = []

        if imported:
            attribute = "." + self.PATH_ATTR
            for object in imported:
                try:
                    result.append(cmds.getAttr(object + attribute))
                    objects.append(object)
                except ValueError:
                    pass
        cmds.select(objects)
        return self.get_result(goto=' '.join(['path:'+path for path in result]))


class MayaFile(LibraryFile):

    LIBRARY_NAMESPACE = "LIBRARY"
    LIBRARY_GROUP = "LIBRARY:GROUP"
    LIBRARY_SET = "LIBRARY:SET"

    PATH_ATTR = "library_path"
    CATEGORY_ATTR = "library_category"

    import_action = flow.Child(ImportIntoSceneAction).ui(label='Import into current scene')
    select_in_maya = flow.Child(SelectInMayaAction)
    assign_material = flow.Child(AssignInMayaAction)

    def import_in_maya(self):
        import maya.cmds as cmds

        path = self.path.get()
        imported = []
        if isinstance(self._files, (ModelsList, ShadersList)):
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
                        shdSG = cmds.sets(name='%sSG' % object, empty=True, renderable=True, noSurfaceShader=True)
                        cmds.connectAttr('%s.outColor' % object, '%s.surfaceShader' % shdSG)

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

        path = self.path.get()
        try:
            imported = cmds.sets(self.LIBRARY_SET, q=True)
        except (ValueError, TypeError):
            return False
        if imported:
            attribute = "." + self.PATH_ATTR
            for object in imported:
                try:
                    if cmds.getAttr(object + attribute) == path:
                        return True
                except ValueError:
                    pass
        return False

    def matching_maya_objects(self):
        import maya.cmds as cmds

        path = self.path.get()
        try:
            imported = cmds.sets(self.LIBRARY_SET, q=True)
        except (ValueError, TypeError):
            return []
        objects = []
        if imported:
            attribute = "." + self.PATH_ATTR
            for object in imported:
                try:
                    if cmds.getAttr(object + attribute) == path:
                        objects.append(object)
                except ValueError:
                    pass
        return objects


class MayaLibraryView(LibraryView):

    _asset_task = flow.Parent(2)
    import_selection_geom_into_library = flow.Child(ImportSelectionAsModelAction)
    import_selection_shader_into_library = flow.Child(ImportSelectionAsShaderAction)
    import_file_into_library = flow.Child(ImportFileAction)
    show_all_imported = flow.Child(ShowAllImported)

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


class InitMayaSettings(flow.Action):
    _maya_edit = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from ..organ_procs.assets.maya import apply_maya_settings

        def messager(message):
            print message

        apply_maya_settings(self.root().project().get_default_maya_settings_dict(), messager)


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


class MayaContext(flow.Object):

    ICON = 'maya_tools'

    _parent = flow.Parent()
    init_settings = flow.Child(InitMayaSettings)
    library = flow.Child(MayaLibraryView).ui(hidden=True)
    open_library = flow.Child(OpenLibraryBrowserAction)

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
            return supa_save(publish_action, self.publish_message.get(), self.validate.get())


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
        view.on_show()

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
        from ..organ_procs import utils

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
        from ..organ_procs.assets.maya import add_selection_to_set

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
        add_selection_to_set(asset.asset_config.bksn_set_name.get(), lambda x: None)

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

        from ..organ_procs import utils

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
                ok, why = utils.publish_file(dest_path, "Publish After updating VRay attributes", False, lambda x: None)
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
