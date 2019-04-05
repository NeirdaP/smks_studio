from vrak.entities._base_entities import GeomWithTargets, Param


class GPUCache_Translator(GeomWithTargets):
    targets = Param('')

    def get_report(self, app):
        report = super(GPUCache_Translator, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def get_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)
        return plugins

    def cook(self, cook_context):
        nodes = self.get_nodes(cook_context)
        if not nodes:
            cook_context.log('No nodes found. Aborting...')
            return

        for node in nodes:
            geometry = node.get('geometry')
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
