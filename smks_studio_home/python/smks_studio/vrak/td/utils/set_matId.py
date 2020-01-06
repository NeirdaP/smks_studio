import hashlib
import random 


from vrak.entities._base_entities import UtilWithTargets, Param, BoolParam
from vrak.entities.value_types import Color
import fnmatch


class SetMatID(UtilWithTargets):
    object_id = Param('AUTO')
    targets = Param('')
    auto_increment = BoolParam(False)

    @classmethod
    def _make_object_id(cls, name):
        return int(hashlib.sha1(name.encode()).hexdigest(), 16) % (2 ** 32)

    @classmethod
    def _make_color_id(cls, name):
        name = name.encode()
        max = (2 ** 32)
        r = int(hashlib.sha1(name).hexdigest(), 16) % max
        g = int(hashlib.sha256(name).hexdigest(), 16) % max
        b = int(hashlib.sha512(name).hexdigest(), 16) % max
        max = float(max-1)
        return round(r/max, 4), round(g/max, 4), round(b/max, 4)

    def get_report(self, app):
        report = super(SetMatID, self).get_report(app)
        report += '<br>'.join((
            'Assigns an object id to some (vray) Nodes or their connected material.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            'If the <b>object_id</b> parameter is "AUTO", the ID is generated from the node name. If not, it must be an int.',
            'If the <b>object_id</b> parameter is an int and the <b>auto_increment</b> parameter is not False, the id will be '
            'incremented for each node.'
        ))
        return report
    
    def _create_material_id(self, parent_plugin, cook_context, suffix=''):
        name = 'VRAK_'+parent_plugin.name()+'@mtlid'+suffix
        
        # Find an existing one:
        plugins = cook_context.get_vray().utils.findByName(name)
        if plugins:
            mat_id = plugins[0]
            if mat_id.get('base_mtl') != parent_plugin:
                return self._create_material_id(parent_plugin, cook_context, suffix=suffix+'_other')
            return mat_id
        else:
            mat_id = cook_context.get_vray().utils.create('MtlMaterialID', name)
        return mat_id
    
    def _get_material_id_plugin(self, plugin, cook_context):
        '''
        Returns the plugin on which to set material_id by following the node material upstreams.
        (If no MtlMaterialID node exists, one will be created and inserted)
        '''
        with cook_context.log_section('search MtlMaterialID from %s', plugin.name()):
            type = plugin.type()
            mat_id = None
            if type == 'Node':
                material = plugin.get('material')
                if material:
                    if material.type() == 'MtlRenderStats':
                        return self._get_material_id_plugin(material, cook_context)
                    if material.type() == 'MtlMaterialID':
                        return material
                # create and insert it here
                mat_id = self._create_material_id(plugin, cook_context)
                mat_id.set('base_mtl', material)
                plugin.set('material', mat_id)
                return mat_id
                    
            if type == 'MtlRenderStats':
                material = plugin.get('base_mtl')
                if material and material.type() == 'MtlMaterialID':
                    return material
                # create and insert it here
                mat_id = self._create_material_id(plugin, cook_context)
                mat_id.set('base_mtl', material)
                plugin.set('base_mtl', mat_id)

                return mat_id
            raise RuntimeError("Cannot Create Material ID for %s:%r" % (plugin.type(), plugin.name()))

    def cook(self, cook_context):
        auto_increment = False
        auto_id = False        
        object_id = self.object_id
        if object_id == 'AUTO':
            auto_id = True
        else:
            try:
                object_id = int(self.object_id) - 1
            except (ValueError, TypeError):
                cook_context.log('Bad value %r for object_id (should be an integer)', object_id)
                return
        
            auto_increment = bool(self.auto_increment)
            
        targets = self.targets
        plugins = self.get_nodes_from_pattern(cook_context, targets)
           
        if not plugins:
            cook_context.debug_log('No target node found.')
            return

        _visited_materials = set()

        with cook_context.log_section('Setting Material ID on %d nodes.', len(plugins)):
            for node_plugin in plugins:
                material_id_plugin = self._get_material_id_plugin(node_plugin, cook_context)

                if material_id_plugin.name() in _visited_materials:
                    continue

                if auto_id:
                    color_id = Color(*self._make_color_id(node_plugin.name()))
                else:
                    if auto_increment:
                        object_id += 1
                    color_id = Color(object_id, object_id, object_id)

                cook_context.debug_log('Material ID on %r: %r', node_plugin.name(), color_id)
                material_id_plugin.set('material_id_color', color_id.to_vray())
                try:
                    material_id_plugin.set('material_id_number', int(sum((color_id.get(i)*512) for i in range(3))))
                except AttributeError:
                    pass

                _visited_materials.add(material_id_plugin.name())

        matId_element = cook_context.get_vray().utils.create('RenderChannelColor', 'vrak_Material_ID')
        if matId_element:
            matId_element.set('name', "vrak_Material_ID")
            matId_element.set('alias', 115)
            matId_element.set('consider_for_aa', 0)
            matId_element.set('filtering', 1)
