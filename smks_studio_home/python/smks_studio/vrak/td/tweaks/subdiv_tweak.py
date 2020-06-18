from vrak.entities._base_entities import Geom
from vrak.entities._base_entities import Param, BoolParam


class SubdivisionTweak(Geom):

    subdivision = Param(150)
    light_mode = BoolParam(True)

    def post_cook(self, cook_context):
        nodes = cook_context.get_vray().utils.findByType('BRDF*')
        if nodes:
            for node in nodes:
                try:
                    node.set('raytraced_subdivs', self.subdivision)
                except Exception as e:  # the attribute does not exist
                    pass
                try:
                    node.set('subdivs', self.subdivision)
                except Exception as e:   # the attribute does not exist
                    pass

        lights = cook_context.get_vray().utils.findByType('*Light|Light*|MayaLight*')
        if lights and self.light_mode:
            if lights:
                for light in lights:
                    try:
                        light.set('subdivs', self.subdivision)
                    except Exception as e:  # the attribute does not exist
                        cook_context.debug_log(str(e))
