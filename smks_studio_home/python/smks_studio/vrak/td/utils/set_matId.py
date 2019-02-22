'''



'''
import fnmatch
import hashlib
import random 

from slop.app.input import Input

from vrak.entities._base_entities import Geom, Light, Shader, UtilWithTargets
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
class SetMatID(UtilWithTargets):
    object_id = Param('AUTO')
    auto_increment = BoolParam(False)
    set_material_id = Param(False)
    
    def get_report(self, app):
        report = super(SetObjectID, self).get_report(app)
        report += '<br>'.join((
            'Assigns an object id to some (vray) Nodes or their connected material.',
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

    def _make_material_color(self, unique_string):
        #TODO: we should deal here with the epic "Shape"->"ShapeDeformed" mess of maya...
        int_hash = int(hashlib.md5(unique_string).hexdigest(), 16)
        random.seed(int_hash)
        r = random.random()
        g = random.random()
        b = random.random()
        material_color = r, g, b
        return material_color
    
    def _insert_material_id_after(self, plugin, param_name, cook_context, suffix=''):
        up = plugin.get(param_name)
        if up is None:
            # There is no point creating a material ID without material...
            cook_context.debug_log('There in nothing connected to %s.%s, Aborting MtlMaterialID creation...'%(plugin.name(), param_name))
            return None
        
        name = 'VRAK_'+up.name()+'@mtlid'+suffix
        
        # Find an existing one:
        plugins = cook_context.get_vray().utils.findByName(name)
        if plugins:
            cook_context.debug_log('MtlMaterialID between %r and %r already exist (%r). Skipping creation'%(plugin.name(), up.name(), plugins))
            mat_id = plugins[0]
            if mat_id.get('base_mtl') != plugin.get(param_name):
                cook_context.debug_log('ERROR: the existing MtlMaterialID is not connected to the right plugin :/. creating a new one')
                return self._insert_material_id_after(plugin, param_name, cook_context, suffix=suffix+'_other')
        else:
            cook_context.debug_log('Creating MtlMaterialID between %r and %r'%(plugin.name(), up))
            mat_id = cook_context.get_vray().utils.create('MtlMaterialID', name)
        mat_id.set('base_mtl', up)
        plugin.set(param_name, mat_id)
        return mat_id
    
    def _get_material_id_plugin(self, plugin, cook_context):
        '''
        Returns the plugin on which to set material_id by following the node material upstreams.
        (If no MtlMaterialID node exists, one will be created and inserted)
        '''
        with cook_context.log_section('search MtlMaterialID from %s', plugin.name()):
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
        
    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.debug_log('No target set. Skipping...')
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
                cook_context.debug_log('Bad value %r for object_id (should be an integer)', object_id)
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
                        # node_plugin.set(param_name, object_id)
                        color_id = Color(*self._make_material_color(node_plugin.name())).to_vray()
                        node_plugin.set('material_id_color', color_id)
                        cook_context.debug_log('material_id_color on %r: %s', node_plugin.name(), color_id)

                    except Exception, err:
                        cook_context.debug_log('Warning: could not set object id on %r: %s', node_plugin.name(), err)
                    if auto_increment:
                        object_id += 1


            matId_element = cook_context.get_vray().utils.create('RenderChannelColor', 'vrak_Material_ID')
            matId_element.set('name', "vrak_Material_ID")
            matId_element.set('alias', 115)
            matId_element.set('consider_for_aa', 0)
            matId_element.set('filtering', 1)

        else:
            cook_context.debug_log('No target node found.')