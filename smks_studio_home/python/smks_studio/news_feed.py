import os
import fnmatch
import getpass
import time


from kabaret import flow


from smks_studio.flow.organ.action.edit_action import EditAction, SublimeTextEditor, ExploreEditAction


class _NEWS_:
    NEWS_FOLDER = 'L:\\NEWS'
    STYLE_FILE = 'L:\\NEWS\\style\\news.css'
    NEWS_COUNT = 10


def can_edit():
    return getpass.getuser() in ('firegreen', 'dee', 'safran', 'mranchon')


class NewsChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    def __init__(self, parent, name):
        super(NewsChoice, self).__init__(parent, name)
        self.only_shown = False
        self.only_hidden = False

    @staticmethod
    def _choices(only_shown, only_hidden):
        _return = []
        for file in sorted(os.listdir(_NEWS_.NEWS_FOLDER), reverse=True):
            if fnmatch.fnmatch(file, "*.html") and\
                    (not only_shown or not file.startswith('_')) and\
                    (not only_hidden or file.startswith('_')):
                _return.append(file)
        return _return

    def choices(self):
        return self._choices(self.only_shown, self.only_hidden)

    @staticmethod
    def get_default(only_shown=False, only_hidden=False):
        try:
            return NewsChoice._choices(only_shown, only_hidden)[0]
        except IndexError:
            return ''


class EditNewsAction(EditAction):
    at_date = flow.Param(NewsChoice.get_default(), NewsChoice)

    OK, CANCEL = 'Ok', 'Cancel'

    def needs_dialog(self):
        return True

    def _get_executable(self, button):
        return SublimeTextEditor('', self).get_executable()

    def _get_edited_path(self, button):
        return os.path.join(_NEWS_.NEWS_FOLDER, self.at_date.get())

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='red'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit news:")
        return ['Open']

    def run(self, button):
        if button != self.CANCEL:
            return super(EditNewsAction, self).run(button)

class ShowNews(flow.Action):
    at_date = flow.Param(NewsChoice.get_default(only_hidden=True), NewsChoice)

    OK, CANCEL = 'Ok', 'Cancel'

    def __init__(self, parent, name):
        super(ShowNews, self).__init__( parent, name)
        self.at_date.set(NewsChoice.get_default(only_hidden=True))
        self.at_date.only_hidden=True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='red'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit news:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL and self.at_date.get():
            if self.at_date.get().startswith('_'):
                src_path = os.path.join(_NEWS_.NEWS_FOLDER, self.at_date.get())
                dst_path = os.path.join(_NEWS_.NEWS_FOLDER, self.at_date.get()[1:])
                os.rename(src_path, dst_path)

class HideNews(ShowNews):

    OK = 'Hide'

    def __init__(self, parent, name):
        super(HideNews, self).__init__( parent, name)
        self.at_date.set(NewsChoice.get_default(only_shown=True))
        self.at_date.only_hidden=False
        self.at_date.only_shown=True

    def run(self, button):
        if button != self.CANCEL and self.at_date.get():
            if not self.at_date.get().startswith('_'):
                src_path = os.path.join(_NEWS_.NEWS_FOLDER, self.at_date.get())
                dst_path = os.path.join(_NEWS_.NEWS_FOLDER, '_' + self.at_date.get())
                os.rename(src_path, dst_path)



class AddNewsAction(EditAction):
    at_date = flow.Param(time.time()).ui(editor="datetime")

    OK, CANCEL = 'Ok', 'Cancel'

    def needs_dialog(self):
        return True

    def _get_executable(self, button):
        return SublimeTextEditor('', self).get_executable()

    def _get_edited_path(self, button):
        return os.path.join(_NEWS_.NEWS_FOLDER, time.strftime("%y_%m_%d.html", time.localtime(self.at_date.get())))

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='red'>You're not allow to edit this... Fucking dummy... !</font>")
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
This is a comment, everything between <!-- and -> are not evaluated (not showed)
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
<font color='red'>red</font>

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

    OK, CANCEL = 'Ok', 'Cancel'

    def get_buttons(self):
        if not can_edit():
            self.message.set("<font color='red'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        self.message.set("Edit new news:")
        return ['Open']

    def _get_edited_path(self, button):
        return _NEWS_.NEWS_FOLDER

    def run(self, button):
        if button != self.CANCEL:
            return super(OpenNewsAction, self).run(button)

    
class News(flow.Object):
    
    open_news = flow.Child(OpenNewsAction)
    add_news = flow.Child(AddNewsAction)
    edit_news = flow.Child(EditNewsAction)
    show_news = flow.Child(ShowNews)
    hide_news = flow.Child(HideNews)

    def _read_news(self):
        content = ""
        with open(_NEWS_.STYLE_FILE) as style_file:
            content = content + "<style>%s</style>" % style_file.read()
        content = content + "<h2 id='title'>News:</h2><div id='body'><ul id='feed'>"
        for i, file in enumerate(sorted(os.listdir(_NEWS_.NEWS_FOLDER), reverse=True)):
            if i > _NEWS_.NEWS_COUNT:
                break
            if not file.startswith('_') and fnmatch.fnmatch(file, "*.html"):
                with open(os.path.join(_NEWS_.NEWS_FOLDER, file)) as fd:
                    content = content + \
                              "<li><h3>%s:</h3><ul>%s</ul></li>" % (file.split('.')[0].replace('_', '/'), fd.read())
        content = content + "</ul></div>"
        return content
