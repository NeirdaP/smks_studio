import fnmatch
import os
import logging
from six.moves import reload_module as reload

from six import string_types as basestring

from ..._base_entities import Settings, Shader, Render, Util, Param, EntityWithTargets, GeomWithTargets
from ..factory import VSLFactory

from ... import value_types

from ....pyvrscene.scene import SceneCollection
from ....pyvrscene import values
from ....pyvrscene.vray_loader import load_plugin

from slop.app.input import FormInput
from smks_studio.vrak.entities.asset_selector import Selector_V2


@VSLFactory.register
class VSL_Export(Render, EntityWithTargets):
    
    vsl_path = Param()
    use_yeti = Param(False)
    material_shape_pattern = Param('*')
    settings_pattern = Param('')

    @Render.exec_name
    def create_material_selector(self, exec_context):
        super(VSL_Export, self).create_selector(exec_context)

    @classmethod
    def _get_targets_property_name(cls):
        return 'material_shape_pattern'
    
    @Render.exec_name
    def reset_node_editor_tools(self, exec_context):
        import maya.app.general.nodeEditorMenus as nem
        reload(nem)
        
    @Render.exec_name
    def install_node_editor_tools(self, exec_context):
        import maya.app.general.nodeEditorMenus as nem
        orig_menu = nem._addCustomNodeItemMenus
        installed = False
        try:
            installed = getattr(orig_menu, '_hacked_by_VSL_Export')
        except AttributeError:
            pass
        
        if installed:
            return

        def VSL_addCustomNodeItemMenus(ned, node):
            from . import maya_node_editor_tools
            reload(maya_node_editor_tools)
            maya_node_editor_tools.addCustomNodeItemMenus(ned, node)
            return orig_menu(ned, node)
        VSL_addCustomNodeItemMenus._hacked_by_VSL_Export = True
        VSL_addCustomNodeItemMenus._hacked_VSL_Export_orig_menu = orig_menu
        nem._addCustomNodeItemMenus = VSL_addCustomNodeItemMenus

    def get_report(self, app):
        report = super(VSL_Export, self).get_report(app)
        report += '<br><pre>'
        report += '\nThis Renderer will export Materials and Settings to the file specified in the vsl_path property.\n'
        report += 'Use the material_shape_pattern property to select which shape will have its material exported (you can use Selectors here!)\n'
        report += 'Use the settings_pattern property to select which settings nodes to export. Leave empty for "all settings"\n'
        report += '</pre><br>'
        return report
    
    def _confirm(self, exec_context, message):
        inputs = FormInput('Export to VSL')
        inputs.add_text(message)
        inputs.add_button('Yes', 1)
        inputs.add_button('No', 0)
        inputs = exec_context.get_inputs(inputs)
        return inputs.result == 1

    def _kill_render(self, exec_context):
        exec_context.log('VSL Export Done. Killing render...')
        vray = exec_context.get_vray()
        nodes = vray.utils.findByType('Node')
        for node in nodes:
            vray.utils.delete(node)
        raise RuntimeError("Stop Rendering.")

    def cook(self, exec_context):
        vsl_path = str(self.vsl_path or '')
        if not vsl_path:
            if not self._confirm(exec_context, 'The VSL path is not set, continue anyway?'):
                self._kill_render(exec_context)
                return
        else:
            if os.path.exists(vsl_path):
                if not self._confirm(exec_context, 'Overwrite the VSL file ?'):
                    self._kill_render(exec_context)
                    return
            elif not os.path.isdir(os.path.dirname(vsl_path)):
                if not self._confirm(exec_context, 'Create folders for the VSL path?'):
                    self._kill_render(exec_context)
                    return
                else:
                    os.makedirs(os.path.dirname(vsl_path))
                    
        scenes = SceneCollection()
        self.material_shape_pattern = self.material_shape_pattern.strip()
        self.settings_pattern = self.settings_pattern.strip()
        if self.material_shape_pattern:
            self._collect_materials(exec_context, scenes)
        if self.settings_pattern:
            self._collect_settings(exec_context, scenes, str(self.settings_pattern))
        self._save_vsl(exec_context, scenes, vsl_path)
        self._kill_render(exec_context)
    
    def _get_material_export_nodes(self, exec_context):
        targets = self.material_shape_pattern
        if not targets:
            exec_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(exec_context, targets)
        return plugins

    def _collect_materials(self, exec_context, scenes):
        with exec_context.log_section('Exporting Material to VSL'):
            
            vray = exec_context.get_vray()
            
            nodes = self._get_material_export_nodes(exec_context)
            for node in nodes:                
                material = node.get('material')
                if material is None:
                    exec_context.log('Skipping node w/o material %r'%(node.name(),)) 
                    continue
                exec_context.log('Check material %r' % material.name())

                displacement_name = None
                smooth_geom = node.get('geometry')
                if smooth_geom.type() == 'GeomStaticSmoothedMesh':
                    displacement_tex_float = smooth_geom.get('displacement_tex_float')
                    if displacement_tex_float is not None:
                        displacement_name = displacement_tex_float.name().rsplit('|', 1)[-1]
                        if not scenes.has_scene(displacement_name):
                            # we dont save the whole smooth_geom bc the mesh param
                            # contains the mesh and we dont want it.
                            # So we store all other param as scene metadata:
                            param_names = (
                                'displacement_amount',
                                'displacement_shift',
                                'keep_continuity',
                                'cache_normals',
                                'static_subdiv',
                                'use_globals',
                                'view_dep',
                                'edge_length',
                                'max_subdivs',
                                'use_bounds',
                                'preserve_map_borders',
                                'classic_catmark',
                                'min_bound',
                                'max_bound',
                            )
                            params = {}
                            for param_name in param_names:
                                params[param_name] = smooth_geom.get(param_name)
                            if scenes.has_scene(displacement_name):
                                scenes.scene_infos(displacement_name)['assigned_nodes'].append(node.name())
                            else:
                                with exec_context.log_section('Converting Displacement for '+node.name()):
                                    displacement_scene = scenes.create_scene(
                                        displacement_name,
                                        scene_type='displacement_tex',
                                        smoothed_mesh_params=params,
                                        assigned_nodes=[node.name()],
                                    )
                                    load_plugin(vray, displacement_scene, displacement_tex_float, displacement_name)
                                    exec_context.log('Exported Displacement %r' % (displacement_name,))

                if scenes.has_scene(material.name()):
                    scenes.scene_infos(material.name())['assigned_nodes'].append(node.name())
                    continue
                with exec_context.log_section('Converting Material from node %s'%(node.name(),)):
                    scene = scenes.create_scene(
                        material.name(),
                        assigned_nodes=[node.name()],
                        material_name=material.name(),
                        displacement_name=None,
                        scene_type='materials',
                    )
                    load_plugin(vray, scene, material)
                    exec_context.log('Exported material %r'%(material.name(),))
                
    def _collect_settings(self, exec_context, scenes, name_pattern):
        name_pattern = name_pattern or '*'
        with exec_context.log_section('Exporting Settings to VSL'):

            vray = exec_context.get_vray()
            
            nodes_to_export = []
            nodes = vray.utils.findByType('Settings*')
            for node in nodes:
                if not fnmatch.fnmatch(node.name(), name_pattern):
                    exec_context.log('Skipping un-matching settings node %r'%(node.name(),)) 
                    continue
                
                nodes_to_export.append(node)
            
            if nodes_to_export:
                for node in nodes_to_export:
                    scene = scenes.create_scene(
                        node.name(), 
                        exported_pattern=name_pattern,
                        scene_type='settings',
                    )
                    load_plugin(vray, scene, node)

    def _save_vsl(self, exec_context, scenes, vsl_path):
        # print scenes.to_script()
        
        inputs = FormInput('Export to VSL')
        inputs.add_field('Materials', 'select_one', value=scenes.scene_names(scene_type='materials'))
        inputs.add_field('Displacement', 'select_one', value=scenes.scene_names(scene_type='displacement_tex'))
        inputs.add_field('Settings', 'select_one', value=scenes.scene_names(scene_type='settings'))
        inputs.add_text('VSL path: %s'%(vsl_path,))
        inputs.add_button('Save VSL file', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        if not os.path.exists(os.path.dirname(vsl_path)):
            os.makedirs(os.path.dirname(vsl_path))

        try:
            with open(vsl_path, 'w') as fh:
                fh.write(scenes.to_script())
        except (IOError, OSError) as e:
            raise RuntimeError("Cannot write into %r (%r)" % (vsl_path, e))
            
    
@VSLFactory.register
class VSL_Load(Util):
    
    vsl_path = Param()
    
    def __init__(self, *args, **kwargs):
        super(VSL_Load, self).__init__(*args, **kwargs)
        self._scenes_cache = None
        
    def _get_scenes(self, exec_context):
        vsl_path = str(self.vsl_path or '')
        with exec_context.log_section('Loading VSL File %r' % (vsl_path,)):
            if not os.path.exists(vsl_path):
                exec_context.log('VSL file not found :/ Failing.')
                raise Exception('VSL file not found: %r' % (vsl_path,))
            try:
                with open(vsl_path, 'r') as fh:
                    script = fh.read()
            except Exception as err:
                raise Exception('Could not read vsl file: %s' % (err,))
            
            vray = exec_context.get_vray()
            scenes = SceneCollection.from_script(
                script, vray,
            )
#            for name in scenes.scene_names():
#                exec_context.log('Loaded scene %r'%(name,))
            return scenes

    def pre_cook(self, cook_context):
        self._scenes_cache = None
    
    def post_cook(self, cook_context):
        self._scene_cache = None
    
    def get_cooked_scenes(self, exec_context):
        if self._scenes_cache is None:
            self._scenes_cache = self._get_scenes(exec_context)    
        return self._scenes_cache
        
    @Util.exec_name
    def load_setting(self, exec_context):
        scenes = self._get_scenes(exec_context)
        inputs = FormInput('Load Setting')
        inputs.add_field('Settings', 'select_list', value=scenes.scene_names(scene_type='settings'))
        inputs.add_field('Expose All Params', 'bool', value=False)
        inputs.add_button('Load', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        expose_all_params = inputs.get_value('Expose All Params')
        settings_scene_names = inputs.get_value('Settings')
        for scene_name in settings_scene_names:
            self.add_setting(exec_context, scenes, scene_name, expose_all_params)
        exec_context.app.cmds.ctrl.scenes.refresh(None, [])
        exec_context.app.cmds.ctrl.opinions.refresh(None, [])

    def add_setting(self, exec_context, scenes, scene_name, expose_all_params):
        with exec_context.log_section('Loading Setting %r'%(scene_name,)):
            ename = scene_name
            eid = self.eid+'/'+ename
            app = exec_context.app
            app.cmds.item.change_kind(eid, [], None, 'VSL_Setting')
            if expose_all_params:
                scene = scenes.get_scene(scene_name)
                so = scene[scene_name]
                app.cmds.item.set_properties(eid, [], **dict(so.params()))

    @Util.exec_name
    def load_material(self, exec_context):
        scenes = self._get_scenes(exec_context)
        inputs = FormInput('Load Material')
        materials = scenes.scene_names(scene_type='materials')
        displacements = scenes.scene_names(scene_type='displacement_tex')
        inputs.add_field('Materials', ('select_list', materials), value=materials)
        inputs.add_field('Displacements', ('select_list', displacements), value=displacements)
        inputs.add_button('Load', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        eid = ''

        displacement_scene_names = inputs.get_value('Displacements')
        for scene_name in displacement_scene_names:
            eid = self.add_displacement(exec_context, scenes, scene_name)
        material_scene_names = inputs.get_value('Materials')
        for scene_name in material_scene_names:
            eid = self.add_material(exec_context, scenes, scene_name)

        if eid:
            exec_context.app.cmds.item.current.set(eid)
        exec_context.app.cmds.ctrl.scenes.refresh(None, [])
        exec_context.app.cmds.ctrl.opinions.refresh(None, [])
    
    def add_material(self, exec_context, scenes, scene_name, custom_name=''):
        with exec_context.log_section('Loading Material %r'%(scene_name,)):
            ename = scene_name.split('@',1)[0]
            eid = self.eid+'/'+ename
            app = exec_context.app
            app.cmds.item.change_kind(eid, [], None, 'VSL_Material')
            app.cmds.item.set_properties(eid, [], __vsl_scene=scene_name)
        return eid

    def add_displacement(self, exec_context, scenes, scene_name, custom_name=''):
        with exec_context.log_section('Loading Displacement %r' % (scene_name,)):
            ename = scene_name.split('@',1)[0]
            eid = self.eid+'/'+ename
            app = exec_context.app
            app.cmds.item.change_kind(eid, [], None, 'VSL_Displacement')
            app.cmds.item.set_properties(eid, [], __vsl_scene=scene_name)
        return eid

    @staticmethod
    def get_assignations_from_vsl_entity(exec_context, vsl_id, entity_name, modifier=None):
        from vrak.pyvrscene.scene import SceneCollection

        vsl_load_item = exec_context.app.session().stage().scene().get(vsl_id)
        vsl_load = vsl_load_item.entity()

        vsl_path = str(vsl_load.vsl_path or '')

        with open(vsl_path, 'r') as fh:
            script = fh.read()

        scenes = SceneCollection.from_script(
            script, None,
        )
        scene_names = dict([(name.split('@', 1)[0], name) for name in scenes.scene_names()])

        if entity_name not in scene_names:
            raise RuntimeError("Cannot find scene entity with name %r." % entity_name)

        patterns = []

        for node in scenes.scene_infos(scene_names[entity_name]).get('assigned_nodes'):
            pattern = '*' + node.split('@', 1)[0].rsplit('__', 1)[-1] + '*'
            patterns.append(pattern)

        pattern = ' or '.join(patterns)
        if modifier:
            pattern = modifier(pattern)
        return pattern

    def add_user_attributes_in_pattern(self, pattern):
        try:
            import maya
            import maya.cmds
        except ImportError:
            return
        Selector_V2.select_from_pattern(pattern)
        objects = maya.cmds.ls(selection=True)
        if objects:
            return Selector_V2.get_pattern_from_selection(True)
        return pattern

    @Util.exec_name
    def init_all_vsl_shading(self, exec_context):
        app = exec_context.app

        asker = FormInput('Initialize all VSL shading')
        asker.add_text('Enter the group path where the ShaderAssigns will be stored')
        try:
            import maya.cmds
        except ImportError:
            asker.add_text('Catch User Attributes: (Not Available Without Maya)')
        else:
            asker.add_field('Catch User Attributes:', 'bool', value=True)
        asker.add_field('Path', 'string', value=app.cmds.item.current.get())
        asker.add_button('Create All', 1)
        asker.add_button('Cancel', 0)

        inputs = exec_context.get_inputs(asker)
        if inputs.result != 1:
            return

        path = inputs.get_value('Path').split('.', 1)[0].strip()
        catch_user_attributes = inputs.get_value('Catch User Attributes:')

        scene = app.session().stage().scene(refreshed=True)

        to_update = []
        self_item = scene.get(self.eid)
        for item_id in self_item.children_paths():
            item = scene.get(item_id)
            if item.kind() == 'VSL_Material':
                to_update.append((item_id, item))
            if item.kind() == 'VSL_Displacement':
                to_update.append((item_id, item))

        error_messages = []
        for _, item in to_update:

            material_name = item.path().rsplit('/', 1)[-1]
            try:
                modifier = None
                if catch_user_attributes:
                    modifier = self.add_user_attributes_in_pattern
                pattern = self.get_assignations_from_vsl_entity(exec_context, self.eid, material_name, modifier)
            except RuntimeError as e:
                error_messages.append(str(e))
                item.entity()._create_selector(app, path, 'VSL')
            else:
                item.entity()._create_selector(app, path, pattern)

        if error_messages:
            FormInput.message_box(app, "Error occurred", "Automatic pattern didn't run correctly:" +
                              '<br/>\n - '.join([''] + error_messages))

        to_update = [item_id for item_id, _ in to_update]
        app.cmds.ctrl.opinions.refresh('', to_update)
        app.cmds.ctrl.scenes.refresh('', to_update)

    @Util.exec_name
    def set_original_name_for_all_materials(self, exec_context):
        app = exec_context.app

        asker = FormInput('Set Original Name For All Materials')
        asker.add_button('Set', 1)
        asker.add_button('Cancel', 0)

        inputs = exec_context.get_inputs(asker)
        if inputs.result != 1:
            return

        scene = app.session().stage().scene(refreshed=True)

        to_update = []
        self_item = scene.get(self.eid)
        for item_id in self_item.children_paths():
            item = scene.get(item_id)
            if item.kind() == 'VSL_Material':
                to_update.append((item_id, item))

        error_messages = []
        custom_name = "$plugin_name"
        for item_id, _ in to_update:
            try:
                exec_context.app.cmds.item.set_properties(item_id, [], custom_vrscene_name=custom_name)
            except RuntimeError as e:
                error_messages.append(str(e))

        if error_messages:
            FormInput.message_box(app, "Error occurred", "Automatic pattern didn't run correctly:" +
                              '<br/>\n - '.join([''] + error_messages))

        to_update = [item_id for item_id, _ in to_update]
        app.cmds.ctrl.opinions.refresh('', to_update)
        app.cmds.ctrl.scenes.refresh('', to_update)


class VSL_Plugin_MIXIN(object):

    def _pyvrscene_value_to_vrak_value(self, value):
        if isinstance(value, values.Color):
            return value_types.Color(*value._args)
        if isinstance(value, values.AColor):
            return value_types.AColor(*value._args)
        if isinstance(value, values.Matrix):
            return value_types.Matrix(*value._args)
        if isinstance(value, values.Transform):
            return value_types.Transform(*value._args)
        if isinstance(value, values.Vector):
            return value_types.Vector(*value._args)
        return value
    
    def _get_plugin_prefix(self):
        return str(self.eid.replace('/', '__'))
    
    def _get_scenes(self, exec_context):
        vsl_path = self.eid.rsplit('/', 1)[0]
        vsl = self.get_entity_from_path(exec_context.app, vsl_path)
        if vsl is None:
            err = 'Error finding VLS_Load entity for %r'%(self.eid,)
            exec_context.log(err)
            raise Exception(err)
        
        _kind, etype = vsl.get_kind_and_type()
        if etype is not VSL_Load:
            err = 'Error: this entity in not a VLS_Load: %r'%(vsl_path,)
            exec_context.log(err)
            raise Exception(err)
            
        scenes = vsl.get_cooked_scenes(exec_context)
        return scenes
    
    def _get_vsl_scene_name(self):
        uparams = self.get_user_params()
        try:
            vsl_scene_name = uparams['__vsl_scene']
        except KeyError:
            vsl_scene_name = self.eid.rsplit('/', 1)[-1]
        return vsl_scene_name
    
    def _get_scene_object(self, exec_context):
        """
        :param exec_context:
        :return: the corresponding VRay object if exists, None otherwise
        """
        scenes = self._get_scenes(exec_context)
        
        vsl_scene_name = self._get_vsl_scene_name()

        try:
            scene = scenes.get_scene(vsl_scene_name)
            return scene[vsl_scene_name]
        except KeyError:  # The VRay object does not exists, return None
            pass
        return None  # let calling function handle a warning or an error if scene object does not exists
    
    def _affect_scene_object(self, exec_context, scene_object):
        raise NotImplementedError()
    
    def create_plugin(self, exec_context):
        with exec_context.log_section(self.__class__.__name__+' '+self.eid):
            so = self._get_scene_object(exec_context)
            if not so:
                exec_context.warn("Cannot find VSL object for %s (%s)" % (self.eid, self._get_vsl_scene_name()))
                return
            with exec_context.log_section('Affecting Original scene with options'):
                self._affect_scene_object(exec_context, so)

            uparams = self.get_user_params()
            try:
                custom_name = uparams['custom_vrscene_name']
            except KeyError:
                custom_name = ''

            vray = exec_context.get_vray()
            prefix = self._get_plugin_prefix()
            if custom_name:
                plugin = so.create_with_name(prefix, custom_name, vray)
            else:
                plugin = so.create(prefix, vray)

        return plugin

    def _show_scene(self, exec_context):
        if not exec_context.app.has_gui():
            raise RuntimeError('No GUI for VSL_Material.show_scene')

        # PyQt4/PySide mess up here: gui = exec_context.app.plugins().get_gui()
        from ....vrsceneview.gui.widgets.graph_view.graph_view import GraphView, QtWidgets
        from ....vrsceneview.gui.models.graph_vrscene import GraphVRScene
        scene = GraphVRScene(self._get_scene_object(exec_context).scene())

        dialog = QtWidgets.QDialog(None)
        dialog.setLayout(QtWidgets.QVBoxLayout())
        graph_view = GraphView(dialog)
        dialog.layout().addWidget(graph_view)
        graph_view.setScene(scene)
        scene.set_use_focus_ids(False)
        dialog.exec_()


@VSLFactory.register
class VSL_Setting(Settings, VSL_Plugin_MIXIN):

    @Util.exec_name
    def show_scene(self, exec_context):
        self._show_scene(exec_context)

    def _affect_scene_object(self, exec_context, scene_object):
        for name, value in self.get_user_params().items():
            if name.startswith('_'):
                continue
            if scene_object.has_param(name):
                scene_object.set(name, value)
            else:
                exec_context.log('Skipped un-recognized param %r'%(name,))

    def cook(self, exec_context):
        self.create_plugin(exec_context)


@VSLFactory.register
class VSL_PluginParam(Util):
    
    def affect_scene(self, exec_context, scene):
        with exec_context.log_section('Applying PluginParam %r'%(self.eid,)):
            user_params = self.get_user_params()
            plugin_name = user_params.get('__plugin_name')
            if plugin_name is None:
                exec_context.log('! WARNING ! __plugin_name not found under %r'%(self.eid,))
                return
            
            plugin = scene.plugin(plugin_name)
            if plugin is None:
                exec_context.log('! WARNING ! plugin %r not found for VSL_PluginParam %r'%(plugin_name, self.eid,))
                return
            
            for n, v in user_params.items():
                if n.startswith('__'):
                    continue
                try:
                    self.set_vray_param(exec_context, plugin, n, v)
                except Exception as err:
                    exec_context.log('Error setting param %s=%r (%s)'%(n, v, err))


@VSLFactory.register
class VSL_Material(Shader, VSL_Plugin_MIXIN):
    
    def __init__(self, *args, **kwargs):
        super(VSL_Material, self).__init__(*args, **kwargs)
        self._material = None

    @Util.maya_exec_name
    def show_scene(self, exec_context):
        self._show_scene(exec_context)

    @Util.maya_exec_name
    def select_material_in_maya(self, exec_context):
        import maya.cmds

        parent_path, material_name = self.eid.rsplit('/', 1)
        if not maya.cmds.objExists(material_name):
            FormInput.message_box(exec_context.app, 'Create Shading From Hypershade',
                              'Cannot find any material with name %r' % material_name)
            return
        maya.cmds.select(material_name)

    @Util.exec_name
    def set_custom_vrscene_name(self, exec_context):
        inputs = FormInput('Set Custom VRSCENE Name')
        inputs.add_text("Use $plugin_name to get original vsl name")
        inputs.add_field('Name', 'str', value="")
        inputs.add_button('Set', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        custom_name = inputs.get_value('Name')
        exec_context.app.cmds.item.set_properties(self.eid, [], custom_vrscene_name=custom_name)

    def _follow_exposed_param(self, plugin, param, value):
        try:
            connected_plugin = value.to_plugin()
        except AttributeError:
            return plugin, param, value
        try:
            bitmap_connection = connected_plugin.get('bitmap')
        except:
            # cant handle this :/
            return None, None, None
        bitmap = bitmap_connection.to_plugin()
        return bitmap, 'file', bitmap.get('file')
    
    def _get_exposable_params(self, so):
        EXPOSABLE_TYPES = {
            'TexUserColor': 'default_color',
        }
        params = {}
        scene = so.scene()
        for plugin in scene.iter_plugins():
            try:
                exposed_param_name = EXPOSABLE_TYPES[plugin.vray_plugin_type()]
            except KeyError:
                continue
            value = plugin.get(exposed_param_name)
            expo_name = plugin.get('user_attribute')
            try:
                exec('%s=None'%(expo_name,))
            except:
                import traceback
                traceback.print_exc()
                continue
            if expo_name in params:
                logging.warning('Several Param with exposition name %r' % expo_name)
            plugin, exposed_param_name, value = self._follow_exposed_param(plugin, exposed_param_name, value)
            if plugin is not None:
                params[expo_name] = (plugin, exposed_param_name, value)
        return params

    @Util.maya_exec_name
    def expose_param(self, exec_context):
        self.do_expose_param(exec_context)
    
    def do_expose_param(self, exec_context):
        so = self._get_scene_object(exec_context)
        params = self._get_exposable_params(so)
        display = sorted(params.keys()) 
        inputs = FormInput('Expose Material Param')
        inputs.add_text('%i param(s) found. Select the ones to expose:' % (len(params),))
        inputs.add_field('Params', 'select_list', value=display)
        inputs.add_button('Expose', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        param_names = inputs.get_value('Params')
        if not param_names:
            return
        
        app = exec_context.app
        for param_name in param_names:
            _plugin, pname, value = params.get(param_name)
            value = self._pyvrscene_value_to_vrak_value(value)
            app.cmds.item.set_properties(self.eid, [], **{param_name:value})

    @Util.maya_exec_name
    def expose_extra_param(self, exec_context):
        self.do_expose_extra_param(exec_context)
    
    def do_expose_extra_param(self, exec_context):
        so = self._get_scene_object(exec_context)
        scene = so.scene()
        plugins = dict([ (p.plugin_name(), p) for p in scene.iter_plugins() ])
        display = [ '%s (%s)'%(n, plugins[n].vray_plugin_type()) for n in sorted(plugins) ]
        inputs = FormInput('Expose Extra Param')
        inputs.add_text('Select a Plugin to expose:')
        inputs.add_field('Plugin', 'select_one', value=display)
        inputs.add_button('Continue', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        plugin_display = inputs.get_value('Plugin')
        if not plugin_display:
            return
        plugin_name = plugin_display.split(' ', 1)[0]
        plugin = plugins[plugin_name]
        params = dict(plugin.params())
        display = [ '%s (%r)'%(n, params[n]) for n in sorted(params) ]
        inputs = FormInput('Expose Extra Param')
        inputs.add_text('Select a Parameters to expose:')
        inputs.add_field('Parameters', 'select_list', value=display)
        inputs.add_button('Expose', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        param_displays = inputs.get_value('Parameters')
        if not param_displays:
            return
        param_names = [ i.split(' ', 1)[0] for i in param_displays ]

        app = exec_context.app
        for param_name in param_names:
            value = plugin.get(param_name)
            value = self._pyvrscene_value_to_vrak_value(value)
            eid = self.eid+'/'+plugin.plugin_name().split('@')[0]
            app.cmds.item.change_kind(eid, [], None, 'VSL_PluginParam')
            app.cmds.item.set_properties(eid, [], __plugin_name=plugin.plugin_name(), **{param_name:value})

    def _get_plugin_param_entities(self, exec_context):
        slop_scene = exec_context.app.session().stage().scene()
        me = slop_scene.get(self.eid, auto_create=False)
        children_items = [ slop_scene.get(p, auto_create=False) for p in me.children_paths() ]
        children_ents = [ ci.entity() for ci in children_items if ci is not None and ci.is_branch_active() ]
        plugin_params = []
        for child_ent in children_ents:
            if child_ent is None:
                continue
            if isinstance(child_ent, VSL_PluginParam):
                plugin_params.append(child_ent)
        return plugin_params
    
    def _affect_scene_object(self, exec_context, scene_object):
        params = self._get_exposable_params(scene_object)
        for name, value in self.get_user_params().items():
            if name == '__vsl_scene':
                continue

            if isinstance(value, basestring) and value.startswith('@'):
                exec_context.debug_log('path evaluation')
                entity_path, param_name = os.path.splitext(value[1:])

                if not param_name:
                    param_name = name
                else:
                    param_name = param_name[1:]

                item = self.get_entity_from_path(exec_context.app, entity_path)
                item_params = item.get_params()
                item_params.update(item.get_user_params())

                value = item_params[param_name]
                exec_context.debug_log('%s.%s evaluation success', entity_path, param_name)
            
            exec_context.debug_log('%s: %r'%(name, value))
            try:
                plugin, exposed_param_name, orig_value = params[name]
            except KeyError:
                exec_context.debug_log('Skipped un-recognized param %r'%(name,))
                continue
            self.set_vray_param(exec_context, plugin, exposed_param_name, value)
        
        plugin_params = self._get_plugin_param_entities(exec_context)
        scene = scene_object.scene()
        for pp in plugin_params:
            pp.affect_scene(exec_context, scene)
            
    def get_material_plugin(self, cook_context):
        # Max patch.
        # We need to rebuild the scene to launch IPR
        if self._material is None:
            self._material = self.create_plugin(cook_context)
        elif self._material:
            get_material = cook_context.get_vray().utils.findByName(self._material.name())
            if len(get_material) == 0:
                self._material = self.create_plugin(cook_context)
        return self._material

    def after_material_assigned(self, exec_context, material, node_plugin):
        '''
        This is called by the ShaderAssign entity each time it
        assigns the material (returned by self.get_material_plugin())
        to a node.
        We use it as a chance to assign the corresponding displacement
        texture and apply the SmoothedMesh parameters.
        '''
        with exec_context.log_section('Applying VSL Corresponding displacement'):
            scenes = self._get_scenes(exec_context)
            vsl_scene_name = self._get_vsl_scene_name()
            infos = scenes.scene_infos(vsl_scene_name)
            displacement_name = infos.get('displacement_name', None)
            if displacement_name is None:
                return
            try:
                displacement_scene = scenes.get_scene(displacement_name)
            except KeyError:
                exec_context.log('Could not find Associated displacement scene %r'%(displacement_scene,))
                return
            
            displacement_info = scenes.scene_infos(displacement_name)
            smoothed_mesh_params = displacement_info.get('smoothed_mesh_params', {})
            displacement_so = displacement_scene[displacement_name] # dont ask...
            
            self.create_and_assign_displacement(exec_context, node_plugin, displacement_so, smoothed_mesh_params)
        
    def create_and_assign_displacement(self, exec_context, node_plugin, displacement_so, smooth_mesh_params):
        prefix = self._get_plugin_prefix()
        vray = exec_context.get_vray()
        displacement_plugin = displacement_so.create(prefix, vray)
        
        self.assign_displacement_plugin(exec_context, node_plugin, displacement_plugin, smooth_mesh_params)
    
    def assign_displacement_plugin(self, exec_context, node_plugin, displacement_plugin, smoothed_mesh_params):
        vray = exec_context.get_vray()
        with exec_context.log_section('Assigning Displacement'):
            geom = node_plugin.get('geometry')
            if geom.type() != 'GeomStaticSmoothedMesh':
                exec_context.debug_log('Geometry in not SmoothedMesh, creating the SmoothedMesh plugin')
                smoothed_mesh_name = node_plugin.name()+'@_VSL_DISPLACEMENT_'
                smoothed_mesh = vray.utils.create('GeomStaticSmoothedMesh', smoothed_mesh_name)
                smoothed_mesh.set('mesh', geom)
                node_plugin.set('geometry', smoothed_mesh)
            else:
                exec_context.debug_log('Geometry already has SmoothedMesh...')
                smoothed_mesh = geom
            
            with exec_context.log_section('Configuring SmoothedMesh'):
                for name, _value in smoothed_mesh_params.items():
                    try:
                        value = _value.to_vray('', vray)
                    except Exception:
                        value = _value
                    smoothed_mesh.set(name, value)

            smoothed_mesh.set('displacement_tex_float', displacement_plugin)


@VSLFactory.register
class VSL_Displacement(GeomWithTargets, VSL_Plugin_MIXIN):

    def __init__(self, *args, **kwargs):
        super(VSL_Displacement, self).__init__(*args, **kwargs)
        self._displacement = None

    @Util.maya_exec_name
    def show_scene(self, exec_context):
        self._show_scene(exec_context)

    targets = Param('VSL')

    def _assign_displacement(self, plugin, material, cook_context):
        if plugin.type() == 'Node':
            vray = cook_context.get_vray()

            try:
                vsl_scene_name = self._get_vsl_scene_name()
                scenes = self._get_scenes(cook_context)
            except:
                raise Exception(
                    'Could not use "VSL" pattern keyword: the shader %r does not seems to be a VSL_Material' % (
                        self.eid,)
                )
            smoothed_mesh_params = scenes.scene_infos(vsl_scene_name).get('smoothed_mesh_params', [])

            geometry = plugin.get('geometry')
            if geometry.type() != 'GeomStaticSmoothedMesh':
                cook_context.debug_log('Geometry in not SmoothedMesh, creating the SmoothedMesh plugin')
                smoothed_mesh_name = plugin.name() + '@_VSL_DISPLACEMENT_'
                smoothed_mesh = vray.utils.create('GeomStaticSmoothedMesh', smoothed_mesh_name)
                smoothed_mesh.set('mesh', geometry)
                plugin.set('geometry', smoothed_mesh)
            else:
                cook_context.debug_log('Geometry already has SmoothedMesh...')
                smoothed_mesh = geometry

            for name, _value in smoothed_mesh_params.items():
                try:
                    value = _value.to_vray('', vray)
                except Exception:
                    value = _value
                smoothed_mesh.set(name, value)

            smoothed_mesh.set('displacement_tex_float', material)

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Failing...')
            raise Exception('No material found for %s %r' % (self.__class__.__name__, self.eid))

        if targets.strip() == 'VSL':
            plugins = self._get_target_plugins_from_vsl(cook_context)
        else:
            plugins = self.get_nodes_from_pattern(cook_context, targets)

        if plugins:
            displacement = self.get_displacement_plugin(cook_context)
            if displacement is None:
                cook_context.log('No displacement found. Failing...')
                return

            cook_context.log('displacement found: %r %r', displacement.type(), displacement.name())

            with cook_context.log_section('Setting displacement on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    self._assign_displacement(node_plugin, displacement, cook_context)
        else:
            cook_context.log('No target nodes found. Failing...')

    def _get_target_plugins_from_vsl(self, cook_context):
        with cook_context.log_section('Finding target nodes using VSL stored assignations'):
            shader_ent = self
            try:
                vsl_scene_name = shader_ent._get_vsl_scene_name()
                scenes = shader_ent._get_scenes(cook_context)
            except:
                raise Exception(
                    'Could not use "VSL" pattern keyword: the shader %r does not seems to be a VSL_Material' % (
                        shader_ent.eid,)
                )
            assigned_node_names = scenes.scene_infos(vsl_scene_name).get('assigned_nodes', [])
            with cook_context.log_section('Searching %d nodes in this scene' % (len(assigned_node_names),)):
                nodes_to_affect = []
                all_nodes = cook_context.get_vray().utils.findByType('Node')
                for assigned_name in assigned_node_names:
                    found = False
                    with cook_context.log_section(assigned_name):
                        for node in all_nodes:
                            if node.name().endswith(assigned_name):
                                nodes_to_affect.append(node)
                                found = True
                        if not found:
                            cook_context.log('Cannot find any node for %r' % assigned_name)
        return nodes_to_affect

    def _affect_scene_object(self, exec_context, scene_object):
        pass

    def get_displacement_plugin(self, cook_context):
        if self._displacement is None:
            self._displacement = self.create_plugin(cook_context)
        elif self._displacement:
            displacements = cook_context.get_vray().utils.findByName(self._displacement.name())
            if len(displacements) == 0:
                self._displacement = self.create_plugin(cook_context)
        return self._displacement
