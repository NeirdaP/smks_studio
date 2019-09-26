import fnmatch
import logging

from vrak.entities._base_entities import UtilWithTargets, Param
from vrak.entities.value_types import Color


class MaskingTweak(UtilWithTargets):

    to_hide_targets = Param('')
    to_keep_condition = Param('*VRayTex*')

    @classmethod
    def _get_targets_property_name(cls):
        return 'to_hide_targets'

    def find_vray_plugin(self, vray, plugin, filter):
        if isinstance(plugin, list):
            for sub_value in plugin:
                result = self.find_vray_plugin(vray, sub_value, filter)
                if result:
                    return result
        if isinstance(plugin, vray.plugin.Plugin):
            if fnmatch.fnmatch(plugin.name().lower(), filter):
                return plugin
            try:
                for _, value in self.vray_params(plugin).items():
                    result = self.find_vray_plugin(vray, value, filter)
                    if result:
                        return result
            except:
                logging.warning("ERROR while fetching params of ", plugin)
        return None

    def post_cook(self, cook_context):
        vray = cook_context.get_vray()

        targets = self.to_hide_targets
        nodes = self.get_nodes_from_pattern(cook_context, targets, 'Node')

        for node in nodes:
            material_plugin = node.get('material')
            new_material_name = material_plugin.name() + "_Override"
            existing = vray.utils.findByName(new_material_name)
            if existing:
                node.set('material', existing[0])
                continue
            new_material = vray.utils.create('MayaMtlMatte', new_material_name)
            brdf = vray.utils.create('MtlSingleBRDF', new_material_name + '@material')
            light = vray.utils.create('BRDFLight', new_material_name + '@light_brdf')

            vray_plugin = self.find_vray_plugin(vray, material_plugin, self.to_keep_condition.lower()) \
                if self.to_keep_condition else None
            if not vray_plugin:
                light.set('color', Color(0,0,0).to_vray())
            else:
                color_op = vray.utils.create('TexAColorOp', new_material_name + '@light_brdf@color')
                color_op.set('color_a', vray_plugin)
                light.set('color', color_op)
            brdf.set('brdf', light)
            new_material.set('base_mtl', brdf)
            node.set('material', new_material)
