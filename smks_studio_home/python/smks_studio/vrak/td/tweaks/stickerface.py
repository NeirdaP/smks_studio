from vrak.entities._base_entities import Util, Param
from vrak.entities.value_types import AColor, Color


class StickerfaceSwitch(Util):
    """
    Entity which replace all Stickerface texture in the maya scene by those corresponding in the VSL scene
    """

    map_path_find = Param('')
    replace_by = Param('')
    body_override = Param(None)

    def post_cook(self, cook_context):
        import maya.cmds as cmds

        vray = cook_context.get_vray()
        # Get netmarboule_tex
        stickerface_list = vray.utils.findByType('*StickerFace*')
        maya_sticker_textures = [plugin for plugin in stickerface_list if "VSL_" not in plugin.name()]
        vsl_sticker_textures = [plugin for plugin in stickerface_list if plugin not in maya_sticker_textures]
        correspondances = dict()

        for vsl_texture in vsl_sticker_textures:
            for maya_texture in maya_sticker_textures:
                if maya_texture.name() in vsl_texture.name():
                    correspondances[vsl_texture.name()] = maya_texture

        if self.map_path_find:
            old, new = self.map_path_find, self.replace_by
            for texture in stickerface_list:
                path = texture.get('spriteSheet')
                cook_context.debug_log('Replacing %r by %r' % (path, path.replace(old, new)))
                texture.set('spriteSheet', str(path.replace(old, new)))
                cook_context.debug_log('Replacing %r by %r' % (path, texture.get('spriteSheet')))

        if isinstance(self.body_override, (AColor, Color)):
            for texture in stickerface_list:
                cook_context.debug_log('Replacing %r by %r' % (texture.get('bodyTexture'), self.body_override.to_vray()))
                texture.set('bodyTexture', self.body_override.to_vray())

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
