
import time
import traceback
import threading

from kabaret import flow


# def send_mail(subject, to_list, body):
#     print '---> sending mail to', to_list
#
#     import smtplib
#     from email import MIMEMultipart, MIMEText
#
#     fromaddr = "noreplysmksdev@gmail.com"
#     msg = MIMEMultipart()
#     msg['From'] = fromaddr
#     msg['To'] = to_list
#     msg['Subject'] = subject
#
#     msg.attach(MIMEText(body, 'plain'))
#
#     server = smtplib.SMTP('smtp.gmail.com', 587)
#     server.starttls()
#     server.login(fromaddr, "supamonk09,")
#     text = msg.as_string()
#     server.sendmail(fromaddr, to_list, text)
#     server.quit()
#     print '---> mail send to', to_list
#
# def background_send_mail(subject, to_list, body):
#     th = threading.Thread(
#         target=send_mail, args=(subject, to_list, body),
#     )
#     th.start()

class BGSendMail(threading.Thread):

    def __init__(self, subject, to_list, body):
        threading.Thread.__init__(self)
        self.subject = subject
        self.to_list = to_list
        self.body = body

    def run(self):
        subject = self.subject
        to_list = self.to_list
        body = self.body

        print '---> sending mail to', to_list

        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        fromaddr = "noreplysmksdev@gmail.com"
        msg = MIMEMultipart()
        msg['From'] = fromaddr
        msg['To'] = ','.join(to_list)
        msg['Subject'] = subject

        msg.attach(MIMEText(body, 'plain'))

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(fromaddr, "supamonk09,")
        text = msg.as_string()
        server.sendmail(fromaddr, to_list, text)
        server.quit()
        print '---> mail send to', to_list


class Event(flow.Object):

    event = flow.Param().ui(editable=False)
    source = flow.Connection(flow.Object)
    description = flow.Param().ui(editable=False, editor='textarea')
    by = flow.Param().ui(editable=False)
    on = flow.Param().ui(editable=False, editor='datetime')
    mailed_to = flow.Param([]).ui(editable=False)
    status = flow.Param('Creating').ui(editable=False)

    def to_dict(self):
        src = self.source.get()
        if src is not None:
            src = src.oid()

        return dict(
            event=self.event.get(),
            source=src,
            description=self.description.get(),
            by=self.by.get(),
            on=self.on.get(),
            mailed_to = self.mailed_to.get(),
            status=self.status.get(),
        )

    def init(self, source, event_type, description, users_to_mail):
        self.status.set('Initializing')
        self.source.set(source)

        current_login = self.root().project().admin.team.get_current_user_login(
            allow_foreign=True
        )
        self.by.set(current_login)
        self.on.set(time.time())
        self.event.set(event_type)
        self.description.set(description)

        self.status.set('Mailing')
        try:
            self.mail_to_users(users_to_mail)
        except Exception as err:
            msg = 'Error Sending Mails: %s\n%s'%(err, traceback.format_exc())
            self.status.set(msg)
        else:
            self.status.set('Done')

    def get_emails(self, logins):
        return self.root().project().admin.team.get_emails(logins, skip_unknown=True)

    def mail_to_users(self, users_to_mail):
        self.mailed_to.set(users_to_mail)

        source = self.source.get()
        if source is None:
            source = 'Unknown Source :/'
        else:
            source = source.oid()

        body = '''
Source: %s
Event %s by %s
Description:
%s
''' % (source, self.event.get(), self.by.get(), self.description.get())

        thread = BGSendMail(
            '[SMKS][SupAgile] Activity on '+source,
            self.get_emails(users_to_mail),
            body=body
        )
        thread.start()

class ActivityLog(flow.Map):

    _last_created_id = flow.IntParam()

    @classmethod
    def mapped_type(cls):
        return Event

    def to_list(self):
        l = []
        for event in self.mapped_items():
            l.append(event.to_dict())
        return l

    def make_unique_id(self):
        last_id = self._last_created_id.get()
        self._last_created_id.incr()
        next_id = self._last_created_id.get()
        if next_id-1 > last_id:
            return self.make_unique_id()
        return next_id

    def log_event(self, source, event_type, description, users_to_mail):
        event_id = self.make_unique_id()
        event = self.add('E%i'%(event_id,))
        try:
            event.init(source, event_type, description, users_to_mail)
        except:
            trace = traceback.format_exc()
            event.description.set('Error in event init: '+trace)
