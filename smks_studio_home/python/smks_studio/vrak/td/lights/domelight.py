import os
import math

from vrak.entities.value_types import File
from vrak.entities._base_entities import Light, Param


class DomeLight(Light):
    
    intensity = Param(1)
    subdivs = Param(1)
    invisible = Param(True)
    tex_resolution = Param(512)
    angle = Param(0)
    tex_path = Param(File("L:/IMAGESBANK/TEXTURE/_ENV/HDRI/Luxo-Jr_4000x2000.exr"))

    def __init__(self, eid, **param_values):
        super(DomeLight, self).__init__(eid, **param_values)
        self._material_plugin = None
    
    def _create_all(self, vray):
        scene_file = os.path.join(os.path.dirname(__file__), 'domelight.vrscene').replace('\\', '/')
        prefix = self.eid+'::'
        vray.utils.addSceneContent(scene_file, prefix)

        light_plugin_name = prefix + 'VRayLightDomeShape1'
        light_plugin = vray.utils.findByName(light_plugin_name)[0]
        light_plugin.set('intensity',  self.intensity)
        light_plugin.set('subdivs', self.subdivs)
        light_plugin.set('invisible', self.invisible)
        light_plugin.set('tex_resolution', self.tex_resolution)

        env_tex_plugin_name = prefix+'light_pixar_VRayPlaceEnvTex1'
        env_tex_plugin = vray.utils.findByName(env_tex_plugin_name)[0]
        angle = float(self.angle)
        uvw_matrix = vray.matrix.Matrix(vray.vector.Vector(math.cos(math.radians(angle)),
                                                           math.sin(math.radians(angle)),
                                                           0),
                                        vray.vector.Vector(0, 0, 1),
                                        vray.vector.Vector(math.sin(math.radians(angle)),
                                                           -math.cos(math.radians(angle)),
                                                           0))
        env_tex_plugin.set('uvw_matrix', uvw_matrix)

        bitmap_plugin_name = prefix+'bitmapBuffer_0_g1_0'
        bitmap_plugin = vray.utils.findByName(bitmap_plugin_name)[0]
        tex_path = str(self.tex_path.evaluated())
        bitmap_plugin.set('file', tex_path)

    def cook(self, cook_context):
        self._create_all(cook_context.get_vray())
