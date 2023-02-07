import time
from getpass import getuser

from kabaret import flow

from smks_kabaret.flow import SmksObject, VirtualChild
from smks_studio.flow.common.action.environment import Environment
from smks_studio.flow.common.dispatcher import submit as dispatcher_submit, Dispatcher_MIXIN


class DispatcherJob(SmksObject, Dispatcher_MIXIN):
    """
    Describe a dispatcher job submitted from the asset manager
    It is used mainly to store a custom dcc environment
    """

    job_id = flow.Param().ui(editable=False)
    timestamp = flow.Param().ui(editor="datetime").ui(editable=False)
    user = flow.Param().ui(editable=False)
    settings = flow.Param().ui(editable=False)
    environment = VirtualChild(Environment)

    def configure(self, job_id, settings, environment):
        self.job_id.set(job_id)
        self.timestamp.set(time.time())
        self.user.set(getuser())
        self.settings.set(settings)
        if environment:
            VirtualChild.override_child_type(self.environment, environment.__class__)
            self.environment.copy(environment)


class RenderJob(DispatcherJob):
    """
    May be obsolete
    """
    pass


class DispatcherJobs(flow.Map, Dispatcher_MIXIN):
    """
    list of dispatcher jobs submitted submitted from the asset manager
    """
    _dispatcher_group = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return DispatcherJob

    def columns(self):
        return ["ID", "Created", "By"]

    def rows(self):
        page_num = self.current_page_num()
        page_size = self.page_size()
        rows = []
        for item in reversed(self.mapped_items(page_num, page_size)):
            rows.append(self.row(item))
        return rows

    def _fill_row_cells(self, row, item):
        ts = item.timestamp.get()
        row.update(dict(
            ID=item.job_id.get(),
            Created=time.ctime(ts),
            By=item.user.get(),
        ))

    def get_job_from_id(self, id):
        job_entry_name = 'Job%s' % id
        return self.get_mapped(job_entry_name)

    def add(self, id, object_type=None):
        job_entry_name = 'Job%s' % id
        return super(DispatcherJobs, self).add(job_entry_name)


class RenderJobs(DispatcherJobs):
    """
    list of RenderJob
    since RenderJob does not have specific attributes anymore, this class
    may be obsolete
    """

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
