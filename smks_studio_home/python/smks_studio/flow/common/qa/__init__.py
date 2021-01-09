
import sqarf
from kabaret import sqarf_flow



class SupaQATests(sqarf.QATest):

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
