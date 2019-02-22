'''


'''

import fnmatch

from vrak.entities._base_entities import Util, Param


# 'SettingsLightLinker': [{'PLUGIN NAME': 'settings_lightlinker',
#                          'PLUGIN PARAMS': ["ignored_lights = [[Plugin('|VRAK_GIZMO__RectLight|VRAK_GIZMO__RectLight'), Plugin('pCubeShape1@node')]]",
#                                            'ignored_shadow_lights = []'],

class TD_LightIgnore(Util):

    lights = Param()
    shapes = Param()
    ignore_shadows = Param(True)

    def _create_light_linker(self, cook_context):
        light_linker = cook_context.get_vray().utils.create('SettingsLightLinker', 'VRAK_settings_lightlinker')
        return light_linker

    def _resolve_lights(self, patterns, cook_context):
        #TODO: this code should be a variation of self._resolve_nodes since only the type changes
        light_type_patterns = ('Light*', 'SunLight', 'MayaLight*')

        with cook_context.log_section('Finding target ligths.'):
            lights = None # cache of node plugins
            plugins = []
            for pattern in patterns:
                matching_lights = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_lights = selector.get_selected_lights(cook_context)
                    else:
                        if lights is None:
                            lights = []
                            for light_type_pattern in light_type_patterns:
                                lights.extend(cook_context.get_vray().utils.findByType(light_type_pattern))
                        matching_lights = [ light for light in lights if fnmatch.fnmatch(light.name(), pattern) ]
                    if cook_context.verbose():
                        for light in matching_lights:
                            cook_context.debug_log(light.name())
                plugins.extend(matching_lights)

            return plugins

    def _resolve_nodes(self, patterns, cook_context):
        #TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!
        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)

            return plugins

    def cook(self, cook_context):
        nodes = self._resolve_nodes(self._get_patterns(self.shapes), cook_context)
        if not nodes:
            cook_context.log('No target node found to set light ignore.')
            return

        lights = self._resolve_lights(self._get_patterns(self.lights), cook_context)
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
            cook_context.log('Using SettingsLightLinker %r'%(light_linker.name(),))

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