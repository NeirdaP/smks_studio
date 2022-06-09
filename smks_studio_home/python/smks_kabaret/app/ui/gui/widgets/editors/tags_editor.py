from six import string_types as basestring

from kabaret.app.ui.gui.widgets.editors.interface import Editor_Interface
from guibedos.widgets.tag_bar import TagBar


class TagsEditor(TagBar, Editor_Interface):
    """
    Tags text field
    Editor Type Names:
        tag, tags
    Options:
        presets: list of predefined values
    """

    @classmethod
    def can_edit(cls, editor_type_name):
        return editor_type_name in ('tag', 'tags')

    def __init__(self, parent, options):
        TagBar.__init__(self, parent)
        Editor_Interface.__init__(self, parent)
        self.setStyleSheet("")
        self.apply_options(options)
        self.tags_changed.connect(self.apply)

    def apply_options(self, options):
        if 'presets' in options:
            self.autocompletables = options["presets"]

    def set_editable(self, b):
        '''
        Must be implemented to prevent editing if b is False.
        Visual cue show also be given to the user.
        '''
        # self.setReadOnly(not b)
        self.setEnabled(b)

    def update(self):
        super(TagsEditor, self).update()
        value = self.fetch_value()
        if isinstance(value, basestring):
            value = value.split()
        self.blockSignals(True)
        self.set_tags(value)
        self.blockSignals(False)
        self._on_updated()

    def get_edited_value(self):
        return self.tags

    def _show_edited(self):
        self.setProperty('edited', True)
        self.style().polish(self)

    def _show_applied(self):
        '''
        Must be implemented to show that the displayed value
        as been saved.
        In a clean scenario, applying edits will trigger an update()
        and this state should disapear.
        If you are using the Editor without this kind of round trip,
        you can call update here.
        '''
        self.setProperty('applying', True)

    def _show_clean(self):
        '''
        Must be implemented to show that the displayed value is
        up to date.
        '''
        self.setProperty('edited', False)
        self.setProperty('applying', False)
        self.style().polish(self)

    def _show_error(self, error_message):
        '''
        Must be implemented to show that the given error occured.
        '''
        self.setProperty('error', True)
        self.style().polish(self)
        self.setToolTip('!!!\nERROR: %s' % (error_message,))

    def sizeHint(self):
        return self.minimumSize()
