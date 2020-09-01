from six import string_types

from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param, BoolParam
from vrak.entities.value_types import Color


class CameraTweak(UtilWithTargets):

    targets = Param('*')

    film_width = Param()
    focal_length = Param()
    target_distance = Param()

    center_bias = Param()
    anisotropy = Param()
    use_dof = BoolParam(False)
    use_moblur = BoolParam(False)

    def pre_cook(self, exec_context):
        targets = self.targets

        nodes = self.get_nodes_from_pattern(exec_context, targets, 'CameraPhysical')

        if not nodes:
            exec_context.debug_log("No target found for %r" % self.eid)
            return

        with exec_context.log_section('Apply Camera Tweak'):
            for node in nodes:
                for k, v in self.get_params().items():
                    if k == "targets":
                        continue
                    if v is None or (isinstance(v, string_types) and not v):
                        continue
                    node.set(k, v)
