from smks_studio.flow.common.dispatcher import submit as muster_submit


class RenderJob(muster_submit.DispatcherJob):
    pass


class RenderJobs(muster_submit.DispatcherJobs):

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

