

import sqarf


class BlenderTests(sqarf.QATest):
    """
    Tests done inside Blender.
    """

    def relevant_for(self, context):
        try:
            import bpy
        except ImportError:
            return False, "Not inside blender."
        return True, "Let's do it."
