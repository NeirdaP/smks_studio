import time

from kabaret import flow

from smks_studio.flow.common.file.file import Dependencies


class SetStatusAction(flow.action.ChoiceValueSetAction):

    _task = flow.Parent(2)
    _tasks = flow.Parent(3)

    def run(self, button):
        super(SetStatusAction, self).run(button)
        self._task.touch()
        self._tasks.touch()


class SetDeprecatedAction(SetStatusAction):
    ICON = ('icons.status', 'OOP')
    VALUE_TO_SET = 'Deprecated'


class SetInProgressAction(SetStatusAction):
    ICON = ('icons.status', 'WIP')
    VALUE_TO_SET = 'In Progress'


class SetValidAction(SetStatusAction):
    ICON = ('icons.status', 'DONE')
    VALUE_TO_SET = 'Valid'


class VersionStatus(flow.values.ChoiceValue):

    WIP, DEPRECATED, VALID, RTK = 'In Progress','Deprecated','Valid','Retake'
    CHOICES = [WIP, DEPRECATED, VALID, RTK]

    in_progress = flow.Child(SetInProgressAction)
    deprecated = flow.Child(SetDeprecatedAction)
    valid = flow.Child(SetValidAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]


class Version(flow.Object):

    id = flow.Param(0, flow.values.IntValue).ui(editable=False)
    date = flow.Param().ui(editor="datetime").ui(editable=False)
    author = flow.Param("Unknown").ui(editable=False)
    filename = flow.Param("").ui(editable=False)
    status = flow.Param(VersionStatus.default(), VersionStatus)
    message = flow.Param("").ui(editable=False)

    def init(self, author, host, parent_path, filename, creation_time=time.time()):
        self.date.set(creation_time)
        self.author.user.set(author)
        self.filename.set(filename)

    def get_real_filename(self):
        filename = self.filename.get().rsplit('.', 1)
        return "%s-%s.%s" % (filename[0], self.name(), filename[1])

    def file_path(self):
        raise NotImplementedError()

    def summary(self):
        if self.status.get() != VersionStatus.default():
            return "%s (%s)" % (self.name(), self.status.get())
        else:
            return self.name()

    def get_icon_ref(self):
        if self.status.get() == 'In Progress':
            icon_name = "WIP"
        elif self.status.get() == 'Deprecated':
            icon_name = "OOP"
        elif self.status.get() == 'Valid':
            icon_name = "DONE"
        elif self.status.get() == 'Retake':
            icon_name = "RTK"
        else:
            icon_name = self.status.get()
        return ("icons.status", icon_name)


class ProductVersions(flow.Map):

    product = flow.Parent()
    _versions_count = flow.Param(0, flow.values.IntValue)

    @classmethod
    def mapped_type(cls):
        return ProductVersion

    def columns(self):
        return ['Version', 'Time', 'Author', 'Status', 'Message']

    def _fill_row_cells(self, row, version):
        row.update(
            dict(
                Version=version.name(),
                Time=time.ctime(version.date.get()),
                Status=version.status.get(),
                Author=version.author.summary(),
                Message=version.message.get().strip().replace('\n', ' | '),
            )
        )

    def _fill_row_style(self, style, version, row):
        style['icon'] = version.get_icon_ref()

    def mapped_names(self, page_num=0, page_size=None):
        return reversed(super(ProductVersions, self).mapped_names(page_num, page_size))

    def new_version(self, author, host, path):
        version_id = self._versions_count.get()
        self._versions_count.incr()
        name = "V%03d" % self._versions_count.get()
        version = self.add(name)
        version.init(author, host, path, self.product.filename())
        version.id.set(version_id)
        return version

    def add(self, name, object_type=None):
        version = super(ProductVersions, self).add(name, object_type)
        self.product.head_version.product_version.set(version)
        return version

    def clear(self):
        for version in self.mapped_items():
            version.author.set(None)
        super(ProductVersions, self).clear()


class ProductVersion(Version):

    product = flow.Parent(2)

    comment = flow.Param("").ui(editor="textarea")
    status = Version.status.ui(editable=False)
    dependencies = flow.Child(Dependencies)
    # outputs = flow.Child(ProductOutputs)


class ProductVersionRef(flow.Object):

    product_version = flow.Connection(ProductVersion).ui(editable=False)

    def summary(self):
        if self.product_version.get():
            return self.product_version.get().name()
        return ""
