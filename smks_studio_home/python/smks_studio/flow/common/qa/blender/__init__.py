

import sqarf


class BlenderTests(sqarf.QATest):

    def relevant_for(self, context):
        try:
            import bpy
        except ImportError:
            return False, "Not inside blender."
        