from ..._base_entities import Light, Param, BoolParam, EntityWithTargets
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory


@VRAKLightsFactory.register
class NodeToLightMesh(Light, EntityWithTargets):
    # vray type: LightOmni

    targets = Param('*')

    color = Param(Color(1, 1, 1))
    intensity = Param(10)

    affectDiffuse = BoolParam(True)
    affectSpecular = BoolParam(True)
    affectReflections = BoolParam(True)

    causticMult = Param(1)
    causticSubdivs = Param(1000)

    shadows = BoolParam(True)

    def __init__(self, eid, **param_values):
        super(NodeToLightMesh, self).__init__(eid, **param_values)

    @Light.exec_name
    def create_selector(self, exec_context):
        super(NodeToLightMesh, self).create_selector(exec_context)

    def apply_gizmo_before_render(self, cook_context):
        pass

    def cook(self, cook_context):
        super(NodeToLightMesh, self).cook(cook_context)

        targets = self.targets
        nodes = self.get_nodes_from_pattern(cook_context, targets)
        vray = cook_context.get_vray()
        available_params = vray.utils.getTypeParams("LightMesh")

        for node in nodes:
            name = 'VRAK_MeshLight_' + node.name()
            light_plugin = vray.utils.create('LightMesh', name)
            self.configure_plugin(cook_context, light_plugin)
            light_plugin.set('enabled', True)

            for param in node.params(onlyExisting=True):
                if param in available_params:
                    light_plugin.set(param, node.get(param))
            node.set("visible", False)
