"""
Web Service Session

Default Session configuration:
- host = 192.168.1.215
- port = 6379
- cluster_name = SMKS
- session_name = SmksService
- password =
- db = 0

.. codeauthor:: Steeve VINCENT <gitlab.com/firegreen>
"""
import os
import sys
from functools import partial

from flask import (
    Flask, json, send_file, render_template,
    make_response, Markup, escape, jsonify
)
from flask_cors import CORS

from werkzeug.exceptions import HTTPException

from kabaret.app.actors.flow.actor import Cmd
from kabaret.app.session import KabaretSession
from kabaret.app import resources

from smks_kabaret.flow.actors import SmksFlow

from kabaret.app.ui.gui.icons import flow  # Import resources, Do not remove

from smks_studio.resources import gui as _  # Import resources, Do not remove
from smks_studio.resources import flow as _
from smks_studio.resources import status as _

from .page import SmksHTMLFormField, SmksHTMLButton, SmksHTMLField


class SmksWebService(KabaretSession):
    """
    Kabaret session which run a Flask service
    Available web request:
    - '/projects' (GET, OPTIONS, HEAD) -> projects
    - '/smksflow/<cmd>/<arg>' (GET, OPTIONS, HEAD) -> SMKS flow command
    - '/cluster/broadcast/<words>' (GET, OPTIONS, HEAD) -> cluster_broadcast
    - '/cluster/publish/<channels_messages>' (GET, OPTIONS, HEAD) -> cluster_publish
    - '/flow/<cmd>/<arg>' (GET, OPTIONS, HEAD) -> flow command
    - '/server_resource/<path>' (GET, OPTIONS, HEAD) -> server_resource
    - '/resource/<path>' (GET, OPTIONS, HEAD) -> resource
    - '/project/<name>' (GET, OPTIONS, HEAD) -> project
    - '/static/<filename>' (GET, OPTIONS, HEAD) -> static
    - '/page/<page>' (GET, OPTIONS, HEAD) -> page
    - '/smks/<oid>' (GET, OPTIONS, HEAD) -> smks_page
    """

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
        self.flask_server = Flask(session_name, template_folder=os.path.join(self.directory, "templates"))
        self.cors = CORS(self.flask_server, resources={r"/*": {"origins": "http://192.168.1.127"}},
                         supports_credentials=True)
        self._show_archived = False

    def dispatch_event(self, event_type, **data):
        pass

    @classmethod
    def get_default_thumbnail(cls):
        return resources.get('icons.flow', 'clap-blue')

    @staticmethod
    def make_request_from_function(func):
        """
        make a wrapper which call the function and return a json response with its result
        """
        def wrapped():
            try:
                response = func()
                if response is None:
                    response = dict()
                return jsonify(response), 200
            except Exception as e:
                return jsonify(str(e)), 500
        return wrapped

    @staticmethod
    def handle_post_request(func, *args, **kwargs):
        """
        make a wrapper which handle POST data,
        call the function with the given data and return a json response with its result
        """
        from flask import request
        if request.form:
            data = request.form
        else:
            data = json.loads(request.data)
        try:
            for key, value in data.items():
                kwargs[key] = value
        except:
            args = list(args) + [data]
        try:
            response = func(*args, **kwargs)
            if response is None:
                response = dict()
            return jsonify(response), 200
        except Exception as e:
            return jsonify(str(e)), 500

    def _create_actors(self):
        SmksFlow(self)

    def _register_cmds(self):
        for actor_name in self.get_actor_names():
            actor = self.get_actor(actor_name)
            actor_name = actor_name.lower()
            for attr_name in dir(actor.cmds):
                if attr_name.startswith('_'):
                    continue
                attr = getattr(actor.cmds, attr_name)
                function = self.make_request_from_function(attr)

                if isinstance(attr, Cmd):
                    arguments = [arg for arg in attr._decode.__code__.co_varnames[1:] if arg not in ('args', 'kwargs')]
                    endpoint = "%s_%s" % (actor_name, attr_name)

                    if "oid" not in arguments:
                        for i in range(len(arguments)):
                            arguments[i] = "<%s>" % arguments[i]
                        if attr._decode.__defaults__:
                            for i in range(1, len(attr._decode.__defaults__)+1):
                                arguments_rule = '/'.join(arguments[:-i])
                                self.flask_server.add_url_rule('/%s/%s/%s' % (actor_name, attr_name, arguments_rule),
                                                               endpoint, function)
                        self.flask_server.add_url_rule('/%s/%s/%s' % (actor_name, attr_name, '/'.join(arguments)),
                                                       endpoint, function)

                    # add POST Method rule
                    self.flask_server.add_url_rule('/%s/%s' % (actor_name, attr_name),
                                                   endpoint+'_post',
                                                   partial(self.handle_post_request, func=function),
                                                   methods=['POST'])

    def requests_list(self):
        return list((rule.__repr__() for rule in self.flask_server.url_map.iter_rules()))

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

    def page(self, page):
        """
        Build a page from the given template name
        .. seealso:: :py:function:`flask.templating.render_template`
        """
        if not page.endswith(".html"):
            page += ".html"
        return render_template(page, service=self, _local_=locals(), _global_=globals(), os=os, sys=sys)

    def smks_page(self, oid):
        """
        Build a HTML page which display the Kabaret ``flow.Object`` corresponding to `oid`
        """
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

    def project_file(self, project_name, path):
        project_root_path = self.cmds.Flow.call("/OrganDev", "get_work_path", [], {})
        file_path = os.path.join(project_root_path, path)
        return self.server_resource(file_path)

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
        """
        Start the service synchronously
        """
        self._register_cmds()
        self.flask_server.add_url_rule('/requests_list', "requests_list",
                                       self.make_request_from_function(self.requests_list),
                                       methods=['GET', 'POST'])
        self.flask_server.add_url_rule('/project/<name>', "project", self.project_page)
        self.flask_server.add_url_rule('/projects', "projects", self.projects_page)
        self.flask_server.add_url_rule('/project_file/<project_name>/<path:path>', "project_file", self.project_file)
        self.flask_server.add_url_rule('/server_resource/<path:path>', "server_resource", self.server_resource)
        self.flask_server.add_url_rule('/resource/<path:path>', "resource", self.resource)

        self.flask_server.add_url_rule('/page/<page>', "page", self.page)
        self.flask_server.add_url_rule('/smks/<path:oid>', "smks_page", self.smks_page)

        self.flask_server.register_error_handler(Exception, self.handle_error)

        self.flask_server.debug = True
        print(self.flask_server.url_map)
        self.flask_server.run('0.0.0.0')

