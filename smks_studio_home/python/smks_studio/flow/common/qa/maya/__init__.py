import sqarf



class MayaTests(sqarf.QATest):
    """
    Tests done inside maya.
    """

    def relevant_for(self, context):
        try:
            import maya.cmds
        except ImportError:
            return False, "Not inside maya."
        return True, "Let's do it."
        