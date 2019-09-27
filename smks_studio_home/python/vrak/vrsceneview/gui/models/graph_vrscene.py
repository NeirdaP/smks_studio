

from .graph_scene import GraphScene, RootNode, GraphNode

from ....pyvrscene.values import PluginRef, _VrayValueWrapper

import fnmatch

class VRNode(GraphNode):
    TYPE_TO_COLOR = (
        ('Node', '#FFFFFF'),
        ('Setting*', '#FF8800'),
        ('BRDF*', '#448800'),
        ('*Mesh', '#8800FF'),
        
        ('Tex*', '#0000FF'),
        ('UVW*', '#0000FF'),
        ('Bitmap*', '#0000FF'),
        ('*Mtl*', '#0088FF'),

        ('Render*', '#FF0000'),

    )
    
    @classmethod
    def get_type_color(cls, node_type):
        for pat, color in cls.TYPE_TO_COLOR:
            if fnmatch.fnmatch(node_type, pat):
                return color
        return '#888888'
    
    def set_pyvrscene(self, pyvrscene):
        self._pyvrscene = pyvrscene
    
    def _value_label(self, value):
        if isinstance(value, list):
            value = [ self._value_label(v) for v in value ]
        elif isinstance(value, PluginRef):
            value = value.as_label()
        elif isinstance(value, _VrayValueWrapper):
            value = value.as_label()
        return value
    
    def _query_data(self):
        plugin = self._pyvrscene.plugin(self._node_id)
        
        params = []
        for param_name, param_value in plugin.params():
            param_value = self._value_label(param_value)
            params.append(
                (param_name, {'value':param_value, 'has_input':True, 'has_output':False})
            )
            
        node_type = plugin.__class__.__name__
        return {
            'label': plugin.plugin_name(),
            'type': node_type, 
            'color': self.get_type_color(node_type), 
            'params':params,
        }

class VRRoot(RootNode):
    
    def set_pyvrscene(self, pyvrscene):
        self._pyvrscene = pyvrscene
        
    def _create_node_item(self, node_id, parent):
        item = VRNode(node_id, parent)
        item.set_pyvrscene(self._pyvrscene)
        return item
    
    def _query_plugins(self, connected_to_list=None, inputs=True, outputs=True, max_depth=3):
        if connected_to_list is None:
            plugins = set()
        else:
            plugins = set(connected_to_list)
        if not max_depth:
            return set()
        
        for connected_to in connected_to_list:
            if inputs:
                for plugin in connected_to.input_plugins():
                    if plugin not in plugins:
                        plugins.add(plugin)
                        plugins = plugins.union(self._query_plugins(connected_to_list=[plugin], outputs=False, max_depth=max_depth-1))
            if outputs:
                for plugin in connected_to.output_plugins():
                    if plugin not in plugins:
                        plugins.add(plugin)
                        plugins = plugins.union(self._query_plugins(connected_to_list=[plugin], inputs=False, max_depth=max_depth-1))
        return plugins
    
    def _query_node_ids(self):
        return [ plugin.plugin_name() for plugin in self._pyvrscene.iter_plugins() ]
    
    def _query_graphed_node_ids(self):
        plugins = self._query_plugins([ self._pyvrscene.plugin(node_id) for node_id in self.get_focus_node_ids() ])
        ret = sorted([ plugin.plugin_name() for plugin in plugins ])
        return ret
    
    def _query_connections(self, node_ids):
        connections = []
        for node_id in node_ids:
            plugin = self._pyvrscene.plugin(node_id)
            for plugin_ref in plugin.input_refs():
                connections.append(
                    (
                        (plugin_ref.to_plugin().plugin_name(), plugin_ref.to_output()), 
                        (plugin_ref.from_plugin().plugin_name(), plugin_ref.from_param())
                    )
                )
            for plugin_ref in plugin.output_refs():
                connections.append(
                    (
                        (plugin_ref.to_plugin().plugin_name(), plugin_ref.to_output()), 
                        (plugin_ref.from_plugin().plugin_name(), plugin_ref.from_param())
                    )
                )
        return connections
    
class GraphVRScene(GraphScene):

    def __init__(self, pyvrscene):
        self._pyvrscene = pyvrscene
        super(GraphVRScene, self).__init__()

    def _create_root(self):
        root = VRRoot(self)
        root.set_pyvrscene(self._pyvrscene)
        return root
    
    
