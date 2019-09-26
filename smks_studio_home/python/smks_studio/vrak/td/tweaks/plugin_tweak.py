from six import string_types as basestring

from vrak.entities._base_entities import UtilWithTargets, Param
from vrak.entities.value_types import AColor, Color

HashablePlugin = None


def hashable_plugin(plugin):
    global HashablePlugin
    if not HashablePlugin:
        class _HashablePlugin(plugin.__class__):
            def __hash__(self):
                return self.name().__hash__()

        HashablePlugin = _HashablePlugin
    return HashablePlugin(plugin)


class PluginTweak(UtilWithTargets):
    """
    Entity which switch Plugin with corresponding name
    """
    map_path_find = Param('')
    map_replace_by = Param('')
    body_override = Param(None)
    texture_to_keep = Param(None)
    targets = Param()

    @classmethod
    def find_vray_plugin(cls, vray, plugin, filter):
        import fnmatch

        if isinstance(plugin, list):
            for sub_value in plugin:
                result = cls.find_vray_plugin(vray, sub_value, filter)
                if result:
                    return result
        if isinstance(plugin, vray.plugin.Plugin):
            if 'Node' in plugin.type() or 'Geom' in plugin.type():
                return None
            if fnmatch.fnmatch(plugin.type().lower(), filter):
                return plugin
            for parameter, value in cls.vray_params(plugin).items():
                result = cls.find_vray_plugin(vray, value, filter)
                if result:
                    return result
        return None

    @classmethod
    def find_all_vray_plugin(cls, vray, plugin, filter, base=None, visited=None):
        import fnmatch

        if base is None:
            base = set()
        if visited is None:
            visited = set()

        if isinstance(plugin, list):
            for sub_value in plugin:
                cls.find_all_vray_plugin(vray, sub_value, filter, base, visited)
        elif isinstance(plugin, vray.plugin.Plugin):
            plugin = hashable_plugin(plugin)
            if plugin in visited:
                return base
            visited.add(plugin)

            if 'Node' in plugin.name() or 'Geom' in plugin.name():
                return base
            if fnmatch.fnmatch(plugin.type().lower(), filter):
                base.add(plugin)
            for parameter, value in cls.vray_params(plugin).items():
                cls.find_all_vray_plugin(vray, value, filter, base, visited)
        return base

    @classmethod
    def surface_shader(cls, vray, name, color):
        new_material = vray.utils.create('MayaMtlMatte', name)
        brdf = vray.utils.create('MtlSingleBRDF', name + '@material')
        light = vray.utils.create('BRDFLight', name + '@light_brdf')

        if isinstance(color, vray.plugin.Plugin):
            color_op = vray.utils.create('TexAColorOp', name + '@light_brdf@color')
            color_op.set('color_a', color)
            color = color_op
        light.set('color', color)
        brdf.set('brdf', light)
        new_material.set('base_mtl', brdf)
        return new_material

    def post_cook(self, cook_context):
        import maya.cmds as cmds

        vray = cook_context.get_vray()
        # Get netmarboule_tex
        targets = self.get_nodes_from_pattern(cook_context, self.targets)
        plugins = []
        for node in targets:
            plugins += self.find_all_vray_plugin(vray, node, '*')

        if self.map_path_find:
            old, new = self.map_path_find, self.map_replace_by
            for texture in plugins:
                for parameter, value in self.vray_params(texture).items():
                    if isinstance(value, basestring):
                        if '.' in value:
                            path = value
                            texture.set(parameter, str(path.replace(old, new)))
                            cook_context.debug_log('Replacing %r by %r' % (path, texture.get(parameter)))

        if isinstance(self.body_override, (AColor, Color)):
            new_value = self.body_override.to_vray()
            for node in vray.utils.findByName('*'):
                for parameter, value in self.vray_params(node).items():
                    if isinstance(value, vray.pluginoutput.PluginOutput):
                        value = value.plugin

                    if not isinstance(value, vray.plugin.Plugin):
                        continue

                    if value not in plugins:
                        continue
                    new_material_name = value.name() + "_Override"
                    existing = vray.utils.findByName(new_material_name)
                    if existing:
                        node.set(parameter, existing[0])
                        continue
                    vray_plugin = self.find_vray_plugin(vray, value, self.texture_to_keep.lower()) \
                        if self.texture_to_keep else None
                    if vray_plugin:
                        for vray_param in vray_plugin.params():
                            lowered = vray_param.lower()
                            if 'color' in lowered or 'texture' in lowered:
                                vray_plugin.set(vray_param, new_value)
                        new_material = self.surface_shader(vray, new_material_name, vray_plugin)
                    else:
                        new_material = self.surface_shader(vray, new_material_name, new_value)

                    cook_context.debug_log('Replacing %r by %r' % (value.name(), new_material.name()))
                    node.set(parameter, new_material)
