from kabaret import flow
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, RunJobAction, SingleRunningJobs
from smks_kabaret.flow import SmksObject


class SubmitSanityChecksAction(RunJobAction):

    def _configure_job(self, job, button):
        pass


class MayaSanityChecksJob(MayaLocalJob):
    _work = flow.Parent(3)

    def run_job(self, worker):
        sanity_check_list = self._work.sanity_checks()
        for i, sanity_check in enumerate(sanity_check_list):
            self.set_progress(i, len(sanity_check_list), sanity_check)
            sanity_check().run(worker)
        self.set_progress(len(sanity_check_list), len(sanity_check_list), "Done")


class SanityCheckJobs(SingleRunningJobs):
    group = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return MayaSanityChecksJob


class MayaSanityCheck(object):

    def run(self, worker):

        for i in range(1000):
            worker.set_sub_progress(i, 1000, "Step {}".format(i))


class SanityChecksGroup(SmksObject):
    ICON = "job"

    submit = flow.Child(SubmitSanityChecksAction)
    jobs = flow.Child(SanityCheckJobs).ui(sort_by="Date", sort_order="desc", expanded=True)
"""


class IsEnough(QATest):

    def test(self, context):
        print("AAAAAAAAAAAAAAAAA")
        print(context)
        value = context['value']
        minimum = context['minimum']
        if value > 2*minimum:
            context['pass_iseven_test'] = True

        if value > minimum:
            return True, "Got more that {}.".format(
                minimum
            )
        else:
            return False, "{} is not enough !".format(
                value
            )


class IsEven(QATest):

    def test(self, context):
        if context['value'] % 2:
            return False, "not even a little bit even"
        else:
            return True, "even in even"


class TestGroup(QATest):

    def get_sub_test_types(self):
        return [IsEven]

    def test(self, context):
        context['minimum'] = 10


if __name__ == '__main__':

    session = Session()
    session.register_test_types([TestGroup])

    session.context_set(value=10)
    print(session._context.to_dict())
    result = session.run()
    print(result.passed())
    assert result.failed()

    session.context_set(value=5)
    result = session.run()
    session.register_exporter.get_export_content()
    html_tree_export.test_to_html_tree(TestGroup(), 0)
    print(a)
    # This run will skip the IsEven test:
    session.context_set(value=30)
    result = session.run()
    print(result)
"""




