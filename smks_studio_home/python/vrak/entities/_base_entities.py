import os
import logging

from six import string_types as basestring

from slop.app.input import FormInput

from slop.edk import Entity as _Entity
from slop.edk import Param, ChoiceParam, BoolParam  # used by modules importing this one.

from .value_types import File, Folder


def etype(klass):
    klass.etype = klass
    return klass


def vray_matrix(matrix_array):
    from .value_types import Transform
    return Transform.from_maya_value(matrix_array).to_vray()


class FileParam(Param):

    def __init__(self, default=None, enabled=True):
        if default is None or isinstance(default, basestring):
            default = File(default)
        super(FileParam, self).__init__(default, enabled)

    def validate_value(self, value):
        if value is None or isinstance(value, basestring):
            value = File(value)
        return value


class FolderParam(Param):

    def __init__(self, default=None, enabled=True):
        if default is None or isinstance(default, basestring):
            default = Folder(default)
        super(FolderParam, self).__init__(default, enabled)

    def validate_value(self, value):
        if value is None or isinstance(value, basestring):
            value = Folder(value)
        return value


class ParamConverter(object):

    def destination_plugin(self, plugin):
        return "Float3ToAColor", "animated_param"

    def convert_value(self, param_name, value):
        return [("float1", float(value))]

    def connect(self, vray, animated_vrscene, plugin, param_name):
        id = os.path.basename(animated_vrscene)
        vray.utils.addSceneContent(animated_vrscene, prefix=id + '_')
        value = vray.utils.create('TexAColorOp', id + "_animated_param@color")
        value.set('color_a', vray.utils.Plugin(id + "_animated_param"))
        plugin.set(param_name, value.output('red'))


class TransformConverter(ParamConverter):

    def destination_plugin(self, plugin):
        return plugin.type(), plugin.name()

    def convert_value(self, param_name, value):
        from .value_types import Transform
        return [(param_name, Transform.from_maya_value(value).to_vray())]

    def connect(self, vray, animated_vrscene, plugin, param_name):
        params = dict()
        for param in plugin.params():
            params[param] = plugin.get(param)
        plugin_name = plugin.name()
        # vray.utils.delete(plugin_name)
        vray.utils.appendSceneContent(animated_vrscene)
        # plugin = vray.utils.Plugin(plugin_name)
        # for param in params:
        #     if param != param_name:
        #         plugin.set(param, params[param])

class ColorConverter(ParamConverter):

    def destination_plugin(self, plugin):
        return "Float3ToAColor", "animated_param"

    def convert_value(self, param_name, value):
        return [("float1", float(value[0])), ("float2", float(value[1])), ("float3", float(value[2]))]

    def connect(self, vray, animated_vrscene, plugin, param_name):
        id = os.path.basename(animated_vrscene)
        vray.utils.addSceneContent(animated_vrscene, prefix=id + '_')
        plugin.set(param_name, vray.utils.Plugin(id + "_animated_param").output('color'))

@etype
class VRAKEntity(_Entity):

    PARAM_CONVERTER = {
        'matrix': TransformConverter(),
        'double3':  ColorConverter(),
        'float3':  ColorConverter(),
        'default':  ParamConverter(),
    }

    class WarningCatcher(logging.Handler):
        """
        logging.Handle which store only warnings message from attached loggers
        """

        def __init__(self):
            super(VRAKEntity.WarningCatcher, self).__init__()
            self._warnings = []

        def emit(self, record):
            if record.levelno != logging.WARNING:
                return

            msg = self.format(record)
            self._warnings.append(msg)

        def get_warnings(self):
            return self._warnings

    class ExecContext(_Entity.ExecContext):
        _MAYA = None
        _VRAY = None

        def __init__(self, app):
            super(Executable.ExecContext, self).__init__(app)
            # This is ugly but hey... I'm alone on this one :P
            from ..scene import Scene
            self.scene = Scene.get()
            self.vray_settings_node = ''

            self._warnings_handler = VRAKEntity.WarningCatcher()
            self.logger.addHandler(self._warnings_handler)

        @classmethod
        def get_maya(cls):
            if cls._MAYA is not None:
                return cls._MAYA

            try:
                import maya
            except ImportError:
                import traceback
                traceback.print_exc()
                raise Exception('You must be in Maya to access the maya package')
            else:
                cls._MAYA = maya
                import maya.cmds
                import maya.mel

            return maya

        @classmethod
        def get_vray(cls):
            if cls._VRAY is not None:
                return cls._VRAY

            try:
                import vray
                import vray.utils
                import vray.transform
            except ImportError:
                import traceback
                traceback.print_exc()
                raise Exception('You must be in Maya to use this.')
            else:
                cls._VRAY = vray

            return vray

        def get_vray_settings_node(self):
            if not self.vray_settings_node:
                maya = self.get_maya()
                vray_settings_nodes = maya.cmds.ls(type='VRaySettingsNode')
                if vray_settings_nodes:
                    self.vray_settings_node = sorted(vray_settings_nodes)[-1]
                else:
                    h = maya.cmds.getAttr("defaultResolution.height")
                    w = maya.cmds.getAttr("defaultResolution.width")
                    self.vray_settings_node = maya.cmds.createNode('VRaySettingsNode', name='vraySettings')
                    maya.cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
                    maya.cmds.setAttr(self.vray_settings_node + ".height", h)
                    maya.cmds.setAttr(self.vray_settings_node + ".width", w)
            return self.vray_settings_node

        def build_all_entities(self):
            '''
            Ensure all entities are built.
            '''
            import time
            start_t = time.time()

            self.app.session().stage().scene().build_all_entities()

        def display_warnings(self):
            """
            Display all warnings stacked by cook_context.warning
            """
            maya = self.get_maya()
            for warning in self._warnings_handler.get_warnings():
                maya.cmds.warning(warning)

    def __init__(self, eid, **param_values):
        super(VRAKEntity, self).__init__(eid, **param_values)
        # FIXEME: this should not be needed anymore: (we should use the slop scene directly to
        # access the entities, and the exec_context to access methods)
        self._scene = None

    @classmethod
    def create_vray_plugin(cls, vray, plugin_type, name, **params):
        plugin = vray.utils.create(plugin_type, name)
        for name, value in params.items():
            plugin.set(name, value)
        return plugin

    @classmethod
    def vray_params(cls, plugin):
        params = dict()
        for param in plugin.params():
            try:
                params[param] = plugin.get(param)
            except:  # some parameters cannot be fetch from VRay
                pass
        return params


    @classmethod
    def maya_exec_name(cls, method):
        try:
            import maya.cmds
        except ImportError:
            pass
        else:
            cls.exec_name(method)
        return method

    @classmethod
    def get_value_at(cls, maya, node, attribute, frame):
        if not maya.cmds.keyframe(node, q=True):
            return maya.cmds.getAttr(node + '.' + attribute)
        if attribute == 'matrix':
            from vrak.maya_utils import Matrix, convert_to_radian
            translation = maya.cmds.keyframe(node, at='t', t=(frame, frame), q=True, eval=True)
            rotation = maya.cmds.keyframe(node, at='r', t=(frame, frame), q=True, eval=True)
            scale = maya.cmds.keyframe(node, at='s', t=(frame, frame), q=True, eval=True)
            return Matrix(translation, convert_to_radian(rotation), scale).as_array()
        return maya.cmds.keyframe(node, at=attribute, t=(frame, frame), q=True, eval=True)

    @classmethod
    def set_animated_vray_param(cls, cook_context, plugin, param_name, start, end, attribute):
        import tempfile
        vray = cook_context.get_vray()
        maya = cook_context.get_maya()

        converter = cls.PARAM_CONVERTER.get(maya.cmds.getAttr(attribute, type=True), cls.PARAM_CONVERTER['default'])
        node, attribute = attribute.rsplit('.', 1)
        with tempfile.NamedTemporaryFile('w', suffix='.vrscene', delete=False) as fp:
            animated_vrscene = fp.name
            frame = maya.cmds.currentTime(q=True)
            value = cls.get_value_at(maya, node, attribute, frame)
            for param, param_value in converter.convert_value(param_name, value):
                plugin.set(param, param_value)
            for frame in range(int(start+1), int(end+1)):
                value = cls.get_value_at(maya, node, attribute, frame)
                fp.write("\n// Frame at time %d\n\n" % frame)
                fp.write("%s %s {\n" % converter.destination_plugin(plugin))
                for param, param_value in converter.convert_value(param_name, value):
                    fp.write("  %s=interpolate((%d, %r));\n" % (param, frame-1, param_value))
                    fp.write("  nsamples=interpolate((%d, 0));\n" % frame)
                fp.write("}\n\n")
        converter.connect(vray, animated_vrscene, plugin, param_name)

    @classmethod
    def set_vray_param(self, cook_context, plugin, param_name, value):
        maya = cook_context.get_maya()
        vray = cook_context.get_vray()
        if isinstance(value, basestring) and value.startswith('$') and '.' in value:
            cmds = maya.cmds

            attribute = value[1:]
            if cmds.keyframe(attribute.split('.')[0], q=True):
                start, end = cmds.getAttr('defaultRenderGlobals.startFrame'), \
                             cmds.getAttr('defaultRenderGlobals.endFrame')
                self.set_animated_vray_param(cook_context, plugin, param_name, start, end, attribute)
                return

            value = cmds.getAttr(attribute)
            if isinstance(value, list) and len(value) == 1:  # maya translate --'
                value = value[0]
            if isinstance(value, list) and len(value) == 3:
                value = vray.color.Color(value)
            elif isinstance(value, list) and len(value) == 16:
                value = vray_matrix(value)
        from .value_types import _VrayValueWrapper
        if isinstance(value, _VrayValueWrapper):
            value = value.to_vray()
        current_value = plugin.get(param_name)
        if current_value and not isinstance(value, vray.vraytype.VRayType):
            try:
                value = type(plugin.get(param_name))(value)
            except Exception:
                cook_context.debug_log("Cannot convert %r to %r" % (value, type(plugin.get(param_name))))
        plugin.set(param_name, value)

    def _after_scene_set(self):
        '''
        Called after the entity is correctly registered in the scene (self._scene is not None anymore)
        '''
        pass

    def get_entity_from_path(self, app, path):
        if path.startswith('.'):
            path = os.path.normpath(self.eid + '/' + path).replace('\\', '/')
        return app.session().stage().scene().get(path, auto_create=False).entity()

    def get_sub_entity(self, exec_context, sub_name):
        try:
            item = exec_context.app.session().stage().scene().get(self.eid + '/' + sub_name, auto_create=False)
        except KeyError:
            return None
        if item.is_branch_active():
            return item.entity()
        return None

    def create_sub_entity(self, exec_context, name, type_name):
        eid = self.eid + '/' + name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    def forget(self):
        super(VRAKEntity, self).forget()  # you never know...
        if self._scene is not None:
            self._scene.forget_entity(self.eid)

    def get_report(self, app):
        ret = '<h2>%s</h2>' % (self.etype.__name__,)
        ret += super(VRAKEntity, self).get_report(app)
        return ret

    def _get_id_for_pattern(self):
        chunks = self.eid.split('/')
        for chunk in chunks:
            if chunk.startswith('id') and chunk[2:].isdigit():
                return chunk
        return 'id*'

    def _get_patterns(self, string):
        '''
        Returns a list of string usable as wildcard patterns.
        '''
        # nb: we MUST cast to str because vray.utils does not support unicode :/
        patterns = str(string).strip()

        if '<id>' in patterns:
            # TODO: ain't that obsolet???
            asset_id = self._get_id_for_pattern()
            patterns = patterns.replace('<id>', asset_id)
        return [i.strip() for i in patterns.split(' ')]

    def pre_cook(self, cook_context):
        """
        first pass of vrak render cooking
        Override this method to process something in vray earlier
        :param VRAKEntity.ExecContext cook_context: this object gives some utils for the vrak cooking,
        mainly used for logging (use method cook_context.log_section, cook_context.debug_log, cook_context.log...)
        """
        pass

    def cook(self, cook_context):
        """
        middle pass of vrak render cooking
        Override this method to process something in vray after the first pass of Vrak cooking
        :param VRAKEntity.ExecContext cook_context: this object gives some utils for the vrak cooking,
        mainly used for logging (use method cook_context.log_section, cook_context.debug_log, cook_context.log...)
        """
        pass

    def post_cook(self, cook_context):
        """
        last pass of vrak render cooking
        Override this method to process something in vray later
        :param VRAKEntity.ExecContext cook_context: this object gives some utils for the vrak cooking,
        mainly used for logging (use method cook_context.log_section, cook_context.debug_log, cook_context.log...)
        """
        pass

    def convert_value_to_vray(self, cook_context, param_name, value):
        return param_name, value

    def configure_plugin(self, cook_context, plugin):
        vray = cook_context.get_vray()
        available_params = vray.utils.getTypeParams(plugin.type())

        for name, value in self.iter_params():
            if name not in available_params:
                continue
            cook_context.debug_log('setting %s: %r', name, value)
            param_name, value = self.convert_value_to_vray(cook_context, name, value)
            self.set_vray_param(cook_context, plugin, param_name, value)


@etype
class Geom(VRAKEntity):
    pass


@etype
class Light(VRAKEntity):

    def apply_gizmo_before_render(self, cook_context):
        try:
            self._gizmo.pre_cook(cook_context)
        except AttributeError:
            cook_context.log("%r has no Gizmo" % self.__class__)

    def cook(self, cook_context):
        vray = cook_context.get_vray()

        # We must delete the default lighting since we added one light:
        defaultLighting_list = vray.utils.findByName('defaultLighting')
        if defaultLighting_list:
            for plugin in defaultLighting_list:
                vray.utils.delete(plugin)


@etype
class Gizmo(VRAKEntity):
    pass


class StaticInput(object):
    input_dialog = None
    current_context = None
    current_eid = ''

    def __init__(self):
        super(StaticInput, self).__init__()

    @classmethod
    def clear(cls):
        if cls.input_dialog:
            cls.input_dialog.deleteLater()
            cls.input_dialog = None
            cls.current_context = None

    @classmethod
    def show(cls):
        if cls.input_dialog:
            cls.input_dialog.finished.connect(cls.handle_input)
            cls.input_dialog.show()

    @classmethod
    def close(cls):
        if cls.input_dialog:
            cls.input_dialog.close()
            cls.clear()

    @classmethod
    def connect(cls, handler):
        if cls.input_dialog:
            cls.input_dialog.finished.connect(handler)

    @classmethod
    def handle_input(cls, result):
        from qtpy.QtWidgets import QDialog

        if not cls.input_dialog:
            return
        if result != QDialog.Rejected:
            app = cls.current_context.app
            path = cls.current_eid  # should be in VRAKEntity
            item = app.session().stage().scene().get(path)

            try:
                targets = cls.input_dialog.process_pattern(path.rsplit('/', 1)[-1])
            except RuntimeError as e:
                FormInput.message_box(cls.current_context.app, "Create Selector", str(e))
                return

            inputs = FormInput('Assigner Path')
            inputs.add_field('Path', 'str', value=path)
            inputs.add_button('Create', 1)
            inputs.add_button('Cancel', 0)
            inputs = cls.current_context.get_inputs(inputs)
            if not inputs.result:
                return
            path = inputs.get_value('Path').strip()

            # Create the ShaderAssign and the Selector:
            assigner = item.entity()._create_selector(app, path, targets)

            # Connect the shader with the ShaderAssign
            app.cmds.item.current.set(assigner)
            app.cmds.ctrl.opinions.refresh(assigner, [path, assigner])
            app.cmds.ctrl.scenes.refresh(assigner, [path, assigner])
        cls.clear()


class TargetingEntity(object):

    def __init__(self):
        super(TargetingEntity, self).__init__()

    @classmethod
    def make_create_selector_dialog(cls, main_window):
        from vrak.gui.selector_dialog import ExtendedCreateSelectorDialog
        return ExtendedCreateSelectorDialog(main_window)

    def create_selector(self, exec_context):
        StaticInput.close()

        with exec_context.log_section('Creating Selector'):
            StaticInput.current_context = exec_context
            app = exec_context.app

            StaticInput.input_dialog = self.make_create_selector_dialog(app.plugins().get_gui())
            StaticInput.input_dialog.set_vray_attributes_list(self.get_vray_attributes())
            StaticInput.input_dialog.set_vsl_load_items(self.get_vsl_load_items(app))
            StaticInput.current_eid = self.eid

            StaticInput.show()

    def _create_selector(self, app, path, targets):
        """
        Create and return a new Assigner or Selector into path and targeting targets
        """
        raise NotImplementedError()

    @staticmethod
    def get_vray_attributes():
        try:
            import maya.cmds
        except ImportError:
            return []
        import re

        list_usr_attr = []

        matcher = re.compile(r"(\w+)(=[ \w]+)?")

        for node in maya.cmds.ls(transforms=True):
            try:
                usr_attr = maya.cmds.getAttr(node + '.vrayUserAttributes')
                if not usr_attr:
                    continue
                attributes = []
                for match in matcher.finditer(usr_attr):
                    if not match.group(2):
                        attributes.append(match.group() + '=sel')
                        list_usr_attr.append(match.group(1))
                    else:
                        if match.group(2) == "=sel":
                            list_usr_attr.append(match.group(1))
                        attributes.append(match.group())
                maya.cmds.setAttr(node + '.vrayUserAttributes', ';'.join(attributes), type='string')
            except ValueError:
                pass
        return list_usr_attr

    @staticmethod
    def get_vsl_load_items(app):
        vsl_scenes = dict()
        scene = app.session().stage().scene(refreshed=True)
        for item_id, item in scene.items():
            if item.is_active() and item.is_branch_active() and (item.kind() == 'VSL_Load'):
                vsl_scenes[item_id] = item
        return vsl_scenes


class EntityWithTargets(TargetingEntity):

    @classmethod
    def _get_targets_property_name(cls):
        return 'targets'

    def _get_patterns(self, patterns):
        raise NotImplementedError()

    def get_entity_from_path(self, app, pattern):
        raise NotImplementedError()

    def _create_selector(self, app, path, targets):
        parent_path, name = self.eid.rsplit('/', 1)
        selector_path = '/'.join((path, name + 'Selector'))
        app.cmds.item.change_kind(selector_path, [], None, 'Selector_V2')
        app.cmds.item.set_properties(selector_path, [], patterns=targets)
        properties = {
            self._get_targets_property_name(): '@./' + os.path.relpath(selector_path, self.eid).replace('\\', '/')
        }
        app.cmds.item.set_properties(self.eid, [], **properties)
        return selector_path

    def get_nodes_from_pattern(self, cook_context, patterns, type='Node'):
        import fnmatch

        plugins = []
        if not patterns:
            patterns = '*'
        patterns = self._get_patterns(patterns)
        for pattern in patterns:
            matching_nodes = []
            if pattern.startswith('@'):
                # The target is a selector
                selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                matching_nodes = selector.get_selected_nodes(cook_context, type)
            else:
                nodes = []
                for node_type in type.split('|'):
                    nodes = nodes + cook_context.get_vray().utils.findByType(node_type)
                for node in nodes:
                    if fnmatch.fnmatch(node.name(), pattern):
                        matching_nodes.append(node)
            cook_context.debug_log("Matching Nodes: %r", [node.name() for node in matching_nodes])
            plugins.extend(matching_nodes)
        return plugins


@etype
class Shader(VRAKEntity, TargetingEntity):

    def __init__(self, eid, **param_values):
        super(Shader, self).__init__(eid, **param_values)
        self._scene = None
        self._vrscene = None

    @VRAKEntity.exec_name
    def create_shading(self, exec_context):
        self.create_selector(exec_context)

    def _create_vrscene(self, cook_context):
        raise NotImplementedError()

    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            self._vrscene = self._create_vrscene(cook_context)
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r' % (name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        raise NotImplementedError()

    def get_texture_plugin(self, cook_context):
        raise NotImplementedError()

    def _create_selector(self, app, path, targets):
        parent_path, name = self.eid.rsplit('/', 1)
        if path == self.eid:
            path = parent_path
        assigner = '/'.join((path, name + 'Assign'))
        selector_path = '/'.join((assigner, name + 'Selector'))
        app.cmds.item.change_kind(assigner, [], None, 'ShaderAssign')
        app.cmds.item.change_kind(selector_path, [], None, 'Selector_V2')
        app.cmds.item.set_properties(selector_path, [], patterns=targets)
        app.cmds.item.set_properties(assigner, [],
                                     targets='@./' + os.path.relpath(selector_path, assigner).replace('\\', '/'),
                                     shader=os.path.relpath(self.eid, assigner).replace('\\', '/'))
        return assigner

    def pre_cook(self, cook_context):
        self._vrscene = None  # refresh scene


class GeomWithTargets(Geom, EntityWithTargets):

    @VRAKEntity.exec_name
    def create_selector(self, exec_context):
        super(GeomWithTargets, self).create_selector(exec_context)


@etype
class Settings(VRAKEntity):
    pass


@etype
class Executable(VRAKEntity):
    pass


@etype
class Render(Executable):

    def _get_camera(self):
        return ""  # Empty string will use the default camera (which does not always work...)

    def set_glm_mel_callback(self, maya, attr, callback_name):
        current_value = maya.cmds.getAttr("defaultRenderGlobals.%s" % attr) or ''
        if callback_name not in current_value:
            current_value += ';glmRenderCallback("%s")' % callback_name
            maya.cmds.setAttr("defaultRenderGlobals.%s" % attr, current_value, type="string")

    def clear_mel_callback(self, maya, attr):
        maya.cmds.setAttr("defaultRenderGlobals.%s" % attr, "", type="string")

    def _configure_and_launch_maya_render(self, exec_context, run_render=True):
        maya = exec_context.get_maya()

        exec_context.debug_log("--> CONFIGURE VRAY")
        try:
            vray_settings_node = exec_context.get_vray_settings_node()
        except Exception as err:
            raise Exception(
                'Error while configuring maya for entity execution:\n%s\n\n(Did you set VRAY as Renderer?)' % (err,))
        else:
            render_params = self.get_user_params()
            render_params.update(self.get_params())
            exec_context.debug_log("--> CONFIGURE RENDER", render_params)

            use_yeti = render_params.get('USE_YETI', False) or render_params.get('use_yeti', False)
            use_glm = render_params.get('USE_GLM', False) or render_params.get('use_glm', False)
            clear_params = render_params.get("clear_vray_script_params", True)

            if use_glm:
                use_glm = bool(maya.cmds.ls(type="SimulationCacheProxy"))

            if clear_params:
                self.clear_mel_callback(maya, "preRenderLayerMel")
                self.clear_mel_callback(maya, "postRenderLayerMel")
                self.clear_mel_callback(maya, "preRenderMel")
                self.clear_mel_callback(maya, "postRenderMel")
                maya.cmds.setAttr(vray_settings_node + '.postTranslatePython', "", type='string')

            if render_params.get('USE_VRAY_FRAME_BUFFER', False):
                exec_context.debug_log('USING VRAY FRAME BUFFER')
                maya.cmds.setAttr(vray_settings_node + '.vfbOn', 1)
            if render_params.get('CONVERT_TO_SRGB', False):
                exec_context.debug_log('USING sRGB ON')
                maya.cmds.setAttr(vray_settings_node + '.sRGBOn', 1)
            if use_yeti:
                exec_context.debug_log('Using Yeti')
                try:
                    maya.cmds.loadPlugin('pgYetiMaya.mll')
                    maya.cmds.loadPlugin('pgYetiVRayMaya.mll')
                    maya.mel.eval('source pgYeti;')
                except Exception as e:
                    exec_context.debug_log(e)
                try:
                    current_value = maya.cmds.getAttr("defaultRenderGlobals.preMel").split(';')
                    clean_value = []
                    for value in current_value:
                        if 'print' in value:
                            continue
                        if 'pgYeti' in value:
                            clean_value.append("print \"Yeti initialized by VRAK\"")
                            continue
                        clean_value.append(value)

                    maya.cmds.setAttr("defaultRenderGlobals.preMel", '; '.join(clean_value), type="string")
                    maya.mel.eval('pgYetiPreRender; pgYetiVRayPreRender;')
                except Exception as e:
                    exec_context.debug_log(e)
            if use_glm:
                exec_context.debug_log('Using Golaem')
                try:
                    maya.cmds.loadPlugin('glmCrowd.mll')
                except Exception as e:
                    exec_context.debug_log(e)
                maya.mel.eval('glmRenderCallback("PreRender")')
                maya.mel.eval('glmRenderCallback("PreRenderLayer")')

                self.set_glm_mel_callback(maya, "preRenderLayerMel", "PreRenderLayer")
                self.set_glm_mel_callback(maya, "postRenderLayerMel", "PostRenderLayer")
                self.set_glm_mel_callback(maya, "preRenderMel", "PreRenderFrame")
                self.set_glm_mel_callback(maya, "postRenderMel", "PostRenderFrame")

            default_lighting = render_params.get('DEFAULT_LIGHTING', None)
            if default_lighting is not None:
                exec_context.debug_log('USING DEFAULT_LIGHTING:', default_lighting)
                maya.cmds.setAttr(vray_settings_node + '.globopt_light_doDefaultLights', default_lighting and 1 or 0)

            maya.cmds.setAttr(
                vray_settings_node + '.postTranslatePython',
                'import vrak.scene; vrak.scene.Scene.get().cook(%r)' % (self.eid,),
                type='string'
            )
        if run_render:
            camera = self._get_camera()
            if camera:
                cmd = 'renderWindowRenderCamera("render", "", "%s")' % (self._get_camera(),)
            else:
                cmd = 'RenderIntoNewWindow'
            maya.mel.eval(cmd)
            if use_glm:
                maya.mel.eval('glmRenderCallback("PostRender");')

    @Executable.exec_name
    def install(self, exec_context):
        exec_context.debug_log('Installing VRAK Render for entity %r.', self.eid)
        exec_context.build_all_entities()
        self._configure_and_launch_maya_render(exec_context, run_render=False)

    @Executable.exec_name
    def render(self, exec_context):
        exec_context.debug_log('Initializing Execution for entity %r.', self.eid)
        exec_context.build_all_entities()
        try:
            self._configure_and_launch_maya_render(exec_context)
        except Exception as e:
            import traceback
            traceback.print_exc()
            FormInput.message_box(exec_context.app, "Error when cooking VRAK", str(e))

    def get_report(self, app):
        report = super(Render, self).get_report(app)
        doc = '''
Magic Extra Parameters you can use on the Renderers:
    USE_VRAY_FRAME_BUFFER: force vray settings "Use V-Ray VFB" if True
    CONVERT_TO_SRGB: force vray settings "Convert image to sRGB for RenderView" if True
    DEFAULT_LIGHTING : if set, forces the vray settings 'Default lights' 
    USE_YETI : if set to true, yeti will work. 
    '''

        report += '<pre>' + doc + '</pre>'
        return report


@etype
class Util(VRAKEntity):
    pass


class UtilWithTargets(Util, EntityWithTargets):

    @VRAKEntity.exec_name
    def create_selector(self, exec_context):
        super(UtilWithTargets, self).create_selector(exec_context)
