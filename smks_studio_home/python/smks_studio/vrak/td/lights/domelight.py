'''



app.ctrl().session().plugins()._entity_factories._factories[-1]


'''
import os
import math

from vrak.entities.value_types import AColor, Color, File
import vrak.entities._base_entities #import Shader, Param

class DomeLight(vrak.entities._base_entities.Light):
    
    intensity = vrak.entities._base_entities.Param(1)
    subdivs = vrak.entities._base_entities.Param(1)
    invisible = vrak.entities._base_entities.Param(True)
    tex_resolution = vrak.entities._base_entities.Param(512)
    angle = vrak.entities._base_entities.Param(0)
    tex_path = vrak.entities._base_entities.Param(File("L:/IMAGESBANK/TEXTURE/_ENV/HDRI/Luxo-Jr_4000x2000.exr"))

    def __init__(self, eid, **param_values):
        print '+=+=_+_+_+_+_+', eid, param_values
        print '--++++++', self, self.__class__, DomeLight, isinstance(self, DomeLight)
        super(DomeLight, self).__init__(eid, **param_values)
        self._material_plugin = None
    
    def _create_all(self, vray):
        scene_file = os.path.normpath(__file__+'/../domelight.vrscene').replace('\\', '/')
        prefix = self.eid.replace('@', '_')+'::'
        #vray.utils.appendSceneContent(scene_file, prefix) does not work for several assignations :/
        vray.utils.addSceneContent(scene_file, prefix)

        try:
            intensity = self.intensity
            subdivs = self.subdivs
            invisible = self.invisible
            tex_resolution = self.tex_resolution
        except Exception, err:
            raise Exception('Invalid Value for parameter "intensity" of %r (%s)'%(self.eid, err))
        else:
            intensity_plugin_name = prefix+'VRayLightDomeShape1'
            plugins = vray.utils.findByName(intensity_plugin_name)
            if not plugins:
                raise Exception('?!? Could not find the %r plugin I just created :/'%(intensity_plugin_name,))
            else:
                plugins[0].set('intensity', intensity)
                plugins[0].set('subdivs', subdivs)
                plugins[0].set('invisible', invisible)
                plugins[0].set('tex_resolution', tex_resolution)

        try:
            angle = self.angle
        except Exception, err:
            raise Exception('Invalid Value for parameter "angle" of %r (%s)'%(self.eid, err))
        else:
            angle_plugin_name = prefix+'light_pixar_VRayPlaceEnvTex1'
            plugins = vray.utils.findByName(angle_plugin_name)
            if not plugins:
                raise Exception('?!? Could not find the %r plugin I just created :/'%(angle_plugin_name,))
            else:
                try:
                    plugins[0].set('uvw_matrix', vray.matrix.Matrix(vray.vector.Vector(math.cos(math.radians(angle)), math.sin(math.radians(angle)), 0), vray.vector.Vector(0, 0, 1), vray.vector.Vector(math.sin(math.radians(angle)), -math.cos(math.radians(angle)), 0)))
                except Exception, e:
                    print 'error :::', e
        try:
            tex_path = str(self.tex_path.evaluated())
        except Exception, err:
            raise Exception('Invalid Value for parameter "tex_path" of %r (%s)'%(self.eid, err))
        else:
            tex_path_plugin_name = prefix+'bitmapBuffer_0_g1_0'
            plugins = vray.utils.findByName(tex_path_plugin_name)
            if not plugins:
                raise Exception('?!? Could not find the %r plugin I just created :/'%(tex_path_plugin_name,))
            else:
                plugins[0].set('file', tex_path)


    def cook(self, cook_context):
        self._create_all(cook_context.get_vray())
