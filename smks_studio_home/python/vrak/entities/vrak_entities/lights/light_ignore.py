from ..._base_entities import UtilWithTargets, Param
from ..factory import VRAKToolsFactory


@VRAKToolsFactory.register
class TD_LightIgnore(UtilWithTargets):
    
    lights = Param()
    targets = Param()
    ignore_shadows = Param(False)
    
    def _create_light_linker(self, cook_context):
        light_linker = cook_context.get_vray().utils.create('SettingsLightLinker', 'VRAK_settings_lightlinker')
        return light_linker

    def cook(self, cook_context):
        nodes = self.get_nodes_from_pattern(cook_context, self.targets)
        simus = self.get_nodes_from_pattern(cook_context, self.targets, '*ShaderSim')
        all_lights = self.get_nodes_from_pattern(cook_context, '*', '*Light|Light*|MayaLight*')
        if not nodes and not simus:
            cook_context.log('No target node found to set light ignore.')
            return

        lights = self.get_nodes_from_pattern(cook_context, self.lights, '*Light|Light*|MayaLight*')
        if not lights:
            cook_context.log('No target light found to set light ignore.')
            return
        
        with cook_context.log_section('Setting Light Ignore on %d light / %d nodes.', len(lights), len(nodes)):
            light_linkers = cook_context.get_vray().utils.findByType('SettingsLightLinker')
            if light_linkers:
                light_linker = light_linkers[0]
            else:
                light_linker = self._create_light_linker(cook_context)

            ignored_lights = dict()
            for ignore_list in (light_linker.get('ignored_lights') or []):
                if ignore_list[0].name() in ignored_lights:
                    ignored_lights[ignore_list[0].name()][1] += ignore_list[1:]
                else:
                    ignored_lights[ignore_list[0].name()] = (ignore_list[0], ignore_list[1:])

            for light in lights:
                if light.name() not in ignored_lights:
                    ignored_lights[light.name()] = (light, [])
                for node in nodes:
                    cook_context.debug_log('Add Ignore: %s -> %s', light.name(), node.name())
                    ignored_lights[light.name()][1].append(node)
                for sim in simus:
                    cook_context.debug_log('Add Ignore: %s -> %s', light.name(), sim.name())
                    sim_light_links = sim.get('lightlinks')
                    if sim_light_links is None:
                        sim_light_links = all_lights
                    try:
                        sim_light_links.remove(light)
                    except ValueError:
                        pass
                    sim.set('lightlinks', sim_light_links)

            ignored_lights_list = []
            for light_name, ignored in ignored_lights.items():
                ignored_lights_list.append([ignored[0]] + ignored[1])

            ignored_shadow_list = light_linker.get('ignored_shadow_lights') or []
            if self.ignore_shadows:
                for light_name, ignored in ignored_lights.items():
                    ignored_shadow_list.append([ignored[0]] + ignored[1])

            cook_context.debug_log('Applying ignore: %r', ignored_lights_list)
            light_linker.set('ignored_lights', ignored_lights_list)

            if self.ignore_shadows:
                cook_context.debug_log('Applying ignore shadow: %r', ignored_shadow_list)
                light_linker.set('ignored_shadow_lights', ignored_shadow_list)
