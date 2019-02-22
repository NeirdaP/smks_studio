'''



'''
import fnmatch
import hashlib
import random
import json

from slop.app.input import Input

from vrak.entities._base_entities import GeomWithTargets, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class GPUCache_Translator(GeomWithTargets):
    targets = Param('')

    def get_report(self, app):
        report = super(IgnorePartitions, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report


    def get_nodes(self, cook_context, patterns):

        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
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

        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        nodes = self.get_nodes(cook_context, targets)


        if nodes:
            for node in nodes:
                geometry = node.get('geometry')
                print geometry.name(), geometry.type()
                cook_context.log('Converting GPUCache to vray node %s'%geometry.name())
                geometry.set(
                    anim_speed=1,
                    anim_type = 0,
                    anim_offset = 0,
                    anim_override = 0,
                    anim_start = 0,
                    anim_length = 0,
                    primary_visibility = 1,
                    flip_axis = 0,
                    compute_normals = 1,
                    smooth_angle = 30,
                    flip_normals = 0,
                    compute_bbox = 0,
                    num_preview_faces = 10000,
                    use_face_sets = 1,
                    use_full_names = 0,
                    object_path = "",
                    hair_width_multiplier = 1,
                    particle_width_multiplier = 1,
                    velocity_multiplier = 1,
                    visibility_lists_type = 0,
                    visibility_list_names = [],
                    visibility_list_ids = [],
                    hair_visibility_lists_type = 0,
                    hair_visibility_list_names = [],
                    hair_visibility_list_ids = [],
                    particle_visibility_lists_type = 0,
                    particle_visibility_list_names = [],
                    particle_visibility_list_ids = [],
                    particle_render_mode = 0,
                    use_alembic_offset = 0,
                    instancing = 1,
                    tessellate_hair = 0,
                    hair_tessellation_length = 4,
                    subdiv_all_meshes = 0,
                    subdiv_level = 1,
                    subdiv_uvs = 1,
                    subdiv_preserve_geom_borders = 0,
                    subdiv_preserve_map_borders = 1,
                    use_point_cloud = 0,
                    point_cloud_mult = 1,
                )