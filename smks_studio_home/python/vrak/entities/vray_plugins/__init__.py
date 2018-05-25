'''



'''


from .._base_entities import Util, Render, Param
from .factory import VrayPluginFactory

from . import settings # will register setting entity types 

from ..value_types import Transform, Matrix, Vector

@VrayPluginFactory.register
class RenderView(Render):
    aperture = Param(0.10000000149011612)
    clipping = Param(False)
    clipping_far = Param(10000.0)
    clipping_near = Param(0.10000000149011612)
    dont_affect_settings = Param(None)
    focalDistance = Param(1.0)
    fov = Param(0.95002150535583496)
    frame_samples = Param(2)
    lens_rotation = Param(0.0)
    orthographic = Param(False)
    orthographicWidth = Param(10.0)
    transform = Param(
        Transform(
            Matrix(
                Vector(0.707107, 0.000000, -0.707107), 
                Vector(-0.331295, 0.883452, -0.331295), 
                Vector(0.624695, 0.468521, 0.624695)
            ), 
            Vector(2.736351, 2.052263, 2.736351)
        )
    )
    use_scene_offset = Param(None)
    zoom = Param(1.0)

    