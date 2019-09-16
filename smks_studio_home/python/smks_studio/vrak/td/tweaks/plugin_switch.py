from vrak.entities._base_entities import Util, Param
from vrak.entities.value_types import AColor, Color


class PluginSwitch(Util):
    """
    Entity which switch Plugin with corresponding name
    """
    plugin_find = Param('')
    plugin_replace_by = Param('')
    map_path_find = Param('')
    map_replace_by = Param('')
    body_override = Param(None)

    @classmethod
    def find_vray_plugin(cls, vray, plugin, filter):
        import fnmatch

        if isinstance(plugin, list):
            for sub_value in plugin:
                result = cls.find_vray_plugin(vray, sub_value, filter)
                if result:
                    return result
        if isinstance(plugin, vray.plugin.Plugin):
            if fnmatch.fnmatch(plugin.name().lower(), filter):
                return plugin
            for parameter in plugin.params():
                value = plugin.get(parameter)
                result = cls.find_vray_plugin(vray, value, filter)
                if result:
                    return result
        elif isinstance(plugin, vray.pluginoutput.PluginOutput):
            return cls.find_vray_plugin(vray, plugin.plugin, filter)
        return None

    @classmethod
    def surface_shader(cls, vray, name, color):
        light_brdf = cls.create_vray_plugin(
            vray, 'BRDFLight', name + '@light_brdf',
            color=color,
            transparency=AColor(0, 0, 0, 1),
            doubleSided=1,
            channels=[],
        )
        material = cls.create_vray_plugin(
            vray, 'MtlSingleBRDF', name + '@mtl',
            brdf=light_brdf,
            allow_negative_colors=1,
        )
        matte = cls.create_vray_plugin(
            vray, 'MayaMtlMatte', name,
            mode=3,
            base_mtl=material,
        )
        return matte

    def post_cook(self, cook_context):
        import maya.cmds as cmds

        vray = cook_context.get_vray()
        # Get netmarboule_tex
        plugins = vray.utils.findByName('*')
        base_plugins = [plugin for plugin in plugins if self.plugin_find in plugin.name()]
        ending_plugins = [plugin for plugin in plugins if self.plugin_replace_by in plugin.name()]
        correspondances = dict()

        for base in base_plugins:
            for ending in ending_plugins:
                if base.name() in ending.name() or ending.name() in base.name():
                    correspondances[base.name()] = ending

        if self.map_path_find:
            old, new = self.map_path_find, self.map_replace_by
            for texture in ending_plugins:
                for param in texture.params():
                    value = texture.get(param)
                    if isinstance(value, basestring):
                        if '.' in value:
                            path = value
                            texture.set(param, str(path.replace(old, new)))
                            cook_context.debug_log('Replacing %r by %r' % (path, texture.get(param)))

        if self.plugin_find and self.plugin_replace_by:
            for plugin in plugins:
                for parameter in plugin.params():
                    value = plugin.get(parameter)
                    if isinstance(value, vray.plugin.Plugin):
                        if value.name() in correspondances:
                            cook_context.log("Put %s into %s.%s" % (correspondances[value.name()].name(), plugin.name(), parameter))
                            plugin.set(parameter, correspondances[value.name()])
                    elif isinstance(value, vray.pluginoutput.PluginOutput):
                        if value.plugin.name() in correspondances:
                            cook_context.log("Put %s.%s into %s.%s" % (correspondances[value.plugin.name()].name(), value.param, plugin.name(), parameter))
                            try:
                                plugin.set(parameter, correspondances[value.plugin.name()].output(value.param))
                            except:
                                try:
                                    plugin.set(parameter, correspondances[value.plugin.name()])
                                except:
                                    cook_context.log("\t --- FAILED")

        if isinstance(self.body_override, (AColor, Color)):
            cook_context.debug_log('Processing body_override \n%r\n%r' % (plugins, ending_plugins))
            new_value = self.body_override.to_vray()
            for node in plugins:
                for param in node.params():
                    value = node.get(param)
                    if isinstance(value, vray.pluginoutput.PluginOutput):
                        value = value.plugin

                    if not isinstance(value, vray.plugin.Plugin):
                        continue

                    cook_context.debug_log('Processing %s.%s: %r' % (node, param, value))
                    if value not in ending_plugins:
                        continue
                    new_material_name = value.name() + "_Override"
                    existing = vray.utils.findByName(new_material_name)
                    if existing:
                        node.set(param, existing[0])
                        continue
                    new_material = vray.utils.create('MayaMtlMatte', new_material_name)
                    brdf = vray.utils.create('MtlSingleBRDF', new_material_name + '@material')
                    light = vray.utils.create('BRDFLight', new_material_name + '@light_brdf')

                    vray_plugin = self.find_vray_plugin(vray, value, '*netmarboule*')
                    if not vray_plugin:
                        light.set('color', new_value)
                    else:
                        color_op = vray.utils.create('TexAColorOp', new_material_name + '@light_brdf@color')
                        color_op.set('color_a', vray_plugin)
                        light.set('color', color_op)
                        for vray_param in vray_plugin.params():
                            lowered = vray_param.lower()
                            if 'color' in lowered or 'texture' in lowered:
                                vray_plugin.set(vray_param, new_value)
                    brdf.set('brdf', light)
                    new_material.set('base_mtl', brdf)
                    cook_context.debug_log('Replacing %r by %r' % (value.name(), new_material.name()))
                    node.set(param, new_material)
