from vrak.entities._base_entities import UtilWithTargets, Param


class TD_LightIgnore(UtilWithTargets):

    lights = Param()
    targets = Param()
    ignore_shadows = Param(True)

    def _create_light_linker(self, cook_context):
        light_linker = cook_context.get_vray().utils.create('SettingsLightLinker', 'VRAK_settings_lightlinker')
        return light_linker

    def _resolve_lights(self, cook_context):
        targets = self.lights
        if not targets:
            cook_context.log('No light set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets, '*Light|Light*')
        return plugins

    def _resolve_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)
        return plugins

    def cook(self, cook_context):
        nodes = self._resolve_nodes(cook_context)
        if not nodes:
            cook_context.log('No target node found to set light ignore.')
            return

        lights = self._resolve_lights(cook_context)
        if not lights:
            cook_context.log('No target light found to set light ignore.')
            return

        with cook_context.log_section('Setting Light Ignore on %d light / %d nodes.', len(lights), len(nodes)):
            light_linkers = cook_context.get_vray().utils.findByType('SettingsLightLinker')
            print light_linkers
            if light_linkers:
                print 'here'
                light_linker = light_linkers[0]
            else:
                print 'there'
                light_linker = self._create_light_linker(cook_context)

            ignored_lights = light_linker.get('ignored_lights') or []
            ignored_shadow_lights = light_linker.get('ignored_shadow_lights') or []

            for light in lights:
                for node in nodes:
                    cook_context.debug_log('Add Ignore: %s -> %s', light.name(), node.name())
                    ignored_lights.append([light, node])
                    if self.ignore_shadows:
                        ignored_shadow_lights.append([light, node])

            #TODO: avoid duplicate like:
            # ignored_lights = sorted(set([ tuple(i) for i in ignored_lights ]))
            #which does not work because Plugin is not hashable

            cook_context.debug_log('Applying ignore: %r', ignored_lights)
            light_linker.set('ignored_lights', ignored_lights)
            if self.ignore_shadows:
                cook_context.debug_log('Applying ignore shadow: %r', ignored_shadow_lights)
                light_linker.set('ignored_shadow_lights', ignored_shadow_lights)
