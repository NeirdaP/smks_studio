from __future__ import absolute_import


# lib imports
import traceback

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ..utils.python import get_call_script


def _do_add_selection_to_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.add_selection_to_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


def _do_remove_selection_from_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.remove_selection_from_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


class MayaToolActionScript(flow.Action):

    def get_pyscript(self, func, *args, **kwargs):
        def_script, call_script = get_call_script(
            func,
            [], None, None,
            *args,
            **kwargs
        )
        return def_script +'\n ' +call_script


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


class SupaSaveClientAction(MayaToolActionScript):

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


class AddToBKSNAction(MayaToolActionScript):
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


class RemoveFromBKSNAction(MayaToolActionScript):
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


class AddToStaticBKSNAction(MayaToolActionScript):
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


class RemoveFromStaticBKSNAction(MayaToolActionScript):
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
                print "WARNING: Cannot find %r !" % object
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
                    print "Deleting", parent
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
