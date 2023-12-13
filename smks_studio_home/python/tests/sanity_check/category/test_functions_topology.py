from unittest.mock import Mock

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from tests.sanity_check.category.CustomTestCase import CustomTestCase
from tests.sanity_check.category.maya_script_help_to_test import *


class TestSanityCheckTopology(CustomTestCase):
    # ToDo : test with polyPlatonic or polyPyramid

    def tearDown(self) -> None:
        """
        Clean the maya scene between every test
        """
        clean_maya_scene()

    def test_triangle(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import triangle_fnc

        create_simple_set_output()
        result = triangle_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

        clean_maya_scene()
        create_sphere_set_output()
        result = triangle_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING, "nb triangles")

    def test_ngon(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import ngon_fnc

        create_simple_set_output()
        result = ngon_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

        clean_maya_scene()
        create_cone_set_output()
        result = ngon_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING, "Warning")

    def test_star(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import stars_fnc

        create_simple_set_output()
        result = stars_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

        clean_maya_scene()
        create_sphere_set_output()
        result = stars_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING, "Warning")

    def test_intermediate_shape(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
            intermediate_shape_fnc
        create_simple_set_output()
        result = intermediate_shape_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

    def test_ghost_shapes(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
            ghost_shapes_fnc
        create_simple_set_output()
        result = ghost_shapes_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

    def test_mesh_without_uv(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
            uvs_presence_fnc
        create_simple_set_output()
        result = uvs_presence_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")

    # def test_check_uv_bounds_uv(self):
    #     from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
    #         check_uv_bounds_fnc
    #     create_simple_set_output()
    #     result = check_uv_bounds_fnc(self.SET_LIST)
    #     self.assertEqual(result.state, State.WARNING, "Warning")

    # def test_overlapping_uv_uv(self):
    #     from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
    #         overlapping_uv_fnc
    #     result = overlapping_uv_fnc(self.SET_LIST)
    #     self.assertEqual(result.state, State.ERROR, "empty set")
    #
    #     create_simple_set_output()
    #     result = overlapping_uv_fnc(self.SET_LIST)
    #     self.assertEqual(result.state, State.WARNING, "Warning")

    def test_pivot_point_fnc(self):
        from smks_studio.flow.burrow.sanity_check.Script.functions_topology import \
            pivot_point_fnc
        create_simple_set_output()
        result = pivot_point_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.VALID, "OK")
        cmds.xform("test_output", pivots=[1.0, 2.3, 9.5])
        result = pivot_point_fnc(self.SET_LIST)
        self.assertEqual(result.state, State.WARNING, "Warning")
