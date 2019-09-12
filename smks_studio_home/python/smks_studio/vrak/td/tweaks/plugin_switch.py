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

        if isinstance(self.body_override, (AColor, Color)):
            new_value = self.body_override.to_vray()
            for texture in ending_plugins:
                for param in texture.params():
                    value = texture.get(param)
                    if param.lower().endswith('color') or 'body' in param.lower():
                        cook_context.debug_log('Replacing %r by %r' % (value, new_value))
                        texture.set(param, new_value)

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

        if not self.plugin_find or not self.plugin_replace_by:
            return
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

