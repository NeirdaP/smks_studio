
import sqarf
from kabaret import sqarf_flow

from .blender import BlenderTests
from .maya import MayaTests


class SupaQATests(sqarf.QATest):
    """
    This is the Root of all Test.

    Well, at least for Supamonks ^^
    """
    def get_sub_test_types(self):
        return [BlenderTests, MayaTests]

    def relevant_for(self, context):
        try:
            tested = context['TESTED']
        except KeyError:
            return False, 'Nothing to test in context.'
        except:
            return True, 'Testing {}'.format(tested.oid())

class QARun(sqarf_flow.QARun):

    def get_test_types(self):
        return [SupaQATests]
