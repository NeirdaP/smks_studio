import os
import logging

from vrak.entities._base_entities import GeomWithTargets, Param
from vrak.entities.vrak_entities.maya_to_vrak import VRScene
from vrak.entities.vrak_entities.shadnet import SN_Color


class Nodal_DisplacementMesh(GeomWithTargets):
    targets = Param('')

    view_dep = Param(True)
    edge_length = Param(4)
    max_subdivs = Param(8)
    preserve_map_borders = Param(True)
    classic_catmark = Param(False)
    smooth_uv = Param()
    displacement_amount = Param(1)
    displacement_shift = Param(0)
    keep_continuity = Param(1)
    static_subdiv = Param(1)
    cache_normals = Param(0)
    dipslacement_tex = Param(None)
    uvw_channel = Param(None)
    use_globals = Param(0)

    @GeomWithTargets.exec_name
    def create_displacement_bitmap(self, exec_context):
        self.create_sub_entity(exec_context, 'displacement_bitmap', 'Nodal_Bitmap')

    def get_report(self, app):
        report = super(Nodal_DisplacementMesh, self).get_report(app)
        report += '<pre>smooth_uv : True = force smooth, False = force no smooth, anything else = do nothing</pre>'
        return report

    def create_map(self, vray):

        scene_file = os.path.normpath(__file__ + '/../displacement.vrscene').replace('\\', '/')
        prefix = self.eid.replace('@', '_') + '::'
        # vray.utils.appendSceneContent(scene_file, prefix) does not work for several assignations :/
        vray.utils.addSceneContent(scene_file, prefix)

        try:
            tex_file = self.dipslacement_tex
        except Exception as err:
            raise Exception('Invalid Value for parameter "intensity" of %r (%s)' % (self.eid, err))
        else:
            disp_plugin_name = prefix + 'disp_bitmapBuffer'
            plugins = vray.utils.findByName(disp_plugin_name)
            if not plugins:
                raise Exception('?!? Could not find the %r plugin I just created :/' % (disp_plugin_name,))
            else:
                plugins[0].set('file', tex_file)
                return vray.utils.findByName(prefix + 'max_displTexFloat')[0]

    def set_uvchannel(self, vray):
        uvw_channel = self.uvw_channel
        if uvw_channel is not None:
            prefix = self.eid.replace('@', '_') + '::'
            tex_placement = vray.utils.findByName(prefix + 'disp_place2dTexture2')
            for tex in tex_placement:
                tex.set('uvw_channel', uvw_channel)

    def _insert_static_smoothed_mesh(self, vray, node, disptex):
        mesh = node.get('geometry')
        if mesh is None:
            logging.warning( "inserting GeomStaticSmoothedMesh: No Mesh on %s %s" % (node.type(), node.name()))
            return
        elif mesh.type() == 'GeomStaticSmoothedMesh':
            ssm = mesh
        elif mesh.type() == 'GeomDisplacedMesh':
            ssm = vray.utils.create('GeomStaticSmoothedMesh',
                                    mesh.name() + '_for_' + node.name() + '@subdivGeom_by_VRAK')
            mesh = mesh.get('mesh')
            ssm.set('mesh', mesh)
            node.set('geometry', ssm)
        else:
            ssm = vray.utils.create('GeomStaticSmoothedMesh',
                                    mesh.name() + '_for_' + node.name() + '@subdivGeom_by_VRAK')
            ssm.set('mesh', mesh)
            node.set('geometry', ssm)

        ssm.set('displacement_tex_float', disptex)

        for param_name, value in self.get_params().iteritems():
            if param_name in ('targets', 'smooth_uv', 'dipslacement_tex', 'displacement_tex_float'):
                continue
            try:
                value = value.to_vray()
            except:
                pass
            if param_name is not 'uvw_channel':
                ssm.set(param_name, value)

        if self.smooth_uv in (True, False):
            ssm.get('mesh').set('smooth_uv', self.smooth_uv)

        self.set_uvchannel(vray)

    def cook(self, exec_context):
        targets = self.targets
        if not targets:
            exec_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(exec_context, targets)

        if plugins:
            displacement_bitmap = self._create_vrscene(exec_context)
            displacement_TexAColorOp = exec_context.get_vray().utils.create('TexAColorOp', self.eid + '__displacement_TexAColorOp')
            displacement_TexFloat = exec_context.get_vray().utils.create('TexFloat', self.eid + '__displacement_TexFloat')
            displacement_TexAColorOp.set('color_a', displacement_bitmap)
            displacement_TexFloat.set('input', displacement_TexAColorOp.output('red'))

            with exec_context.log_section('Setting SmoothedMesh on %d nodes.', len(plugins)):
                for plugin in plugins:
                    self._insert_static_smoothed_mesh(
                        exec_context.get_vray(), plugin, displacement_TexFloat,
                    )
        else:
            exec_context.log('No target node found to set render stats.')

    def _build_scene(self, scene, cook_context):
        displacement_bitmap_ent = self.get_sub_entity(cook_context, 'displacement_bitmap')
        if displacement_bitmap_ent is None:
            displacement_bitmap = SN_Color.create_plugin(scene, cook_context, self.eid + '__Default_displacement_bitmap',
                                                         scene.vray.color.Color(0, 0, 0))
        else:
            displacement_bitmap = displacement_bitmap_ent.get_plugin(scene, cook_context)

        self._material = displacement_bitmap

    def _create_vrscene(self, cook_context):
        scene = VRScene()
        self._build_scene(scene, cook_context)
        return scene

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.eid + '_material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.eid + '_texture')
