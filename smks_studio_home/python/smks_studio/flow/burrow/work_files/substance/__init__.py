# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.file.substance import SubstanceProject

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class SubstanceWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return SubstanceProject

    def build_work(self, job, worker):
        import shutil

        super(SubstanceWork, self).build_work(job, worker)
        project = self.root().project()
        base_file = project.common_resources.surfacing_base_file.get_direct_read_path()
        shutil.copyfile(base_file, self.file.working_path())
        if job.do_publish.get():
            self.file.do_publish("Initialize", job.do_validate.get())

