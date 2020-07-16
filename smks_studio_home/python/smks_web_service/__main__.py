from __future__ import print_function

import os
from functools import partial

from flask import Flask, json, send_file, render_template, make_response, Markup, escape
from werkzeug.exceptions import HTTPException

from kabaret.app.actors.flow.actor import Cmd
from kabaret.app.session import KabaretSession
from kabaret.app import resources

from smks_flow import SmksFlow

from kabaret.app.ui.gui.icons import flow # Import resources, Do not remove


from smks_studio.resources import gui as _ # Import resources, Do not remove
from smks_studio.resources import flow as _
from smks_studio.resources import status as _


class SmksHTMLField(object):

    def __init__(self, oid, label, type="div"):
        super(SmksHTMLField, self).__init__()
        self.oid = oid
        self.label = label
        self.type = type

    def extra_attributes(self):
        return ""

    def template(self):
        return \
"""
<%(type)s class="kabaret_field kabaret_%(type)s" id="%(oid)s" %(extra_attributes)s>
%(label)s
</%(type)s>
"""

    def html(self):
        self_dict = self.__dict__.copy()
        self_dict.update(extra_attributes=self.extra_attributes())
        return Markup(self.template() % self_dict)


class SmksHTMLFormField(SmksHTMLField):

    def __init__(self, oid, label, getter, ui_config):
        super(SmksHTMLFormField, self).__init__(oid, label, "input")
        self.ui_config = ui_config
        self.input_type = ""
        self.getter = getter
        self.current_value = ''

    def template(self):
        template = [
            """
            <div class="kabaret_field kabaret_%(type)s">
            <label for="%(oid)s">
            """,
            "<span> %(label)s</span>" if self.label else ""
        ]

        if self.ui_config.get('editor_type') != "label":
            template.append("<%(type)s type=\"%(input_type)s\" name=\"%(oid)s\" value=\"%(current_value)s\" />")
        else:
            template.append("%(current_value)s")
        template.append(
            """
            </label>
            </div>
            """
        )
        return ''.join(template)

    def html(self):
        self.current_value = str(self.getter())
        return super(SmksHTMLFormField, self).html()


class SmksHTMLButton(SmksHTMLField):

    def __init__(self, oid, label, ui_config):
        super(SmksHTMLButton, self).__init__(oid, label, "button")
        self.ui_config = ui_config
        self.icon = ''
        self.run_script = \
"""
var data = {
    button: '',
    oid: '%s'
};
var options = {
    method:'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(data)
};
fetch('/flow/run_action', options).then(function(res) {
      if (res.ok) 
        return res.json();
      else
        throw new Error('HTTP error, status = ' + res.status);
    }).then(function(json) {
        console.log(json);
    });
""" % oid

    def template(self):
        return \
            """
            <%(type)s class="kabaret_field kabaret_%(type)s" id="%(oid)s" %(extra_attributes)s>
            <img src='%(icon)s'/>
            %(label)s
            </%(type)s>
            """

    def html(self):
        icon = self.ui_config.get('icon', 'object')
        if isinstance(icon, tuple):
            icon = resources.get(*icon)
        else:
            icon = resources.get('icons.flow', icon)
        self.icon = '/resource/%s' % icon.replace('\\', '/')
        return super(SmksHTMLButton, self).html()

    def extra_attributes(self):
        return "onClick=\"%s\"" % self.run_script.replace("\n", " ").replace("  ", " ").replace('"', '\\"')


class SmksWebService(KabaretSession):

    def __init__(self, args):
        host = "192.168.1.215"
        port = "6379"
        cluster_name = "SMKS"
        session_name = "SmksService"
        password = None
        db = '0'
        if args:
            session_name, host, port, cluster_name, db, password, debug, remaining_args \
                = self.parse_command_line_args(args)

        super(SmksWebService, self).__init__(session_name)
        self.cmds.Cluster.connect(host, port, cluster_name, db, password)
        self.directory = os.path.dirname(__file__)
        self.flask_server = Flask(session_name)

    def _create_actors(self):
        SmksFlow(self)

    @classmethod
    def get_default_thumbnail(cls):
        return resources.get(
            'icons.flow', 'clap-blue'
        )

    def wrap_rule_function(self, func):
        def wrapped(*args, **kwargs):
            response = func(*args, **kwargs)
            if response is None:
                return '{}'
            return json.dumps(response)
        return wrapped

    def handle_post_request(self, func, *args, **kwargs):
        from flask import request
        if request.form:
            data = request.form
        else:
            data = json.loads(request.data).items()
        for key, value in data:
            kwargs[key] = value
        return func(*args, **kwargs)

    def _register_cmds(self):
        for actor_name in self.get_actor_names():
            actor = self.get_actor(actor_name)
            actor_name = actor_name.lower()
            for attr_name in dir(actor.cmds):
                if attr_name.startswith('_'):
                    continue
                attr = getattr(actor.cmds, attr_name)
                function = self.wrap_rule_function(attr)

                if isinstance(attr, Cmd):
                    arguments = [arg for arg in attr._decode.__code__.co_varnames[1:] if arg not in ('args', 'kwargs')]
                    if "oid" not in arguments:
                        for i in range(len(arguments)):
                            arguments[i] = "<%s>" % arguments[i]

                        if attr._decode.__defaults__:
                            defaults = ['<%s>' % arg for arg in attr._decode.__defaults__]
                            for i in range(1, len(defaults)+1):
                                arguments_rule = '/'.join(arguments[:-i])
                                self.flask_server.add_url_rule('/%s/%s/%s' % (actor_name, attr_name, arguments_rule),
                                                               "%s_%s" % (actor_name, attr_name), function)
                        self.flask_server.add_url_rule('/%s/%s/%s' % (actor_name, attr_name, '/'.join(arguments)),
                                                       "%s_%s" % (actor_name, attr_name), function)
                    else:
                        self.flask_server.add_url_rule('/%s/%s' % (actor_name, attr_name),
                                                       "%s_%s" % (actor_name, attr_name),
                                                       partial(self.handle_post_request, func=function),
                                                       methods=['GET', 'POST'])

    def page(self, page):
        if not page.endswith(".html"):
            page += ".html"
        return render_template(page, service=self, _local_=locals(), _global_=globals(), os=os, sys=sys)

    def smks_page(self, oid):
        fields = []
        actions = []

        oid = '/' + oid

        relations, mapped_names = self.cmds.Flow.ls(
            oid,
            show_hidden=True,
            show_protected=False,
            context='Flow.details'
        )

        last_group = None
        maps = []
        for (
                relation_name, relation_type,
                is_action, is_map, ui_config,
        ) in relations:
            related_oid = oid + '/' + relation_name
            label = ui_config.get('label')
            if label is None:
                label = related_oid.rsplit('/', 1)[-1].replace('_', ' ').title()

            if is_action:
                actions.append(SmksHTMLButton(related_oid, label, ui_config))
            elif is_map:
                pass
            elif relation_type in ('Param', 'Computed'):
                fields.append(SmksHTMLFormField(
                    related_oid, label, partial(self.cmds.Flow.get_value, related_oid), ui_config
                ))
                pass
            elif relation_type == 'Child':
                pass
        parent, base = oid.rsplit('/', 1)
        title = ' > '.join(oid.split('/')[-3:])
        header = {
            'title': title,
            'thumbnail': '/resource/' + resources.get('icons.flow', self.cmds.Flow.get_object_ui(oid).get('icon', 'reel-green'))
        }
        return render_template("smks_web_page.html", service=self, _local_=locals(), _global_=globals(),
                               fields=fields, actions=actions, header=header, os=os, sys=sys)

    def projects_info(self):
        flow_actor = self.get_actor('Flow')
        projects_info = flow_actor.get_projects_info()
        projects = []

        default_thumbnail = self.get_default_thumbnail()

        for name, infos in projects_info:
            info = self.cmds.Flow.get_project(name)
            project = {
                "name": name,
                "thumbnail": "/server_resource/%s" % info['settings'].get("thumbnail", default_thumbnail),
                "status": info['status']
            }
            projects.append(project)
        return projects

    def project_page(self, name):
        info = self.cmds.Flow.get_project(name)
        project = {
            "name": name,
            "thumbnail": "/server_resource/%s" % info['settings'].get("thumbnail"),
            "status": info['status']
        }
        return render_template("project_sumup.html", title=name, project=project)

    def projects_page(self):
        return render_template("projects.html", title="Projects", projects=self.projects_info())

    def server_resource(self, path):
        if not path or not os.path.exists(path):
            return make_response("Resource not found", 404)
        return send_file(path)

    def resource(self, path):
        return self.server_resource(os.path.join(self.directory, path))

    def handle_error(self, e):
        if isinstance(e, HTTPException):
            return e
        raise

    def start(self):
        self._register_cmds()
        self.flask_server.add_url_rule('/project/<name>', "project", self.project_page)
        self.flask_server.add_url_rule('/projects', "projects", self.projects_page)
        self.flask_server.add_url_rule('/server_resource/<path:path>', "server_resource", self.server_resource)
        self.flask_server.add_url_rule('/resource/<path:path>', "resource", self.resource)

        self.flask_server.add_url_rule('/page/<page>', "page", self.page)
        self.flask_server.add_url_rule('/smks/<path:oid>', "smks_page", self.smks_page)

        self.flask_server.register_error_handler(Exception, self.handle_error)

        self.flask_server.debug = True
        print(self.flask_server.url_map)
        self.flask_server.run('0.0.0.0')

    def projects_list(self):
        rows = []
        flow_actor = self.get_actor('Flow')
        projects_info = flow_actor.get_projects_info()
        for name, infos in projects_info:
            type_name = infos['type']
            status = infos['status']
            if not self._show_archived and status == 'Archived':
                continue
            style = dict(
                icon=('icons.gui', 'team'),
                Status_icon=('icons.status', status),
            )
            rows.append((
                '/' + name,
                dict(
                    Name=name,
                    Status=status,
                    Type=type_name,
                    _style=style,
                )
            ))
        return rows


if __name__ == '__main__':
    import sys
    SmksWebService(sys.argv[1:]).start()
