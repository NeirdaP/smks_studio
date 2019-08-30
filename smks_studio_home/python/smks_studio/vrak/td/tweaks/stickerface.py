from vrak.entities._base_entities import Geom


class StickerfaceSwitch(Geom):

    def post_cook(self, cook_context):
        import maya.cmds as cmds

        vray = cook_context.get_vray()
        # Get netmarboule_tex
        stickerface_list = vray.utils.findByType('*StickerFace*')
        maya_sticker_textures = [plugin for plugin in stickerface_list if "VSL_Load" not in plugin.name()]
        vsl_sticker_textures = [plugin for plugin in stickerface_list if plugin not in maya_sticker_textures]
        correspondances = dict()

        for vsl_texture in vsl_sticker_textures:
            for maya_texture in maya_sticker_textures:
                if maya_texture.name() in vsl_texture.name():
                    correspondances[vsl_texture.name()] = maya_texture
        plugins = vray.utils.findByName('*')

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
                        plugin.set(parameter, correspondances[value.plugin.name()].output(value.param))
