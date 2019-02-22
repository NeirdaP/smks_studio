
import fnmatch, os

from ..._base_entities import Settings, Shader, Render, Util, Param, ChoiceParam
from ..factory import VSLFactory

#from ...value_types import AColor, Color, Transform, Matrix, Vector
from ... import value_types

from ....pyvrscene.scene import SceneCollection#, VRSceneObject, VRSceneObjectOutput
from ....pyvrscene import values
from ....pyvrscene.vray_loader import load_plugin

from slop.app.input import Input
from vrak.pyvrscene.values import PluginRef

@VSLFactory.register
class VSL_Export(Render):
    
    vsl_path = Param()
    material_shape_pattern = Param('*')
    settings_pattern = Param('')
    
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
            print('VSL Export: Node Editor Tools already installed...')
            return

        print('VSL Export: Installing Node Editor Tools...')
        def VSL_addCustomNodeItemMenus(ned, node):
            from . import maya_node_editor_tools
            reload(maya_node_editor_tools)
            maya_node_editor_tools.addCustomNodeItemMenus(ned, node)
            return orig_menu(ned, node)
        VSL_addCustomNodeItemMenus._hacked_by_VSL_Export = True
        VSL_addCustomNodeItemMenus._hacked_VSL_Export_orig_menu = orig_menu
        nem._addCustomNodeItemMenus = VSL_addCustomNodeItemMenus

        print('VSL Export: Node Editor Tools installed.')
    
    def get_report(self, app):
        report = super(VSL_Export, self).get_report(app)
        report += '<br><pre>'
        report += '\nThis Renderer will export Materials and Settings to the file specified in the vsl_path property.\n'
        report += 'Use the material_shape_pattern property to select which shape will have its material exported (you can use Selectors here!)\n'
        report += 'Use the settings_pattern property to select which settings nodes to export. Leave empty for "all settings"\n'
        report += '</pre><br>'
        return report
    
    def _confirm(self, exec_context, message):
        inputs = Input('Export to VSL')
        inputs.add_text(message)
        inputs.add_button('Yes', 1)
        inputs.add_button('No', 0)
        inputs = exec_context.get_inputs(inputs)
        print('---->', inputs.result)
        return inputs.result == 1

    def _kill_render(self, exec_context):
        exec_context.log('VSL Export Done. Killing render...')
        vray = exec_context.get_vray()
        nodes = vray.utils.findByType('Node')
        for node in nodes:
            vray.utils.delete(node)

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
        self._collect_materials(exec_context, scenes, str(self.material_shape_pattern))
        self._collect_settings(exec_context, scenes, str(self.settings_pattern))
        self._save_vsl(exec_context, scenes, vsl_path)
        self._kill_render(exec_context)
    
    def _get_material_export_nodes(self, exec_context, node_name_pattern):
        if not node_name_pattern:
            exec_context.log('No material_shape_pattern set. Material export skipped...')
            return []
        
        with exec_context.log_section('Finding node for material export.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(node_name_pattern)
            for pattern in patterns:
                matching_nodes = []
                with exec_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(exec_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(exec_context)
                        exec_context.log('%i nodes found'%(len(matching_nodes),))
                    else:
                        if nodes is None:
                            nodes = exec_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                        exec_context.log('%i nodes found'%(len(matching_nodes),))
                    if exec_context.verbose():
                        for node in matching_nodes:
                            exec_context.debug_log(node.name())
                plugins.extend(matching_nodes)
            return plugins 
        
    def _collect_materials(self, exec_context, scenes, node_name_pattern):
        with exec_context.log_section('Exporting Material to VSL'):
            
            vray = exec_context.get_vray()
            
            nodes = self._get_material_export_nodes(exec_context, node_name_pattern)
            for node in nodes:                
                material = node.get('material')
                if material is None:
                    exec_context.log('Skipping node w/o material %r'%(node.name(),)) 
                    continue
                
                if scenes.has_scene(material.name()):
                    scenes.scene_infos(material.name())['assigned_nodes'].append(node.name())
                    continue

                displacement_name = None
                smooth_geom = node.get('geometry')
                if smooth_geom.type() == 'GeomStaticSmoothedMesh':
                    displacement_tex_float = smooth_geom.get('displacement_tex_float')
                    if displacement_tex_float is not None:
                        displacement_name = displacement_tex_float.name()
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
                        with exec_context.log_section('Converting Displacement for '+node.name()):
                            displacement_scene = scenes.create_scene(
                                displacement_name,
                                master_material=material.name(),
                                scene_type='displacement_tex',
                                smoothed_mesh_params=params,
                            )
                            load_plugin(vray, displacement_scene, displacement_tex_float)
                        
                with exec_context.log_section('Converting Material from node %s'%(node.name(),)):
                    scene = scenes.create_scene(
                        material.name(), 
                        assigned_nodes=[node.name()],
                        material_name=material.name(),
                        displacement_name=displacement_name,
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
                    exec_context.log('Converting Setting from node %s'%(node.name(),))
                    load_plugin(vray, scene, node)

    def _save_vsl(self, exec_context, scenes, vsl_path):
        #print scenes.to_script()
        
        inputs = Input('Export to VSL')
        inputs.add_field('Materials', 'select_one', scenes.scene_names(scene_type='materials'))
        inputs.add_field('Settings', 'select_one', scenes.scene_names(scene_type='settings'))
        inputs.add_text('VSL path: %s'%(vsl_path,))
        inputs.add_button('Save VSL file', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        if not os.path.exists(os.path.dirname(vsl_path)):
            os.makedirs(os.path.dirname(vsl_path))
            
        with open(vsl_path, 'w') as fh:
            fh.write(scenes.to_script())
            
    
@VSLFactory.register
class VSL_Load(Util):
    
    vsl_path = Param()
    
    def __init__(self, *args, **kwargs):
        super(VSL_Load, self).__init__(*args, **kwargs)
        self._scenes_cache = None
        
    def _get_scenes(self, exec_context):
        vsl_path = str(self.vsl_path or '')
        with exec_context.log_section('Loading VSL File %r'%(vsl_path,)):
            if not os.path.exists(vsl_path):
                exec_context.log('VSL file not found :/ Failing.')
                raise Exception('VSL file not found: %r'%(vsl_path,))
            try:
                with open(vsl_path, 'r') as fh:
                    script = fh.read()
            except Exception as err:
                raise Exception('Could not read vsl file: %s'%(err,))
            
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
        inputs = Input('Load Setting')
        inputs.add_field('Settings', 'select_list', scenes.scene_names(scene_type='settings'))
        inputs.add_field('Expose All Params', 'bool', False)
        inputs.add_button('Load', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        expose_all_params = inputs.get_value('Expose All Params')
        settings_scene_names = inputs.get_value('Settings')
        for scene_name in settings_scene_names:
            self.add_setting(exec_context, scenes, scene_name, expose_all_params)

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
        inputs = Input('Load Material')
        inputs.add_field('Materials', 'select_list', scenes.scene_names(scene_type='materials'))
        inputs.add_button('Load', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        material_scene_names = inputs.get_value('Materials')
        for scene_name in material_scene_names:
            self.add_material(exec_context, scenes, scene_name)
    
    def add_material(self, exec_context, scenes, scene_name):
        with exec_context.log_section('Loading Material %r'%(scene_name,)):
            ename = scene_name.split('@',1)[0]
            eid = self.eid+'/'+ename
            app = exec_context.app
            app.cmds.item.change_kind(eid, [], None, 'VSL_Material')
            app.cmds.item.set_properties(eid, [], __vsl_scene=scene_name)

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
        scenes = self._get_scenes(exec_context)
        
        vsl_scene_name = self._get_vsl_scene_name()
                
        scene = scenes.get_scene(vsl_scene_name)
        return scene[vsl_scene_name]
    
    def _affect_scene_object(self, exec_context, scene_object):
        raise NotImplementedError()
    
    def create_plugin(self, exec_context):
        with exec_context.log_section(self.__class__.__name__+' '+self.eid):
            so = self._get_scene_object(exec_context)
            with exec_context.log_section('Affecting Original scene with options'):
                self._affect_scene_object(exec_context, so)
            
            vray = exec_context.get_vray()
            prefix = self._get_plugin_prefix()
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
        for name, value in self.get_user_params().iteritems():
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
                    plugin.set(n, v)
                except Exception as err:
                    exec_context.log('Error setting param %s=%r (%s)'%(n, v, err))
                else:
                    exec_context.log('%s=%r'%(n, v))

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
            Input.message_box(exec_context.app, 'Create Shading From Hypershade',
                              'Cannot find any material with name %r' % material_name)
            return
        maya.cmds.select(material_name)

    @Util.exec_name
    def create_VSL_shading(self, exec_context):
        with exec_context.log_section('Creating ShaderAssign'):
            app = exec_context.app
            path = self.eid

            # Create the ShaderAssign and the Selector:
            parent_path, name = path.rsplit('/', 1)
            assigner = self.create_vsl_assign(app, parent_path)
            app.cmds.ctrl.opinions.refresh(assigner, [path, assigner])
            app.cmds.ctrl.scenes.refresh(assigner, [path, assigner])

    @Util.maya_exec_name
    def create_VSL_shading_from_hypershade(self, exec_context):
        try:
            import maya
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        if not exec_context:
            raise RuntimeError("You should use this function with an ExecContext")

        vray_attribute = self.select_user_attribute(maya, exec_context)

        if vray_attribute is None:
            return

        app = exec_context.app
        path = self.eid
        parent_path, material_name = path.rsplit('/', 1)

        if not maya.cmds.objExists(material_name):
            Input.message_box(exec_context.app, 'Create Shading From Hypershade',
                              'Cannot find any material with name %r' % material_name)
            return

        objects = self.get_assigned(maya, app, material_name)
        if not objects:
            return

        object_patterns = []
        for maya_object in objects:
            object_patterns.append('*%s*' % maya.cmds.ls(maya_object, sn=True)[0].rsplit(':', 1)[0])
        if vray_attribute:
            to_change = self.check_vray_attributes(maya, objects, vray_attribute)
            if to_change:
                if not self.update_vray_attributes(maya, exec_context, to_change, vray_attribute):
                    return

        if vray_attribute:
            pattern = '$%s*' % vray_attribute + ' and (%s)' % ' or '.join(object_patterns)
        else:
            pattern = ' or '.join(object_patterns)
        assigner = self._create_selector(app, parent_path, pattern)
        app.cmds.ctrl.opinions.refresh(path, [parent_path, assigner])
        app.cmds.ctrl.scenes.refresh(path, [parent_path, assigner])

    def get_all_user_attributes(self, maya):
        list_usr_attr = []

        for node in maya.cmds.ls(shapes=True, transforms=True):
            try:
                usr_attr = maya.cmds.getAttr(node + '.vrayUserAttributes')
                if not usr_attr:
                    continue
                if not usr_attr.endswith("=sel"):
                    maya.cmds.setAttr(node + '.vrayUserAttributes', usr_attr + '=sel', type='string')
                    list_usr_attr.append(usr_attr)
                else:
                    list_usr_attr.append(usr_attr.rsplit('=', 1)[0])
            except ValueError:
                pass
        return list_usr_attr

    def select_user_attribute(self, maya, exec_context):
        list_usr_attr = self.get_all_user_attributes(maya)

        inputs = Input('Create Shading From Hypershade')

        inputs.add_field('VRAY attribute to match', 'select_one', set(list_usr_attr))
        inputs.add_text('Or')
        inputs.add_field('New VRAY attribute to match', 'string')

        inputs.add_button('Cancel', 0)
        inputs.add_button('Run', 1)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return None

        attribute = inputs.get_value('New VRAY attribute to match') or inputs.get_value('VRAY attribute to match') or ''
        return attribute.strip()

    def get_assigned(self, maya, app, material_name):
        maya.cmds.hyperShade(objects=material_name)
        objects = maya.cmds.ls(selection=True)
        if not objects:
            Input.message_box(app, 'Create Shading From Hypershade',
                              'Cannot find any object with shader %r' % material_name)
        return objects

    class _SelectionParent:

        def __init__(self, maya, path):
            self.path = path
            self.children = []
            self.attributes = set()
            parents = [path]
            while parents:
                for parent in parents:
                    try:
                        attribute = maya.cmds.getAttr('%s.vrayUserAttributes' % parent)
                        self.attributes.add(attribute.rsplit('=', 1)[0])
                    except ValueError:
                        pass
                parents = (maya.cmds.listRelatives(parents, fullPath=True, parent=True) or [])

        def add_child(self, child):
            self.children.append(child)

    def check_vray_attributes(self, maya, objects, pattern):
        to_change = []
        parents = dict()
        for maya_object in objects:
            parent = maya.cmds.listRelatives(maya_object, fullPath=True, parent=True) or []
            if parent:
                parent = parent[0]
            else:
                parent = maya_object

            parent_short_name = maya.cmds.ls(parent, sn=True)[0].rsplit(':', 1)[0]
            if parent_short_name not in parents:
                parents[parent_short_name] = self._SelectionParent(maya, parent)
            parents[parent_short_name].add_child(maya_object)

        for parent in parents.values():
            if all([pattern != p_attribute for p_attribute in parent.attributes]):
                for child in parent.children:
                    try:
                        if pattern != maya.cmds.getAttr('%s.vrayUserAttributes' % child):
                            to_change.append(child)
                    except ValueError:
                        print "NOT ATTRIBUTES FOUND"
                        to_change.append(child)
        return to_change

    def update_vray_attributes(self, maya, exec_context, objects, vray_attribute):
        inputs = Input('Create Shading From Hypershade')
        inputs.add_text('These objects does not have vray attributes containing %r:' % vray_attribute)
        for maya_object in objects:
            inputs.add_text(' - ' + maya_object)
        inputs.add_text('Should we change their attributes ?')
        inputs.add_button('Cancel', 0)
        inputs.add_button('Skip', 1)
        inputs.add_button('Modify Their Attributes', 2)
        inputs.add_button('Modify Parent Attributes', 3)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return False
        if inputs.result == 2:
            for maya_object in objects:
                maya.cmds.vray('addAttributesFromGroup', maya_object, "vray_user_attributes", 1)
                maya.cmds.setAttr(maya_object + '.vrayUserAttributes', vray_attribute + '=sel', type='string')
        elif inputs.result == 3:
            for maya_object in objects:
                parent = maya.cmds.listRelatives(maya_object, fullPath=True, parent=True) or []
                if parent:
                    parent = parent[0]
                else:
                    parent = maya_object
                maya.cmds.vray('addAttributesFromGroup', parent, "vray_user_attributes", 1)
                maya.cmds.setAttr(parent + '.vrayUserAttributes', vray_attribute + '=sel', type='string')
        return True

    def _follow_exposed_param(self, plugin, param, value):
        try:
            connected_plugin = value.to_plugin()
        except AttributeError:
            return plugin, param, value
        try:
            bitmap_connection = connected_plugin.get('bitmap')
        except:
            # cant handle this :/
            print('===FOLLOW EXPO PARAM FAIL===', plugin.plugin_name(), param, '->', connected_plugin.plugin_name())
            print('(only place2DTexture allowed here...)')
            #import traceback
            #traceback.print_exc()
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
                print('! WARNING !<')
                print('! WARNING ! Param with invalid exposition name %r (skipped)'%(expo_name,))
                print('! WARNING !>')
                print('TRACE:')
                import traceback
                traceback.print_exc()
                continue
            if expo_name in params:
                print('! WARNING !<')
                print('! WARNING ! Several Param with exposition name %r'%(expo_name,))
                print('! WARNING !>')
            plugin, exposed_param_name, value = self._follow_exposed_param(plugin, exposed_param_name, value)
            if plugin is not None:
                params[expo_name] = (plugin, exposed_param_name, value)
        return params

    def create_vsl_assign(self, app, path):
        parent_path, name = self.eid.rsplit('/', 1)
        assigner = '/'.join((path, name + 'Assign'))
        app.cmds.item.change_kind(assigner, [], None, 'ShaderAssign')

        # Connect the shader with the ShaderAssign
        app.cmds.item.set_properties(assigner, [],
                                     targets='VSL',
                                     shader=os.path.relpath(self.eid, assigner).replace('\\', '/'))
        return assigner

    @Util.maya_exec_name
    def expose_param(self, exec_context):
        self.do_expose_param(exec_context)
    
    def do_expose_param(self, exec_context):
        so = self._get_scene_object(exec_context)
        params = self._get_exposable_params(so)
        display = sorted(params.keys()) 
        inputs = Input('Expose Material Param')
        inputs.add_text('%i param(s) found. Select the ones to expose:'%(len(params),))
        inputs.add_field('Params', 'select_list', display)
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
            print('EXPOSING PARAM', self.eid, param_name, value)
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
        inputs = Input('Expose Extra Param')
        inputs.add_text('Select a Plugin to expose:')
        inputs.add_field('Plugin', 'select_one', display)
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
        inputs = Input('Expose Extra Param')
        inputs.add_text('Select a Parameters to expose:')
        inputs.add_field('Parameters', 'select_list', display)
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
            print('EXPOSING EXTRA PARAM', self.eid, plugin.plugin_name(), param_name, value)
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
        for name, value in self.get_user_params().iteritems():
            if name == '__vsl_scene':
                continue

            if isinstance(value, basestring) and value.startswith('@'):
                exec_context.log('path evaluation')
                entity_path, param_name = os.path.splitext(value[1:])

                if not param_name:
                    param_name = name
                else:
                    param_name = param_name[1:]

                item = self.get_entity_from_path(exec_context.app, entity_path)
                item_params = item.get_params()
                item_params.update(item.get_user_params())

                value = item_params[param_name]
                exec_context.log('%s.%s evaluation success', entity_path, param_name)
            
            exec_context.log('%s: %r'%(name, value))
            try:
                plugin, exposed_param_name, orig_value = params[name]
            except KeyError:
                exec_context.log('Skipped un-recognized param %r'%(name,))
                continue
            try:
                float(value)
            except:
                exec_context.log('Not a float (%r), trying to_vray() conversion'%(value,))
                try:
                    value = value.to_vray()
                except Exception as err:
                    exec_context.log('error converting to_vray() (%s), using straight value.'%(err,))
                    if 0:
                        import traceback
                        traceback.print_exc()
                else:
                    exec_context.log('value converted to_vray(): %r'%(value,))
            else:
                exec_context.log('float(able) value found %r: converting to color(v,0,0)'%(value,))
                value = exec_context.get_vray().utils.Color(value, 0, 0)

            plugin.set(exposed_param_name, value)
        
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
            print(get_material)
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
                exec_context.log('No associated displacement scene...')
                return
            try:
                displacement_scene = scenes.get_scene(displacement_name)
            except KeyError:
                exec_context.log('Could not find Associated displacement scene %r'%(displacement_scene,))
                return
            
            displacement_info = scenes.scene_infos(displacement_name)
            smoothed_mesh_params = displacement_info.get('smoothed_mesh_params', {})
            exec_context.log('Found SmoothedMesh params: %r'%(smoothed_mesh_params))
            displacement_so = displacement_scene[displacement_name] # dont ask...
            
            self.create_and_assign_displacement(exec_context, node_plugin, displacement_so, smoothed_mesh_params)
        
    def create_and_assign_displacement(self, exec_context, node_plugin, displacement_so, smooth_mesh_params):
        print('--------!!!')
        print('--------!!!', displacement_so._created_plugins)
        print('--------!!!')
        prefix = self._get_plugin_prefix()
        exec_context.log('Creating Displacement Network (%s)'%(prefix,))
        vray = exec_context.get_vray()
        displacement_plugin = displacement_so.create(prefix, vray)
        
        self.assign_displacement_plugin(exec_context, node_plugin, displacement_plugin, smooth_mesh_params)
    
    def assign_displacement_plugin(self, exec_context, node_plugin, displacement_plugin, smoothed_mesh_params):
        vray = exec_context.get_vray()
        with exec_context.log_section('Assigning Displacement'):
            geom = node_plugin.get('geometry')
            if geom.type() != 'GeomStaticSmoothedMesh':
                exec_context.log('Geometry in not SmoothedMesh, creating the SmoothedMesh plugin')
                smoothed_mesh_name = node_plugin.name()+'@_VSL_DISPLACEMENT_'
                smoothed_mesh = vray.utils.create('GeomStaticSmoothedMesh', smoothed_mesh_name)
                smoothed_mesh.set('mesh', geom)
                node_plugin.set('geometry', smoothed_mesh)
            else:
                exec_context.log('Geometry already has SmoothedMesh...')
                smoothed_mesh = geom
            
            with exec_context.log_section('Configuring SmoothedMesh'):
                for name, _value in smoothed_mesh_params.items():
                    try:
                        value = _value.to_vray('', vray)
                    except Exception as err:
                        value = _value
                    exec_context.log('%s = %r' % (name, value))
                    smoothed_mesh.set(name, value)

            exec_context.log('Using VSL Displacement Texture: %r' % (displacement_plugin,))
            smoothed_mesh.set('displacement_tex_float', displacement_plugin)
        
        