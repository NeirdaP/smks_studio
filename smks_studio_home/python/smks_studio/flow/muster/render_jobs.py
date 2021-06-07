# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import contextlib

import kabaret.flow as flow

from . import submit as muster_submit


class ResubmitAction(muster_submit.SubmitAction):
    _folder = flow.Parent(5)
    _muster_group = flow.Parent(3)
    _job = flow.Parent()

    reset_all_settings = flow.Child(flow.Object).ui(hidden=True)

    OK_MISSING = 'Only Missing'

    def __init__(self, parent, name):
        super(ResubmitAction, self).__init__(parent, name)
        self.only_missing = False

    def get_muster_group(self):
        return self._muster_group

    def get_settings(self):
        return self

    def get_buttons(self):
        self.message.set('Submit a render job to Muster:')
        return [self.CANCEL, self.OK, self.OK_MISSING]

    def reset(self):
        return

    def as_dict(self):
        settings = self._job.settings.get()

        if self.only_missing:
            muster_group = self.get_muster_group()
            render_folders = muster_group.get_render_folders()
            first = settings['sequence.first']
            last = settings['sequence.last']
            try:
                frames = render_folders.invalid_frames(version=settings['version'], first=first, last=last)
            except RuntimeError:
                pass
            else:
                if not frames:
                    raise RuntimeError("There is no invalid frames")
                settings['sequence.custom_frames'] = muster_group.get_muster().format_frames_value_from_list(frames)
        return settings

    @contextlib.contextmanager
    def configure_draft(self):
        return

    def do_submit(self):
        import json

        muster_group = self.get_muster_group()

        project = self.root().project()
        muster = project.muster
        project_name = muster_group.get_project_name()
        project_tools_path = muster_group.get_project_tools_path()
        dept = muster_group.get_dept()
        scene_object = muster_group.get_render_file_object()
        vrak_object = muster_group.get_vrak_object()
        render_folders = muster_group.get_render_folders()
        project_path = muster_group.get_project_path()
        settings = self.get_settings().as_dict()
        environment = muster_group.get_environment(scene_object)

        template_params = {
            'KABARET_CLUSTER_ARGS':
                ('string', json.dumps(self.root().session().cmds.Cluster.get_connection_info())),
            'ENV_OID': ('string', environment.oid() if environment else ''),
            'JOBS_OID': ('string', muster_group.jobs.oid()),
        }

        job_ids = muster_group._submit_job(
            muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, project_path,
            settings, environment, template_params
        )

        for job_id in job_ids:
            job = muster_group.jobs.add(job_id)
            job.configure(job_id, settings, environment)
        return job_ids

    def process(self, button):
        import logging
        self.only_missing = button == self.OK_MISSING
        try:
            job_ids = self.do_submit()
        except RuntimeError as e:
            logging.getLogger("kabaret.smks_studio.muster").error("%s\nNothing has been submitted !" % e)
            return
        self._muster_group.jobs.touch()
        if job_ids:
            logging.getLogger("kabaret.smks_studio.muster").info("Jobs %s have been submitted." % job_ids)
        else:
            logging.getLogger("kabaret.smks_studio.muster").error("Nothing has been submitted !")


class RenderJob(muster_submit.MusterJob):
    resubmit = flow.Child(ResubmitAction)


class RenderJobs(muster_submit.MusterJobs):

    def __init__(self, parent, name):
        super(RenderJobs, self).__init__(parent, name)
        self._mapped_types.set(dict())

    @classmethod
    def mapped_type(cls):
        return RenderJob

    def _get_mapped_item_type(self, mapped_name):
        try:
            object_qualified_type_name = self._mapped_types.get_key(mapped_name)
            object_type = self._mng.qualified_type_name_to_type(
                object_qualified_type_name
            )
        except (ImportError, KeyError):
            object_type = self.mapped_type()
        return object_type

    def columns(self):
        return super(RenderJobs, self).columns() + ["Version"]

    def _fill_row_cells(self, row, item):
        super(RenderJobs, self)._fill_row_cells(row, item)
        settings = item.settings.get() or {}
        row["Version"] = settings.get("version", "")

