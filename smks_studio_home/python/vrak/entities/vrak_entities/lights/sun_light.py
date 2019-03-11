from vrak.entities._base_entities import Light, Param
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector
from vrak.entities.vrak_entities.factory import VRAKLightsFactory

from vrak.entities.vrak_entities.gizmo import LightGizmo


class SunLightGizmo(LightGizmo):

    MAYA_TRANSLATE = {
        "intensity_multiplier": "intensityMult"
    }

    def _get_target_name(self):
        return self._maya_gizmo_name()[1:] + 'Target'

    def _get_sun_name(self):
        return self._maya_gizmo_name() + 'Sun'

    def _get_shape_name(self):
        return self._maya_gizmo_name() + 'Shape'

    def _get_root_name(self):
        return self._maya_gizmo_name()

    def get_vray_plugins(self, exec_context):
        plugin_name = self._get_shape_name().replace(':', '__')
        plugin_name = plugin_name[1:]
        plugins = exec_context.get_vray().utils.findByName(plugin_name)
        if not plugins:
            exec_context.log('Gizmo Plugin not found: %r (cannot apply it).', plugin_name)
            return None
        return plugins[0]

    def _get_light_name(self):
        return '|'.join((self._get_root_name(), self._get_sun_name(), self._get_shape_name()))

    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Create a VRay Sun as gizmo:
        sun_root = maya.cmds.createNode('transform', n=self._get_root_name())
        sun = maya.cmds.createNode('VRayGeoSun', n=self._get_sun_name(), p=sun_root)
        sun_shape = maya.cmds.shadingNode('VRaySunShape', n=self._get_shape_name(), asLight=True, p=sun)

        target_tr = maya.cmds.createNode('transform', n=self._get_target_name(), p=sun)
        target = maya.cmds.shadingNode('VRaySunTarget', asLight=True, p=target_tr, n='SunTarget')
        
        maya.cmds.connectAttr(target+'.source', sun+'.target', f=True)
        maya.cmds.setAttr(sun+'.greset', True)

    def apply_from_maya(self, exec_context):
        super(SunLightGizmo, self).apply_from_maya(exec_context)
        target_name = self._get_target_name()

        maya = exec_context.get_maya()
        maya_matrix = maya.cmds.xform(target_name, q=True, m=True, ws=True)

        vrak_transform = self.maya_matrix_to_vrak_transform(maya_matrix)
        self._apply_to_entity(exec_context, target_transform=vrak_transform)

    def apply_to_maya(self, exec_context):
        super(SunLightGizmo, self).apply_to_maya(exec_context)
        target_name = self._get_target_name()

        transform = self.entity.target_transform
        m = self.vray_transform_to_maya_matrix(transform.to_vray())

        maya = exec_context.get_maya()
        maya.cmds.xform(target_name, m=m)


@VRAKLightsFactory.register
class SunLight(Light):
    transform = Param(Transform(Matrix(Vector(0.9649608, -1.290401e-017, -0.2623943), Vector(-0.2439826, 0.3679841, -0.8972514), Vector(0.09655693, 0.929832, 0.3550903)), Vector(0.9655693498832857, 9.298320585517349, 3.550902718958975)))
    target_transform = Param(Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 0, 0)))
    turbidity = Param(7)
    ozone = Param(0.35)
    intensity_multiplier = Param(0.02)
    filter_color = Param(Color(1, 1, 1))
    ground_albedo = Param(Color(0.5, 0.5, 0.5))
    blend_angle = Param(5.739171)
    horizon_offset = Param(0)
    size_multiplier = Param(10)
    up_vector = Param(Vector(0, 1, 0))
    invisible = Param(0)
    horiz_illum = Param(25000)
    sky_model = Param(3)
    shadows = Param(1)
    atmos_shadows = Param(1)
    shadowBias = Param(0.02)
    shadow_subdivs = Param(32)
    shadow_color_tex = Param(AColor(0, 0, 0, 1))
    photon_radius = Param(50)
    photonSubdivs = Param(500)
    causticSubdivs = Param(1000)
    diffuseMult = Param(1)
    causticMult = Param(1)
    enabled = Param(1)
    affectDiffuse = Param(1)
    affectSpecular = Param(1)
    diffuse_contribution = Param(1)
    specular_contribution = Param(1)

    def __init__(self, eid, **param_values):
        super(SunLight, self).__init__(eid, **param_values)
        self._gizmo = SunLightGizmo(self)

    @Light.exec_name
    def Show_Gizmo(self, exec_context):
        self._gizmo.apply_to_maya(exec_context)

    @Light.exec_name
    def Apply_Gizmo(self, exec_context):
        self._gizmo.apply_from_maya(exec_context)

    def apply_gizmo_before_render(self, cook_context):
        self._gizmo.pre_cook(cook_context)
        
    def cook(self, cook_context):
        vray = cook_context.get_vray()
        name = 'VRAK_SunLight_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('SunLight', name)
        for name, value in self.iter_params():
            try:
                value = value.to_vray()
            except AttributeError:
                pass
            cook_context.debug_log('setting %s: %r', name, value) 
            light_plugin.set(name, value)
        
        # We must delete the default lighting since we added one light:
        defaultLighting_list = vray.utils.findByName('defaultLighting')
        if defaultLighting_list:
            for plugin in defaultLighting_list:
                vray.utils.delete(plugin)
