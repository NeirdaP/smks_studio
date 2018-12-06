'''



'''
import fnmatch
import hashlib
import random 

from slop.app.input import Input

from .._base_entities import Geom, Light, Shader, Util
from .._base_entities import Param, ChoiceParam, BoolParam

from .factory import VRAKToolsFactory
from ..value_types import AColor, Color, Transform, Matrix, Vector

from . import shaders   # needed to declare the entity types in the factories
from . import shadnet   # needed to declare the entity types in the factories
from . import group     # needed to declare the entity types in the factories
from . import lights    # needed to declare the entity types in the factories
from . import environment # needed to declare the entity types in the factories
from . import render    # needed to declare the entity types in the factories
from . import selectors # needed to declare the entity types in the factories
from . import alembic   # needed to declare the entity types in the factories
from . import yeti      # needed to declare the entity types in the factories
from . import vsl       # needed to declare the entity types in the factories

@VRAKToolsFactory.register
class ShaderAssign(Geom):
    targets = Param()
    shader = Param()

    @Geom.exec_name
    def _on_create(self, exec_context):
        self.create_both(exec_context)
        
    @Geom.exec_name
    def create_both(self, exec_context):
        self.create_selector(exec_context)
        self.create_shader(exec_context)
    
    @Geom.exec_name
    def create_selector(self, exec_context):
        with exec_context.log_section('Creating Selector'):
            app = exec_context.app
            path = self.eid
            
            inputs = Input('Create Selector')
            inputs.add_field('Selector patterns', 'str', str(self.targets))
            inputs.add_button('Create and Connect', 1)
            inputs.add_button('Cancel', 0)
            inputs = exec_context.get_inputs(inputs)
            if not inputs.result:
                return
            targets = inputs.get_value('Selector patterns')
            
            # Create the selector:
            selector_path = path+'/Shapes'
            app.cmds.item.change_kind(selector_path, [], None, 'Selector')
            app.cmds.item.set_properties(selector_path, [], patterns=targets)
                
            # Use the selector
            app.cmds.item.set_properties(path, [], targets='@'+selector_path)

    @Geom.exec_name
    def create_shader(self, exec_context):
        with exec_context.log_section('Creating Shader'):
            app = exec_context.app
            path = self.eid
            
            inputs = Input('Create Shader')
            inputs.add_field('Shader Name', 'str', 'Mtl')
            inputs.add_button('Create and Connect', 1)
            inputs.add_button('Cancel', 0)
            inputs = exec_context.get_inputs(inputs)
            if not inputs.result:
                return
            shader_name = inputs.get_value('Shader Name')
            
            # Create the selector:
            shader_path = path+'/'+shader_name
            app.cmds.item.change_kind(shader_path, [], None, 'BasicShader')
                
            # Use the selector
            app.cmds.item.set_properties(path, [], shader='./'+shader_name)

    def get_report(self, app):
        report = super(ShaderAssign, self).get_report(app)
        report += '<br>'.join((
            'Assigns shader to a list of nodes.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            'If the <b>targets</b> parameter has the value "VSL", the connected shader must be an VSL_Material and the VSL info '
            'will be used to automatically assign it.'
            '',
            'If the affected node has a MtlWrapper or a MtlRenderStat node attached, those are kept.'
        ))
        return report
    
    def _get_shader_entity(self, cook_context):
        ref = self.shader
        if not ref:
            return None

        path = str(ref)
        if cook_context is not None:
            cook_context.log('Looking for Shader Entity %r', path)
        else:
            print ('#-------- Looking for Shader Entity %r' % (path,))
            
        try:
            shader = self.get_entity_from_path(cook_context.app, path)
        except self._scene.UnknownEntity, err:
            raise Exception('Could not find an entity from path %r. (%s)'%(ref, err))

        if cook_context is None:
            # this occurs when building entity report
            # when only check it has the callable we would use
            try:
                ok = callable(shader.get_material_plugin)
            except AttributeError, err:
                raise Exception('The entity %r does not have a get_material_plugin() method (%s).'%(shader, err))
            else:
                if not ok:
                    raise Exception('The entity %r does not have a get_material_plugin() method.'%(shader,))
            return '...' # return a positive match
        
        return shader
    
    def _get_shader_and_material(self, cook_context):
        shader = self._get_shader_entity(cook_context)
        if cook_context is None:
            return shader, None # so ugly I won't explain it :/
        
        try:
            material = shader.get_material_plugin(cook_context)
        except AttributeError, err:
#            import traceback
#            traceback.print_exc()
            raise Exception('There was an error in the get_material_plugin() method or %r (%s).'%(shader, err))
        
        return shader, material

    def _filter_nodes(self, nodes, pattern):
        return [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
    
    def _assign_material(self, plugin, material):
        if plugin.type() == 'Node':
            connected = plugin.get('material')
            connected_type = connected and connected.type()
            if connected_type != material.type() and connected_type in ('MtlRenderStats', 'MtlWrapper'):
                self._assign_material(connected, material)
            else:
                plugin.set('material', material)
        
        elif plugin.type() == 'MtlRenderStats':
            connected = plugin.get('base_mtl')
            connected_type = connected and connected.type()
            if connected_type != material.type() and connected_type in ('MtlRenderStats', 'MtlWrapper'):
                self._assign_material(connected, material)
            else:
                plugin.set('base_mtl', material)

        elif plugin.type() == 'MtlWrapper':
            connected = plugin.get('base_material')
            connected_type = connected and connected.type()
            if connected_type != material.type() and connected_type in ('MtlRenderStats', 'MtlWrapper'):
                self._assign_material(connected, material)
            else:
                plugin.set('base_material', material)
        
        else:
            raise Exception(
                'Could not connect material %r to plugin %r (not a Node, MtlRenderStats or MtlWrapper)'%(
                    material.name(),
                    plugin.name(),
                )
            )

    def pre_cook(self, cook_context):
        '''
        Since the shader entity may not be part of the render entities pattern, ou pre-cook needs to 
        pre-cook the shader (so that plugin caches are correctly cleared between renders).
        '''
        shader = self._get_shader_entity(cook_context)
        shader.pre_cook(cook_context)
        
    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Failing...')
            raise Exception('No material found for %s %r'%(self.__class__.__name__, self.eid))
        
        if targets.strip() == 'VSL':
            plugins = self._get_target_plugins_from_vsl(cook_context)
        else:
            plugins = self._get_target_plugins_from_pattern(cook_context, targets)
           
        if plugins:
            shader_ent, material = self._get_shader_and_material(cook_context)
            if material is None:
                cook_context.log('No material found. Failing...')
                raise Exception('No material found for %s %r'%(self.__class__.__name__, self.eid))
            
            cook_context.log('Material found: %r %r', material.type(), material.name())
            
            with cook_context.log_section('Setting material on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    self._assign_material(node_plugin, material)
                    #
                    # VSL Shaders need this call to assign the displacement
                    # corresponding with the material.
                    # Other Shaders probably dont have the after_material_assigned()
                    # method so:
                    try:
                        callback = shader_ent.after_material_assigned
                    except AttributeError:
                        pass
                    else:
                        callback(cook_context, material, node_plugin)
                        
        else:
            cook_context.log('No target node found for shader %r', self.shader)

    def _get_target_plugins_from_vsl(self, cook_context):
        with cook_context.log_section('Finding target nodes using VSL stored assignations'):
            shader_ent = self._get_shader_entity(cook_context)
            try:
                vsl_scene_name = shader_ent._get_vsl_scene_name()
                scenes = shader_ent._get_scenes(cook_context)
            except:
                raise Exception(
                    'Could not use "VSL" pattern keyword: the shader %r does not seems to be a VSL_Material'%(shader_ent.eid,)
                )
            assigned_node_names = scenes.scene_infos(vsl_scene_name).get('assigned_nodes', [])
            with cook_context.log_section('Found %i nodes in VSL assignations, looking for match in this scene'%(len(assigned_node_names),)):
                nodes_to_affect = []
                all_nodes = cook_context.get_vray().utils.findByType('Node')
                for assigned_name in assigned_node_names:
                    found = False
                    with cook_context.log_section(assigned_name):
                        for node in all_nodes:
                            if node.name().endswith(assigned_name):
                                nodes_to_affect.append(node)
                                cook_context.log('-> %r matches.'%(node.name(),))
                                found = True
                        if not found:
                            cook_context.log('!!! NO MATCH FOUND IN CURRENT SCENE :/')
                        
        return nodes_to_affect
    
    def _get_target_plugins_from_pattern(self, cook_context, targets):
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
        return plugins
 
@VRAKToolsFactory.register
class ShapesDelete(Geom):
    targets = Param()

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return
        
        #TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!        
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
           
        if plugins:
            with cook_context.log_section('Deleting %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        cook_context.get_vray().utils.delete(node_plugin.name())
                    except Exception as err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
        else:
            cook_context.log('No target node found to delete.')


@VRAKToolsFactory.register
class SmoothedMesh(Geom):
    
    targets = Param()

    view_dep = Param(True)
    edge_length = Param(4)
    max_subdivs = Param(8)
    preserve_map_borders = Param(True)
    classic_catmark = Param(False)
    smooth_uv = Param()

    def get_report(self, app):
        report = super(SmoothedMesh, self).get_report(app)
        report += '<pre>smooth_uv : True = force smooth, False = force no smooth, anything else = do nothing</pre>'
        return report

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return
        
        #TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!        
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
           
        if plugins:
            with cook_context.log_section('Setting SmoothedMesh on %d nodes.', len(plugins)):
                for plugin in plugins:
                    self._insert_static_smoothed_mesh(
                        cook_context.get_vray(), plugin, 
                    )
        else:
            cook_context.log('No target node found to set render stats.')

    def _insert_static_smoothed_mesh(self, vray, node):
        mesh = node.get('geometry')
        if mesh is None:
            print("WARNING: inserting GeomStaticSmoothedMesh: No Mesh on %s %s"%(node.type(), node.name()))
            return
        elif mesh.type() == 'GeomStaticSmoothedMesh':
            ssm = mesh
        else:
            ssm = vray.utils.create('GeomStaticSmoothedMesh', mesh.name()+'_for_'+node.name()+'@subdivGeom_by_VRAK')
            ssm.set('mesh', mesh)
            node.set('geometry', ssm)

        for param_name, value in self.get_params().iteritems():
            if param_name in ('targets', 'smooth_uv'):
                continue
            try:
                value = value.to_vray()
            except:
                pass
            ssm.set(param_name, value)

        if self.smooth_uv in (True, False):
            ssm.get('mesh').set('smooth_uv', self.smooth_uv)

@VRAKToolsFactory.register
class ObjectProperties(Geom):
    
    targets = Param()

    generate_gi = Param(0.5)
    receive_gi = Param(1)
    generate_caustics = Param(1)
    receive_caustics = Param(1)
    alpha_contribution = Param(1)
    matte_surface = Param(0)
    shadows = Param(True)
    affect_alpha = Param(False)
    shadow_tint_color = Param(Color(0, 0, 0))
    shadow_brightness = Param(1)
    reflection_amount = Param(0)
    refraction_amount = Param(0)
    gi_amount = Param(1)
    no_gi_on_other_mattes = Param(True)
    matte_for_secondary_rays = Param(False)
    gi_surface_id = Param(0)
    gi_quality_multiplier = Param(1)
    generate_render_elements = Param(1)

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return
        
        #TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!        
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
           
        if plugins:
            with cook_context.log_section('Setting MtlWrapper on %d nodes.', len(plugins)):
                for plugin in plugins:
                    self._insert_mtl_wrapper(
                        cook_context.get_vray(), plugin, 
                    )
        else:
            cook_context.log('No target node found to set render stats.')

    def _insert_mtl_wrapper(self, vray, node):
        material = node.get('material')
        if material is None:
            print("WARNING: inserting MtlWrapper: No Material on %s %s"%(node.type(), node.name()))
            mtl_wrapper = vray.utils.create('MtlWrapper', 'NO_MATERIAL_for_'+node.name()+'@mtlwrapper_by_VRAK')
            node.set('material', mtl_wrapper)
        elif material.type() == 'MtlWrapper':
            mtl_wrapper = material
        else:
            mtl_wrapper = vray.utils.create('MtlWrapper', material.name()+'_for_'+node.name()+'@mtlwrapper_by_VRAK')
            mtl_wrapper.set('base_material', material)
            node.set('material', mtl_wrapper)

#        mtl_wrapper.set('generate_gi', self.generate_gi)
#        mtl_wrapper.set('receive_gi', self.receive_gi)
#        mtl_wrapper.set('generate_caustics', self.generate_caustics)
#        mtl_wrapper.set('receive_caustics', self.receive_caustics)
#        mtl_wrapper.set('alpha_contribution', self.alpha_contribution)
#        mtl_wrapper.set('matte_surface', self.matte_surface)
#        mtl_wrapper.set('shadows', self.shadows)
#        mtl_wrapper.set('affect_alpha', self.affect_alpha)
#        mtl_wrapper.set('shadow_tint_color', self.shadow_tint_color)
#        mtl_wrapper.set('shadow_brightness', self.shadow_brightness)
#        mtl_wrapper.set('reflection_amount', self.reflection_amount)
#        mtl_wrapper.set('refraction_amount', self.refraction_amount)
#        mtl_wrapper.set('gi_amount', self.gi_amount)
#        mtl_wrapper.set('no_gi_on_other_mattes', self.no_gi_on_other_mattes)
#        mtl_wrapper.set('matte_for_secondary_rays', self.matte_for_secondary_rays)
#        mtl_wrapper.set('gi_surface_id', self.gi_surface_id)
#        mtl_wrapper.set('gi_quality_multiplier', self.gi_quality_multiplier)
#        mtl_wrapper.set('generate_render_elements', self.generate_render_elements)
        for param_name, value in self.get_params().iteritems():
            if param_name == 'targets':
                continue
            try:
                value = value.to_vray()
            except:
                pass
            mtl_wrapper.set(param_name, value)

    @Geom.preset_name
    def matte_object(self, exec_context):
        return {
          'generate_gi':1,
          'receive_gi':1,
          'generate_caustics':1,
          'receive_caustics':1,
          'alpha_contribution':-1,
          'matte_surface':1,
          'shadows':1,
          'affect_alpha':1,
          'shadow_tint_color':Color(0, 0, 0),
          'shadow_brightness':1,
          'reflection_amount':0,
          'refraction_amount':0,
          'gi_amount':1,
          'no_gi_on_other_mattes':1,
          'matte_for_secondary_rays':0,
          'gi_surface_id':0,
          'gi_quality_multiplier':1,
          'generate_render_elements':1,
        }
        
    @Geom.preset_name
    def default(self, exec_context):
        return {
            'generate_gi':0.5,
            'receive_gi':1,
            'generate_caustics':1,
            'receive_caustics':1,
            'alpha_contribution':1,
            'matte_surface':0,
            'affect_alpha':False,
            'gi_surface_id':0,
            'gi_quality_multiplier':1,
            'generate_render_elements':1,
        }
        
@VRAKToolsFactory.register
class RenderStats(Geom):
    
    targets = Param()
    
    camera_visibility = Param(1)
    reflections_visibility = Param(1)
    refractions_visibility = Param(1)
    gi_visibility = Param(1)
    shadows_visibility = Param(1)
    shadows_receive=Param(1)
    
    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return
        
        #TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!        
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
           
        if plugins:
            with cook_context.log_section('Setting RenderStats on %d nodes.', len(plugins)):
                for plugin in plugins:
                    self._insert_render_stats(
                        cook_context, plugin, 
                        self.camera_visibility,
                        self.reflections_visibility,
                        self.refractions_visibility,
                        self.gi_visibility,
                        self.shadows_visibility,
                        self.shadows_receive,
                    )
        else:
            cook_context.log('No target node found to set render stats.')

    def _insert_render_stats(self, cook_context, node, camera_visibility, reflections_visibility, refractions_visibility, gi_visibility, shadows_visibility, shadows_receive):
        vray = cook_context.get_vray()
        material = node.get('material')
        if material is None:
            print("WARNING: inserting RenderStats: No Material on %s %s"%(node.type(), node.name()))
            render_stats = vray.utils.create('MtlRenderStats', 'NO_MATERIAL_for_'+node.name()+'@renderStats_by_VRAK')
            node.set('material', render_stats)
        elif material.type() == 'MtlRenderStats':
            render_stats = material
        else:
            render_stats = vray.utils.create('MtlRenderStats', material.name()+'_for_'+node.name()+'@renderStats_by_VRAK')
            render_stats.set('base_mtl', material)
            node.set('material', render_stats)
            
        render_stats.set('camera_visibility', camera_visibility)
        render_stats.set('reflections_visibility', reflections_visibility)
        render_stats.set('refractions_visibility', refractions_visibility)
        render_stats.set('gi_visibility', gi_visibility)
        render_stats.set('shadows_visibility', shadows_visibility)
        try:
            render_stats.set('shadows_receive', shadows_receive)
        except:
            cook_context.log('Skipping shadows_receive parameter (vray too old?)')

        
        
@VRAKToolsFactory.register
class MayaShapesOverride(Geom):
    patterns = Param('')
    enabled = BoolParam(True)
    shader = Param()

    def get_report(self, app):
        
        ret = [super(MayaShapesOverride, self).get_report(app)]
        ret.append(
            '<p>This Entity can override the behavior of a Shape found in the maya scene.<p><br>'
        )
        
        patterns = self._get_patterns(self.patterns)
        enabled_status = self.enabled and 'True: The shape may appear' or 'False: The shape will be skipped'
        try:
            self._get_material(None, app)
        except Exception as err:
            shader_status = '<font color=red>%s</font>'%(err,)
        else:
            shader_status = 'Found material at %r'%(self.shader,)
                
        ret.append(
            '<table border=1 cellpadding=2>'
            '<tr>'
                '<td align=right><b>Parameter</b></td>'
                '<td align=left><b>Effect</b></td>'
                '<td align=center><b>Current Value</b></td>'
            '</tr>'
            '<tr>'
                '<td>patterns</td>'
                '<td>'
                    'One or more patterns to select the shapes to affect.<br>'
                    'You can use * to match any characters or ? for a single character<br>'
                    'You can specify several patterns by separating each others by spaces.<br>'
                '</td>'
                '<td>%s</td>'
            '</tr>'
            '<tr>'
                '<td>enabled</td>'
                '<td>'
                    'The shape is removed from the render if this param is False.<br>'
                    '/!\ Turning it on does not change the visibility of the shape!.'
                '</td>'
                '<td>%s</td>'
            '</tr>'
            '<tr>'
                '<td>shader</td>'
                '<td>'
                    'Overrides the shader used by the shape with one defined in VRAK.<br>'
                    'The value must be a reference to an item which entity has a get_material_plugin() method.'
                '</td>'
                '<td>%s</td>'
            '</tr>'
            '</table>'%(
                ', '.join(patterns),
                enabled_status,
                shader_status,
            )
        )
        return '\n'.join(ret)
    
    def _get_material(self, cook_context, app=None):
        ref = self.shader
        if not ref:
            return None

        path = str(ref)
        if cook_context is not None:
            cook_context.log('Looking for Shader Entity %r', path)
        else:
            print('#-------- Looking for Shader Entity %r'%(path,))
            
        try:
            shader = self.get_entity_from_path(cook_context and cook_context.app or app, path)
        except self._scene.UnknownEntity, err:
            raise Exception('Could not find an entity from path %r. (%s)'%(ref, err))

        if cook_context is None:
            # this occurs when building entity report
            # when only check it has the callable we would use
            try:
                ok = callable(shader.get_material_plugin)
            except AttributeError, err:
                raise Exception('The entity %r does not have a get_material_plugin() method (%s).'%(shader, err))
            else:
                if not ok:
                    raise Exception('The entity %r does not have a get_material_plugin() method.'%(shader,))
            return # we don't return any value if its for the report... 
        
        try:
            material = shader.get_material_plugin(cook_context)
        except AttributeError, err:
            raise Exception('There was an error in the get_material_plugin() method or %r (%s).'%(shader, err))
        
        return material
    
    def cook(self, cook_context):
        patterns = self._get_patterns(self.patterns)
        cook_context.log('Looking for %r', patterns)
        
        if not self.enabled:
            kill_patterns = [ i+'*@node' for i in patterns ]
            for kill_pattern in kill_patterns:
                with cook_context.log_section('Not Enabled, killing all %r', kill_pattern):
                    for plugin in cook_context.get_vray().utils.findByName(kill_pattern):
                        cook_context.debug_log('Deleting %r', plugin.name()) 
                        cook_context.get_vray().utils.delete(plugin)

        else:
            material = self._get_material(cook_context)
            assign_patterns = [ i+'*@node' for i in patterns]
            if material is not None:
                with cook_context.log_section('Material %r found.', self.shader):
                    for assign_pattern in assign_patterns:
                        with cook_context.log_section('Assigning to %r', assign_pattern):
                            for plugin in cook_context.get_vray().utils.findByName(assign_pattern):
                                cook_context.debug_log('Setting material on %r', plugin.name()) 
                                plugin.set('material', material)
                    
            
@VRAKToolsFactory.register 
class ParamOverride(Util):
    param_name = Param()
    param_value = Param()
    name_pattern = Param()
    type_pattern = Param()
    
    def cook(self, cook_context):
        if not self.name_pattern and not self.type_pattern:
            cook_context.log('Warning: ParamOverride', self.eid, 'has no name_pattern and no type_pattern.')
            return
        if not self.param_name:
            cook_context.debug_log('Warning: ParamOverride', self.eid, 'has no param_name.')
            return
        if not self.param_value:
            cook_context.debug_log('Warning: ParamOverride', self.eid, 'has no param_value.')
            return
        try:
            value = self.param_value.to_vray()
        except:
            if 0:
                cook_context.debug_log('Warning: ParamOverride %s could not get vray value from %r.'%(self.eid, self.param_value,))
                return
            # let's consider the value valid anyway... (might be an int)
            
        #old? verbose = self.verbose and True or False
        if cook_context.verbose():
            cook_context.debug_log('[ParamOverride] %s %s=%r', self.eid, self.param_name, repr(value))
        
        param_name = self.param_name
        value = self.param_value
        name_pattern = str(self.name_pattern).strip()
        if not name_pattern:
            name_pattern = '*'
        type_pattern = str(self.type_pattern).strip()
        if type_pattern == '*':
            type_pattern = None
        for plugin in cook_context.get_vray().utils.findByName(name_pattern):
            if not type_pattern or fnmatch.fnmatch(plugin.type(), type_pattern):
                if cook_context.verbose():
                    cook_context.debug_log('[ParamOverride] %s->%s', self.eid, plugin.name())
                try:
                    plugin.set(param_name, value)
                except Exception as err:
                    cook_context.log('Error setting %r on plugin %r (a %r): %s'%(param_name, plugin.name(), plugin.type(), err))

@VRAKToolsFactory.register
class SetObjectID(Util):
    object_id = Param('AUTO')
    targets = Param()
    auto_increment = BoolParam(False)
    set_material_id = Param(False)
    
    def get_report(self, app):
        report = super(SetObjectID, self).get_report(app)
        report += '<br>'.join((
            'Assigns an objectslib id to some (vray) Nodes or their connected material.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            'If the <b>object_id</b> parameter is "AUTO", the ID is generated from the node name. If not, it must be an int.',
            'If the <b>object_id</b> parameter is an int and the <b>auto_increment</b> parameter is not False, the id will be '
            'incremented for each node.'
            '',
            'If the <b>set_material_id</b> parameter is not False, the id is set on the material instead of the node. (And the '
            'material name is used to generate "AUTO" ids).'
        ))
        return report

    def _make_object_id(self, unique_string):
        #TODO: we should deal here with the epic "Shape"->"ShapeDeformed" mess of maya...
        int_hash = int(hashlib.md5(unique_string).hexdigest(), 16)
        random.seed(int_hash)
        object_id = random.randint(0,1000000)
        return object_id
    
    def _insert_material_id_after(self, plugin, param_name, cook_context, suffix=''):
        up = plugin.get(param_name)
        if up is None:
            # There is no point creating a material ID without material...
            cook_context.log('There in nothing connected to %s.%s, Aborting MtlMaterialID creation...'%(plugin.name(), param_name))
            return None
        
        name = 'VRAK_'+up.name()+'@mtlid'+suffix
        
        # Find an existing one:
        plugins = cook_context.get_vray().utils.findByName(name)
        if plugins:
            cook_context.log('MtlMaterialID between %r and %r already exist (%r). Skipping creation'%(plugin.name(), up.name(), plugins))
            mat_id = plugins[0]
            if mat_id.get('base_mtl') != plugin.get(param_name):
                cook_context.log('ERROR: the existing MtlMaterialID is not connected to the right plugin :/. creating a new one')
                return self._insert_material_id_after(plugin, param_name, cook_context, suffix=suffix+'_other')
        else:
            cook_context.log('Creating MtlMaterialID between %r and %r'%(plugin.name(), up))
            mat_id = cook_context.get_vray().utils.create('MtlMaterialID', name)
        mat_id.set('base_mtl', up)
        plugin.set(param_name, mat_id)
        return mat_id
    
    def _get_material_id_plugin(self, plugin, cook_context):
        '''
        Returns the plugin on which to set material_id by following the node material upstreams.
        (If no MtlMaterialID node exists, one will be created and inserted)
        '''
        def do_it(plugink, cook_context):
            pt = plugin.type()
            if pt == 'Node':
                up = plugin.get('material')
                if up is not None:
                    if up.type() == 'MtlRenderStats':
                        return self._get_material_id_plugin(up, cook_context)
                    if up.type() == 'MtlMaterialID':
                        return up
                # create and insert it here
                return self._insert_material_id_after(plugin, 'material', cook_context)
                    
            if pt == 'MtlRenderStats':
                up = plugin.get('base_mtl')
                if up is not None and up.type() == 'MtlMaterialID':
                    return up
                # create and insert it here
                return self._insert_material_id_after(plugin, 'base_mtl', cook_context)
            
            raise Exception("ERROR in SetObjectID._get_material_id_plugin: unhandled Type %r"%(pt,))

        if cook_context.verbose():
            with cook_context.log_section('search MtlMaterialID from %s', plugin.name()):
                return do_it(plugin, cook_context)
        else:
            return do_it(plugin, cook_context)
            
    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return

        auto_increment = False
        auto_id = False        
        object_id = self.object_id
        if object_id == 'AUTO':
            auto_id = True
        else:
            try:
                object_id = object_id.evaluated()
            except AttributeError:
                pass
        
            try:
                object_id = int(self.object_id)
            except ValueError:
                cook_context.log('Bad value %r for object_id (should be an integer)', object_id)
                return
        
            auto_increment = self.auto_increment and True or False
            
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
           
        if plugins:
            self._material_id_plugin_affected = set()
            param_name = 'objectID'
            if self.set_material_id:
                param_name = 'material_id_number'
            with cook_context.log_section('Setting Object ID on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    if self.set_material_id:
                        node_plugin = self._get_material_id_plugin(node_plugin, cook_context)
                        if node_plugin is None:
                            # happens when there is no material connected to the node, or we already set an id for
                            # the connected material
                            continue
                        if node_plugin.name() in self._material_id_plugin_affected:
                            # material already visited (assigned to a node we already checked)
                            continue
                        self._material_id_plugin_affected.add(node_plugin.name())
                    if auto_id:
                        object_id = self._make_object_id(node_plugin.name())
                        cook_context.debug_log('Auto Object ID: %r -> %r'%(node_plugin.name(), object_id))
                    try:
                        node_plugin.set(param_name, object_id)
                    except Exception as err:
                        cook_context.log('Warning: could not set objectslib id on %r: %s', node_plugin.name(), err)
                    if auto_increment:
                        object_id += 1
        else:
            cook_context.log('No target node found.')

@VRAKToolsFactory.register
class RenderChannelMultiMatte(Util):
    targets = Param()
    name = Param("multimatte_#")
    use_mtl_id = Param(False)
    affect_matte_objects = Param(True)
    consider_for_aa = Param(False)
    
    def _get_material_id_plugin(self, plugin):
        pt = plugin.type()
        if pt == 'Node':
            up = plugin.get('material')
            if up.type() == 'MtlRenderStats':
                return self._get_material_id_plugin(up)
            if up.type() == 'MtlMaterialID':
                return up
            return None
                
        if pt == 'MtlRenderStats':
            up = plugin.get('base_mtl')
            if up.type() == 'MtlMaterialID':
                return up
            return None
        
        return None

    def post_cook(self, exec_context):
        targets = self.targets
        if not targets:
            exec_context.log('No target set. Skipping...')
            return

        with exec_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with exec_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(exec_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(exec_context)
                    else:
                        if nodes is None:
                            nodes = exec_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if exec_context.verbose():
                        for node in matching_nodes:
                            exec_context.debug_log(node.name())
                plugins.extend(matching_nodes)
        
        all_ids = set()
        if plugins:
            with exec_context.log_section('Gettings Object ID from %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    if self.use_mtl_id:
                        mat_id = self._get_material_id_plugin(node_plugin)
                        if mat_id is None:
                            continue
                        material_id_number = mat_id.get('material_id_number')
                        exec_context.debug_log('material id number %r', material_id_number)
                        #exec_context.log('objectslib ID %r', object_id)
                        if 1 or material_id_number:
                            all_ids.add(material_id_number)
                    else:
                        object_id = node_plugin.get('objectID')
                        #exec_context.log('objectslib ID %r', object_id)
                        if 1 or object_id: # TODO: to activate after QUICK
                            all_ids.add(object_id)

        else:
            exec_context.log('No target node found.')
            return

        exec_context.log('Got %i Object ID to distribute in MultiMattes', len(all_ids))
        all_ids = sorted(all_ids)
        vray = exec_context.get_vray()
        plugin_name = 'vrak_'+self.eid.replace('/', '__')+'_%i'
        name = self.name and str(self.name).replace('#', '%i') or 'multimatte_default_name_%i'
        use_mtl_id = self.use_mtl_id and True or False
        affect_matte_objects = self.affect_matte_objects and True or False
        consider_for_aa = self.consider_for_aa and 1 or 0

        plugin_number = 0
        while all_ids:
            plugin_number += 1
            multi_matte = vray.utils.create('RenderChannelMultiMatte', plugin_name%(plugin_number,))
            exec_context.log('Created MultiMatte render channel: %r', multi_matte.name())
            
            multi_matte.set('name', name%(plugin_number,))
            multi_matte.set('use_mtl_id', use_mtl_id)
            multi_matte.set('affect_matte_objects', affect_matte_objects)
            multi_matte.set('consider_for_aa', consider_for_aa)
            
            multi_matte.set('red_id', all_ids.pop(0))
            
            if not all_ids:
                break
            multi_matte.set('green_id', all_ids.pop(0))
            
            if not all_ids:
                break
            multi_matte.set('blue_id', all_ids.pop(0))

@VRAKToolsFactory.register
class ExtraTex(Util):
    render_element_name = Param('')
    consider_for_aa = BoolParam(True)
    affect_matte_objects = BoolParam(True)
    filtering = BoolParam(True)
    texture = Param('')

    def _get_texture(self, cook_context):
        ref = self.texture
        if not ref:
            return None

        path = str(ref)
        if cook_context is not None:
            cook_context.log('Looking for Texture Entity %r', path)
        else:
            print('#-------- Looking for Texture Entity %r'%(path,))
            
        try:
            texture = self.get_entity_from_path(cook_context.app, path)
        except self._scene.UnknownEntity, err:
            raise Exception('Could not find an entity from path %r. (%s)'%(ref, err))

        if cook_context is None:
            # this occurs when building entity report
            # when only check it has the callable we would use
            try:
                ok = callable(texture.get_texture_plugin)
            except AttributeError, err:
                raise Exception('The entity %r does not have a get_texture_plugin() method (%s).'%(texture, err))
            else:
                if not ok:
                    raise Exception('The entity %r does not have a get_texture_plugin() method.'%(texture,))
            return '...' # return a positive match
        
        try:
            texture = texture.get_texture_plugin(cook_context)
        except Exception as err:
            raise Exception('There was an error in the get_texture_plugin() method of %r (%s).'%(texture, err))
        
        return texture

    def cook(self, cook_context):
        vray = cook_context.get_vray()
        
        render_channel = vray.utils.create('RenderChannelExtraTex', 'vrak_ExtraTex_'+(self.eid.replace('/', '_')))
        render_channel.set('name', str(self.render_element_name) or self.eid.rsplit('/',1)[-1])
        render_channel.set('consider_for_aa', self.consider_for_aa and 1 or 0)
        render_channel.set('affect_matte_objects', self.affect_matte_objects and 1 or 0)
        render_channel.set('texmap', self._get_texture(cook_context))
        render_channel.set('filtering', self.filtering and 1 or 0)
        
#@VRAKShadersFactory.register 
#class BRDFBlinn(Shader):
#    color = Param((.2,.3,.4))
#    transparency = Param(.5)
#
#
#@VRAKShadersFactory.register
#class OmniShader(Shader):
#    color = Param((.8,.8,.8))
#    opacity = Param(1.0)
    

#@VRAKToolsFactory.register
#class DirectionalLight(Light):
#    affectDiffuse = Param(1)
#    affectSpecular = Param(1)
#    causticSubdivs = Param(1000)
#    channels = Param([])
#    channels_diffuse = Param([])
#    channels_raw = Param([])
#    channels_specular = Param([])
#    color = Param(AColor(1.000000, 1.000000, 1.000000, 1.000000))
#    color_tex = Param(Color(1.000000, 1.000000, 1.000000))
#    diffuse_contribution = Param(1.0)
#    enabled = Param(True)
#    intensity = Param(1.0)
#    intensity_tex = Param(1.0)
#    nsamples = Param(1)
#    photonSubdivs = Param(500)
#    shadowBias = Param(0.019999999552965164)
#    shadowColor = Param(Color(0.000000, 0.000000, 0.000000))
#    shadowColor_tex = Param(Color(0.000000, 0.000000, 0.000000))
#    shadowRadius = Param(0.0)
#    shadowSubdivs = Param(1)
#    shadows = Param(0)
#    specular_contribution = Param(1.0)
#    storeWithIrradianceMap = Param(0)
#    transform = Param(Transform(Matrix(Vector(1.000000, 0.000000, -0.000000), Vector(-0.000000, 0.791640, -0.610988), Vector(0.000000, 0.610988, 0.791640)), Vector(0.000000, 0.000000, 0.000000)))
#
#    def cook(self, cook_context):
#        directional_light = cook_context.get_vray().utils.create('MayaLightDirect', self.name)
#        for name, value in self.iter_params():
#            directional_light.set(name, value)

