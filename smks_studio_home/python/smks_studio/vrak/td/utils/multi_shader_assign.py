'''



'''
import fnmatch
import hashlib
import random

from slop.app.input import Input

from vrak.entities._base_entities import GeomWithTargets, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector

from vrak.entities.vrak_entities import shaders   # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import shadnet   # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import group     # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import lights    # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import render    # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import selectors # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import alembic   # needed to declare the entity types in the factories

@VRAKToolsFactory.register
class MultiShaderAssign(GeomWithTargets):
    targets = Param('')

    shader = Param()
    id_mat = Param(0)

    @GeomWithTargets.exec_name
    def _on_create(self, exec_context):
        self.create_both(exec_context)

    @GeomWithTargets.exec_name
    def create_both(self, exec_context):
        self.create_selector(exec_context)
        self.create_shader(exec_context)

    @GeomWithTargets.exec_name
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
            app.cmds.item.change_kind(selector_path, [], None, 'Selector_V2')
            app.cmds.item.set_properties(selector_path, [], patterns=targets)

            # Use the selector
            app.cmds.item.set_properties(path, [], targets='@'+selector_path)

    @GeomWithTargets.exec_name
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
            print '#-------- Looking for Shader Entity %r'%(path,)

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

    def _get_material(self, cook_context):
        shader = self._get_shader_entity(cook_context)
        if cook_context is None:
            return shader # so ugly I won't explain it :/

        try:
            material = shader.get_material_plugin(cook_context)
        except AttributeError, err:
#            import traceback
#            traceback.print_exc()
            raise Exception('There was an error in the get_material_plugin() method or %r (%s).'%(shader, err))

        return material


    def _filter_nodes(self, nodes, pattern):
        return [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]

    def _assign_material(self, cook_context, plugin, material, level=(0,)):
        print 'type =',  plugin.type()
        print 'Level', level
        if plugin.type() == 'Node':
            level = level + ('Node',)
            connected = plugin.get('material')
            if connected is not None and connected.type() in ('MtlRenderStats', 'MtlWrapper','MtlMulti'):
                self._assign_material(cook_context, connected, material, level)
            else:
                print '1'
                if 'MtlMulti' not in level:
                    print 'Create multi'
                    level = level + ('MtlMulti',)
                    multi = cook_context.get_vray().utils.create('MtlMulti', self.eid+'_multi')
                    multi.set('mtls_list', [material])
                    multi.set('ids_list', [0,])
                    plugin.set('material', multi)
                    self._assign_material(cook_context, multi, material, level)
                else:
                    plugin.set('material', material)

        elif plugin.type() == 'MtlRenderStats':
            level = level + ('MtlRenderStats',)
            connected = plugin.get('base_mtl')
            if connected is not None and connected.type() in ('MtlRenderStats', 'MtlWrapper','MtlMulti'):
                self._assign_material(cook_context, connected, material, level)
            else:
                plugin.set('base_mtl', material)

        elif plugin.type() == 'MtlWrapper':
            level = level + ('MtlWrapper',)
            connected = plugin.get('base_material')
            if connected is not None and connected.type() in ('MtlRenderStats', 'MtlWrapper','MtlMulti'):
                self._assign_material(cook_context, connected, material, level)
            else:
                plugin.set('base_material', material)

        elif plugin.type() == 'MtlMulti':
            if isinstance(self.id_mat, int) is True:
                connected = plugin.get('mtls_list')
                if len(range(self.id_mat+1)) == len(connected):
                    connected[ int(self.id_mat) ] =  material
                else:
                    connected.append(material)
                plugin.set('mtls_list', connected)

            elif self.id_mat == '*':
                connected = plugin.get('mtls_list')
                for i in range(len(connected)):
                    connected[ int(i) ] =  material
                    plugin.set('mtls_list', connected)
            else:
                for i in self.id_mat:
                    connected = plugin.get('mtls_list')
                    if len(range(i + 1)) == len(connected):
                        connected[int(i)] = material
                    else:
                        connected.append(material)
                    plugin.set('mtls_list', connected)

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
            cook_context.log('No target set. Skipping...')
            return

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
            material = self._get_material(cook_context)
            if material is None:
                cook_context.log('No material found. Skipping...')
            cook_context.log('Material found: %r %r', material.type(), material.name())

            with cook_context.log_section('Setting material on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    self._assign_material(cook_context, node_plugin, material)
        else:
            cook_context.log('No target node found for shader %r', self.shader)