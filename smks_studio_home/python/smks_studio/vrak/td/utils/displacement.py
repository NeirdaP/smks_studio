'''

GeomStaticSmoothedMesh AnimBake__head_msh_mesh@mesh5@subdivGeometry {
  mesh=AnimBake__head_msh_mesh@mesh5;
  displacement_tex_float=AnimBake__head_msh_mesh@displTexFloat;
  displacement_amount=1;
  displacement_shift=-0.5;
  keep_continuity=0;
  cache_normals=0;
  static_subdiv=1;
  use_globals=0;
  view_dep=1;
  edge_length=4;
  max_subdivs=4;
  use_bounds=0;
  preserve_map_borders=1;
  classic_catmark=0;
}

'''
import os

from vrak.entities._base_entities import GeomWithTargets, Param
from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject
from vrak.entities.value_types import Color
import fnmatch


class DisplacementMesh(GeomWithTargets):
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
    use_bounds = Param(0)
    min_bound = Param(Color(-0.5,-0.5,-0.5))
    max_bound = Param(Color(0.5, 0.5, 0.5))

    def get_report(self, app):
        report = super(SmoothedMesh, self).get_report(app)
        report += '<pre>smooth_uv : True = force smooth, False = force no smooth, anything else = do nothing</pre>'
        return report

    def create_map(self, vray):

        scene_file = os.path.normpath(__file__ + '/../displacement.vrscene').replace('\\', '/')
        prefix = self.eid.replace('@', '_') + '::'
        # vray.utils.appendSceneContent(scene_file, prefix) does not work for several assignations :/
        vray.utils.addSceneContent(scene_file, prefix)

        try:
            tex_file = str(self.dipslacement_tex)
        except Exception, err:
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
            tex_placement = vray.utils.findByName(prefix+'disp_place2dTexture2')
            for tex in tex_placement:
                tex.set('uvw_channel', uvw_channel)


    def _insert_static_smoothed_mesh(self, vray, node, disptex):
        mesh = node.get('geometry')
        if mesh is None:
            print "WARNING: inserting GeomStaticSmoothedMesh: No Mesh on %s %s" % (node.type(), node.name())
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


    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return

        # TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!
        with cook_context.log_section('Finding target nodes.'):
            nodes = None  # cache of node plugins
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
                        matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)

        # disptex = cook_context.get_vray().utils.findByName('*max_displTexFloat')
        if plugins:
            disptex = None
            try:
                if self.dipslacement_tex is not None:
                    disptex = self.create_map(cook_context.get_vray())
                    cook_context.log('Creating displacement map')
            except Exception, e:
                print e

            with cook_context.log_section('Setting SmoothedMesh on %d nodes.', len(plugins)):
                for plugin in plugins:
                    self._insert_static_smoothed_mesh(
                        cook_context.get_vray(), plugin, disptex,
                    )
        else:
            cook_context.log('No target node found to set render stats.')



