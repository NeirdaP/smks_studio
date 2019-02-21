'''

'''

from vrak.entities._base_entities import Light, Param
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector, from_vray_value
from vrak.entities.vrak_entities.factory import VRAKLightsFactory

from vrak.entities.vrak_entities.gizmo import MayaGizmo

class TD_SunLightTransformGizmo(MayaGizmo):

    def _maya_gizmo_name(self):
        return '|VRAK_GIZMO__'+self.entity.eid.replace('/', '__')
    
    def _maya_target_tr_name(self, long_name):
        return self._maya_gizmo_name()
        
    def _maya_target_node_name(self, long_name):
        name = self._maya_gizmo_name()+'_TARGET'
        if long_name:
            return self._maya_gizmo_name()+'|'+name
        return name
    
    def _maya_transform_node_name(self, long_name):
        name = self._maya_gizmo_name()+'_TR'
        if long_name:
            return self._maya_gizmo_name()+'|'+name
        return name
    
    def _maya_transform_shape_name(self, long_name):
        name = self._maya_gizmo_name()+'_TRShape'
        if long_name:
            return self._maya_transform_node_name(long_name)+'|'+name
        return name
    
    def _vray_gizmo_name(self, long_name):
        return self._maya_transform_shape_name(long_name).lstrip('|')
    
    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Create a VRay Sun as gizmo:
        sun_root = maya.cmds.createNode('transform', n=gizmo_name)
        sun_target = maya.cmds.shadingNode('VRaySunTarget', asLight=True, p=sun_root, n=self._maya_target_node_name(False))
        sun_tr = maya.cmds.createNode('VRayGeoSun', n=self._maya_transform_node_name(False), p=sun_target)
        sun = maya.cmds.shadingNode('VRaySunShape', n=self._maya_transform_shape_name(False), asLight=True, p=sun_tr)
        
        maya.cmds.connectAttr(sun_target+'.source', sun+'.target', f=True)
        maya.cmds.setAttr(sun_tr+'.greset', True)

    def apply_from_vrscene(self, exec_context):
        plugins = exec_context.get_vray().utils.findByName(self._vray_gizmo_name(False))
        if not plugins:
            # Try with long name
            plugins = exec_context.get_vray().utils.findByName(self._vray_gizmo_name(True))
            if not plugins:
                exec_context.log(
                    'Gizmo Plugin not found: cannot apply it (%r or %r)', 
                    self._vray_gizmo_name(False), self._vray_gizmo_name(True)
                )
                return
        exec_context.log('Gizmos found: %s', plugins)
        gizmo_plugin = plugins[0]
        
        transform = gizmo_plugin.get('transform')
        exec_context.log('Gizmos Transform: %s', transform)
        vrak_transform = from_vray_value(transform)

        target_transform = gizmo_plugin.get('target_transform')
        exec_context.log('Gizmos Target Transform: %s', target_transform)
        vrak_target_transform = from_vray_value(target_transform)
        
        self._apply_to_entity(
            exec_context, 
            transform=vrak_transform,
            target_transform=vrak_target_transform,
        )

    def apply_from_maya(self, exec_context):
        gizmo_name = self._maya_gizmo_name()
        self._ensure_exists_in_maya(exec_context, gizmo_name)
        
        maya = exec_context.get_maya()
        
        try:
            maya_transform = maya.cmds.xform(self._maya_transform_node_name(True), q=True, m=True)
            print "maya_transform", maya_transform
        except Exception:
            raise Exception('Fuck maya, could not run "maya.cmds.xform(%r)"'%(self._maya_transform_node_name(True),))
        vrak_transform = self.maya_matrix_to_vrak_transform(maya_transform)
        
        try:
            maya_target_transform = maya.cmds.xform(self._maya_target_tr_name(True), q=True, m=True, ws=True)
            print "maya_target_transform", maya_target_transform
        except Exception:
            raise Exception('Fuck maya, could not run "maya.cmds.xform(%r)"'%(self._maya_target_tr_name(True),))
        vrak_target_transform = self.maya_matrix_to_vrak_transform(maya_target_transform)
        
        
        self._apply_to_entity(exec_context, transform=vrak_transform, target_transform=vrak_target_transform)

    def apply_to_maya(self, exec_context):
        self._ensure_exists_in_maya(exec_context, self._maya_gizmo_name())
        
        maya = exec_context.get_maya()
        
        transform = self.entity.transform
        maya_transform = self.vray_transform_to_maya_matrix(transform.to_vray())
        
        target_transform = self.entity.target_transform
        maya_target_transform = self.vray_transform_to_maya_matrix(target_transform.to_vray())

        print "maya_transform", maya_transform
        print "maya_target_transform", maya_target_transform
        
        maya.cmds.xform(self._maya_transform_node_name(True), m=maya_transform)
        maya.cmds.xform(self._maya_target_tr_name(True), m=maya_target_transform, ws=True)
    
    def delete_from_vrscene(self, exec_context):
        vray = exec_context.get_vray()
        plugins = vray.utils.findByName(self._vray_gizmo_name(False))
        if not plugins:
            plugins = vray.utils.findByName(self._vray_gizmo_name(True))
        for plugin in plugins:
            vray.utils.delete(plugin)


@VRAKLightsFactory.register
class TD_VrakSunLight(Light):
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
        super(TD_VrakSunLight, self).__init__(eid, **param_values)
        self._gizmo = TD_SunLightTransformGizmo(self)
        
    @Light.exec_name
    def Show_Gizmo(self, exec_context):
        self._gizmo.apply_to_maya(exec_context)
        
    @Light.exec_name
    def Apply_Gizmo(self, exec_context):
        self._gizmo.apply_from_maya(exec_context)

    def pre_cook(self, cook_context):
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
                