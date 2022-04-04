import getpass
import time
import os

from kabaret import flow


from smks_studio.flow.common.action.edit_action import EditAction, SublimeTextEditor, ExploreEditAction


def can_edit():
    return getpass.getuser() in ('firegreen', 'dee', 'safran', 'mranchon')


class NewsChoice(flow.values.ChoiceValue):
    _parent = flow.Parent()

    STRICT_CHOICES = False

    def __init__(self, parent, name):
        super(NewsChoice, self).__init__(parent, name)
        self.only_enable = False
        self.only_disable = False

    @staticmethod
    def _choices(only_enable, only_disable):
        import os
        import fnmatch

        _return = []
        for file in sorted(os.listdir(NewsUtils.NEWS_FOLDER), reverse=True):
            if fnmatch.fnmatch(file, "*.html") and\
                    (not only_enable or not file.startswith('_')) and\
                    (not only_disable or file.startswith('_')):
                _return.append(file)
        return _return

    def choices(self):
        return self._choices(self.only_enable, self.only_disable)

    @staticmethod
    def get_default(only_enable=False, only_disable=False):
        try:
            return NewsChoice._choices(only_enable, only_disable)[0]
        except IndexError:
            return ''


class EditNewsAction(EditAction):
    _parent = flow.Parent()
    at_date = flow.Param('', NewsChoice)

    OK, CANCEL = 'Ok', 'Cancel'

    @classmethod
    def get_default_executable(cls, button):
        return SublimeTextEditor.get_default_executable('')

    def needs_dialog(self):
        return True

    def _get_edited_path(self, button):
        return os.path.join(self._parent.NEWS_FOLDER, self.at_date.get())

    def get_buttons(self):
        self.at_date.set(NewsChoice.get_default())
        if not can_edit():
            self.message.set("<font color='#F05656'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit news:")
        return ['Open']

    def run(self, button):
        if button != self.CANCEL:
            return super(EditNewsAction, self).run(button)


class EnableNews(flow.Action):
    _parent = flow.Parent()
    at_date = flow.Param('', NewsChoice)

    OK, CANCEL = 'Enable', 'Cancel'

    def __init__(self, parent, name):
        super(EnableNews, self).__init__( parent, name)
        self.at_date.set(NewsChoice.get_default(only_disable=True))
        self.at_date.only_disable=True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.at_date.set(NewsChoice.get_default(only_disable=True))
        if not can_edit():
            self.message.set("<font color='#F05656'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit news:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL and self.at_date.get():
            if self.at_date.get().startswith('_'):
                src_path = os.path.join(self._parent.NEWS_FOLDER, self.at_date.get())
                dst_path = os.path.join(self._parent.NEWS_FOLDER, self.at_date.get()[1:])
                if os.path.exists(dst_path):
                    self.message.set("%r already exists, cannot process this action :'(" % dst_path)
                    return self.get_result(close=False)
                os.rename(src_path, dst_path)


class DisableNews(EnableNews):
    _parent = flow.Parent()

    OK = 'Disable'

    def __init__(self, parent, name):
        super(DisableNews, self).__init__( parent, name)
        self.at_date.set(NewsChoice.get_default(only_enable=True))
        self.at_date.only_disable=False
        self.at_date.only_enable=True

    def run(self, button):
        if button != self.CANCEL and self.at_date.get():
            if not self.at_date.get().startswith('_'):
                src_path = os.path.join(self._parent.NEWS_FOLDER, self.at_date.get())
                dst_path = os.path.join(self._parent.NEWS_FOLDER, '_' + self.at_date.get())
                if os.path.exists(dst_path):
                    self.message.set("%r already exists, cannot process this action :'(" % dst_path)
                    return self.get_result(close=False)
                os.rename(src_path, dst_path)



class AddNewsAction(EditAction):
    _parent = flow.Parent()

    at_date = flow.Param(time.time()).ui(editor="datetime")

    OK, CANCEL = 'Ok', 'Cancel'

    def needs_dialog(self):
        return True

    def _get_executable(self, button):
        return SublimeTextEditor('', self).get_executable()

    def _get_edited_path(self, button):
        return os.path.join(self._parent.NEWS_FOLDER, time.strftime("_%y_%m_%d.html", time.localtime(self.at_date.get())))

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='#F05656'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit new news:")
        return ['Open']

    def run(self, button):
        if button != self.CANCEL:
            if not os.path.exists(self._get_edited_path(button)):
                with open(self._get_edited_path(button), 'w') as fd:
                    fd.write(
                        """
<!--
README:
This is a comment, everything between <!-- and -> are not evaluated (not enabled)
You have some utils here for adding your news 

list element
<li>
    ...
</li>

bold
<b>Bold</b>

italic
<i>Italic</i>

underline
<u>Underline</u>

colored
<font color='#F05656'>red</font>

title
<div class="title">title</div> or <h2>title of level 2</h2>
-->
<li>
    <div class="title">
        News Title
    </div>
    <div class="content">
        <p>
            Amazing ! You will be impressed by this news !!
        </p>
        <p>
            <img src="L:/NEWS/img/wow.jpg" width="100"/>
        </p>
    </div>
</li>
                        """
                    )
            return super(AddNewsAction, self).run(button)


class OpenNewsAction(ExploreEditAction):

    _parent = flow.Parent()

    OK, CANCEL = 'Ok', 'Cancel'

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='#F05656'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit new news:")
        return ['Open']

    def _get_edited_path(self, button):
        return self._parent.NEWS_FOLDER

    def run(self, button):
        if button != self.CANCEL:
            return super(OpenNewsAction, self).run(button)

    
class NewsUtils(flow.Object):
    
    open_news = flow.Child(OpenNewsAction)  # type: OpenNewsAction
    add_news = flow.Child(AddNewsAction)  # type: AddNewsAction
    edit_news = flow.Child(EditNewsAction)  # type: EditNewsAction
    enable_news = flow.Child(EnableNews)  # type: EnableNews
    disable_news = flow.Child(DisableNews)  # type: DisableNews

    NEWS_FOLDER = 'L:\\NEWS'
    STYLE_FILE = 'L:\\NEWS\\style\\news.css'
    NEWS_COUNT = 10

    def _read_news(self):
        import os
        import fnmatch

        content = ""
        with open(self.STYLE_FILE) as style_file:
            content = content + "<style>%s</style>" % style_file.read()
        content = content + "<h2 id='title'>News:</h2><div id='body'><ul id='feed'>"
        for i, file in enumerate(sorted(os.listdir(self.NEWS_FOLDER), reverse=True)):
            if i > self.NEWS_COUNT:
                break
            if not file.startswith('_') and fnmatch.fnmatch(file, "*.html"):
                with open(os.path.join(self.NEWS_FOLDER, file)) as fd:
                    content = content + \
                              "<li><h3>%s:</h3><ul>%s</ul></li>" % (file.split('.')[0].replace('_', '/'), fd.read())
        content = content + "</ul></div>"
        return content
