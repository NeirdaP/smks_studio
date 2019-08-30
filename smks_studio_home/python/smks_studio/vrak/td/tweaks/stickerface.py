from vrak.entities._base_entities import Geom


class StickerfaceSwitch(Geom):

    def post_cook(self, cook_context):

        # Get netmarboule_tex
        stickerface_list = cook_context.get_vray().utils.findByType('*StickerFace*')

        vrak_sticker_texture = [plugin for plugin in stickerface_list if "VSL_Load" in plugin.name()]

        for vrak_texture in vrak_sticker_texture:
            cook_context.debug_log("Search %s" % (vrak_texture.name()))
            for stickerface_texture in stickerface_list:
                if vrak_texture is stickerface_texture:
                    break
                if stickerface_texture.name() in vrak_texture.name():
                    cook_context.debug_log("Sync %s with %s" % (vrak_texture.name(), stickerface_texture.name()))
                    for parameter in stickerface_texture.params():
                        vrak_texture.set(parameter, stickerface_texture.get(parameter))
