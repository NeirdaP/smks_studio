# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import requests
from kabaret import flow

from functools import wraps

_aquarium_item_types = dict()


def _register_type(class_type):
    _aquarium_item_types[class_type.type()] = class_type
    return class_type


def _get_aquarium_item_type(typename):
    try:
        return _aquarium_item_types[typename]
    except KeyError:
        exec("class %s(AquariumItem): pass" % typename, {}, globals())
        class_type = eval(typename)
        _aquarium_item_types[class_type.type()] = class_type
        return class_type


class QueryDirection(object):
    """
    Enum defining the direction of a traversal query

    RIGHT: -()>
    LEFT:  <()-
    ALL:   <()>
    """
    RIGHT = 1
    LEFT = 2
    ALL = RIGHT | LEFT


class AquariumClientError(RuntimeError):
    pass


class AquariumRequestError(AquariumClientError):
    pass


class AquariumNoResultError(AquariumClientError):
    pass


class AquariumEdge(object):

    def __init__(self, key, from_, to, edge_type):
        """
        :type from_: AquariumItem
        :type to: AquariumItem
        :param edge_type: connexion type
        """
        super(AquariumEdge, self).__init__()
        self._key = key
        if not isinstance(self._key, int):
            if not self._key:
                self._key = 0
            else:
                self._key = int(key)
        self._from = from_
        self._to = to
        self._type = edge_type

    @classmethod
    def connect_items(cls, edge_key, from_, to, edge_type):
        edge = cls(edge_key, from_, to, edge_type)
        try:
            from_._edges[edge_type].add(edge)
        except KeyError:
            from_._edges[edge_type] = set([edge])
        try:
            to._edges[edge_type].add(edge)
        except KeyError:
            to._edges[edge_type] = set([edge])
        return edge

    @classmethod
    def disconnect_items(cls, edge):
        try:
            edge._from._edges[edge.type()].remove(edge)
        except KeyError:
            pass
        try:
            edge._to._edges[edge.type()].remove(edge)
        except KeyError:
            pass

    def __hash__(self):
        return self._key

    def key(self):
        return self._key

    def vertices(self):
        return self._from, self._to

    def type(self):
        return self._type


class AquariumItem(object):
    """
    Python class representing an Aquarium item with some data and providing methods to get related
    items
    """

    def __init__(self, client, key, **data):
        self._client = client
        self._key = key
        if not isinstance(self._key, int):
            if not self._key:
                self._key = 0
            else:
                self._key = int(key)
        self._name = ''
        self._edges = dict()
        self.setup(data)

    @classmethod
    def type(cls):
        return cls.__name__

    def __repr__(self):
        return "%s(%s, %s)" % (self.type(), self._name, self._key)

    def __hash__(self):
        return self._key

    def setup(self, data):
        """
        fill the item attributes with the requested data
        """
        self._name = data.get("name", '?')

    def name(self):
        return self._name

    def key(self):
        return self._key

    def get_children(self):
        """
        :return: list of direct children
        """
        children = []
        for item in self._client.get_items(self._key):
            children.append(self._client._make_item(self, item["item"], item["edge"]))
        return children

    def find_related(self, direction=QueryDirection.RIGHT, relation="",
                     item_type='', depth=1, **data):
        """
        Find related items corresponding to the given parameter

        :param direction: QueryDirection defining the direction of the relations (input, output or both)
        :param relation: Relation type from within 'Assigned', 'Child', 'Shared', 'Dependency' or 'Pin'
        :param item_type: Item type ('Shot', 'Task', 'Group', ...)
        :param depth: depth of the relation
        :param data: extra search data
        :return: list of related
        """
        children = set()
        for item in self._client.find_related(self._key, direction=direction, relation=relation,
                                              item_type=item_type, depth=depth, **data):
            children.add(self._client._make_item(self, item["item"], item["edge"]))
        return list(children)

    def find_all_related(self, item_type='', relation='', depth=3, **data):
        """
        Find related coming from both direction (input and output)
        items corresponding to the given parameter

        :param relation: Relation type from within 'Assigned', 'Child', 'Shared', 'Dependency' or 'Pin'
        :param item_type: Item type ('Shot', 'Task', 'Group', ...)
        :param depth: depth of the relation
        :param data: extra search data
        :return: list of related
        """
        return self.find_related(QueryDirection.ALL, item_type=item_type, relation=relation,
                                 depth=depth, **data)

    def find_children(self, depth=1, **data):
        return self.find_related(relation="Child", depth=depth, **data)

    def get_assigned(self, depth=1, **data):
        return self.find_related(relation="Assigned", depth=depth, **data)

    def assign_to(self, username):
        self.find_related(relation="Assigned")
        if self._edges.get("Assigned"):
            for user_edge in list(self._edges.get("Assigned")):
                self._client.remove_edge(user_edge)
        user = self._client.get_user(username)
        self._client.create_edge(self, user, 'Assigned', dict())

    def find_children_with_relations(self, direction=QueryDirection.RIGHT, depth=1,
                                     with_relations='', with_relations_type='',
                                     data=None, relations_data=None):
        children = []
        items = self._client.find_items_with_relations(
            self._key,
            direction=direction,
            with_relations=with_relations,
            with_relations_type=with_relations_type,
            depth=depth,
            data=data,
            relations_data=relations_data
        )
        for item in items:
            children.append(self._client._make_item(self, item["item"], item["edge"]))
        return children

    def create_child(self, child_type, data):
        """
        Create an AquariumItem in the server
        :param child_type: Type[AquariumItem]
        """
        return self._client.create_item(child_type, self, data)

    def create_shot(self, shot_name, **data):
        """
        Create an AquariumItem in the server of type 'Shot'
        """
        data.update({'name': shot_name})
        return self.create_child(Shot, data)

    def create_group(self, group_name, **data):
        """
        Create an AquariumItem in the server of type 'Group'
        """
        data.update({'name': group_name})
        return self.create_child(Group, data)

    def connected_users(self):
        """
        Get the attached users list
        """
        users = self.traverse("# <()> $User")
        return list(set(self._client._make_item(self, user["item"], user["edge"]) for user in users))

    def get_shots(self, depth=5):
        """
        Get all shots
        """
        return self.find_related(depth=depth, item_type='Shot')

    def set_name(self, name):
        self._name = name
        self._client.update_item(self._key, dict(name=name))

    def traverse(self, query):
        return self._client.traverse_item(self._key, query)


@_register_type
class Shot(AquariumItem):

    def __init__(self, client, key, **data):
        super(Shot, self).__init__(client, key, **data)
        self._frame_in = 0
        self._frame_out = 1

    def setup(self, data):
        super(Shot, self).setup(data)
        self._frame_in = data.get("frameIn", 0)
        self._frame_out = data.get("frameOut", 0)


@_register_type
class Project(AquariumItem):
    pass


@_register_type
class Group(AquariumItem):
    pass


@_register_type
class User(AquariumItem):

    def __init__(self, client, key, **data):
        super(User, self).__init__(client, key, **data)
        self._email = ''

    def setup(self, data):
        super(User, self).setup(data)
        self._email = data.get('email', '')


def need_session(function):
    @wraps(function)
    def function_with_check(self, *args, **kwargs):
        if 'authorization' not in self._request_header:
            raise AquariumClientError("Please sign in before use %s" % function.__name__)
        return function(self, *args, **kwargs)

    return function_with_check


class AquariumClient(flow.Object, User):
    API_VERSION = "v1"

    def __init__(self, parent, name):
        flow.Object.__init__(self, parent, name)
        User.__init__(self, self, '')
        self._request_header = {"Content-Type": "application/json"}
        self._api_url = ''
        self._items = dict()

    def connect(self, client_url, email, password):
        """
        Connect to the Aquarium api
        :param client_url: api root with protocol e.g. "https://api-company.fatfish.app"
        :param email: login
        :param password: password
        """
        api_url = "%s/%s" % (client_url, self.API_VERSION)
        auth = {'email': email, "password": password}

        login_response = requests.post('%s/signin' % api_url, data=auth)

        if login_response.status_code == 200:
            login = login_response.json()
            self._request_header['authorization'] = login["token"]
            self._api_url = api_url
            data = login["user"]['data']
            self._email = data.get('email', '')
            self._key = login["user"]['_key']
        else:
            raise AquariumRequestError("Error when connecting to %s: %s" % (api_url, login_response.text))

    def _make_item(self, parent, item_dict, edge_dict):
        key = item_dict["_key"]
        try:
            new_item = self._items[key]
            new_item.setup(item_dict["data"])
        except KeyError:
            ItemType = _get_aquarium_item_type(item_dict["type"])
            new_item = ItemType(self._client, key, **item_dict["data"])
            self._items[key] = new_item
        if edge_dict:
            AquariumEdge.connect_items(edge_dict["_key"], parent, new_item, edge_dict["type"])
        return new_item

    def _make_edge(self, from_, to, edge_dict):
        return AquariumEdge.connect_items(edge_dict["_key"], from_, to, edge_dict["type"])

    @need_session
    def send_query(self, query):
        """
        Send a query request
        :param query: e.g. "$Project AND item.data.name = 'Yolo'"
        """
        url = '%s/query' % self._api_url

        response = requests.post(
            url,
            headers=self._request_header,
            json={'query': query}
        )
        if response.status_code == 200:
            return response.json()
        else:
            raise AquariumRequestError("Error when connecting to %s with query %s:\n%s" % (
                url, query, response.text
            ))

    @need_session
    def traverse_item(self, key, query):
        """
        Send a traversal query request
        :param query: e.g. "# -($Child)> item.data.name = 'Yolo'"
        """
        url = '%s/items/%s/traverse' % (self._api_url, key)

        response = requests.post(
            url,
            headers=self._request_header,
            json={'query': query}
        )
        if response.status_code == 200:
            return response.json()
        else:
            raise AquariumRequestError("Error when connecting to %s with query %s:\n%s" % (
                url, query, response.text
            ))

    @need_session
    def create_item(self, item_type, parent, data):
        """
        :param item_type: Type[AquariumItem]
        :type parent: AquariumItem
        :param data: dict of item data
        :rtype: AquariumItem
        """
        url = '%s/items/%s/children' % (self._api_url, parent.key())

        data = {'type': item_type.type(), 'data': data}
        response = requests.post(url, headers=self._request_header, json=data)
        if response.status_code == 200:
            response = response.json()
            return self._make_item(parent, response["item"], response["edge"])
        else:
            raise AquariumRequestError("Error when connecting to %s:\n%s" % (
                url, response.text
            ))

    @need_session
    def remove_edge(self, edge):
        url = '%s/edges/%s' % (self._api_url, edge.key())
        AquariumEdge.disconnect_items(edge)

        response = requests.delete(url, headers=self._request_header)
        if response.status_code != 200:
            raise AquariumRequestError("Error when connecting to %s:\n%s" % (
                url, response.text
            ))

    @need_session
    def create_edge(self, from_, to, type, data):
        """
        Add an edge between two Aquarium Item of the given type
        :rtype: AquariumEdge
        """
        url = '%s/edges' % self._api_url

        data = {'fromKey': str(from_.key()), 'toKey': str(to.key()), 'type': type, 'data': data}
        response = requests.post(url, headers=self._request_header, json=data)
        if response.status_code == 200:
            response = response.json()
            return self._make_edge(from_, to, response)
        else:
            raise AquariumRequestError("Error when connecting to %s:\n%s" % (
                url, response.text
            ))

    @need_session
    def get_items(self, parent_key):
        url = '%s/items/%s/children' % (self._api_url, parent_key)

        response = requests.get(url, headers=self._request_header)
        if response.status_code == 200:
            return response.json()
        else:
            raise AquariumRequestError("Error when connecting to %s:\n%s" % (
                url, response.text
            ))

    @need_session
    def find_related(self, source_key, direction=QueryDirection.RIGHT, relation="Child",
                     item_type='', depth=1, **data):
        """
        find related items from the source_key
        :return: list of Aquarium item
        """
        requests = []

        if item_type:
            requests.append("item.type == '%s'" % item_type)

        for key, value in data.items():
            requests.append("item.data.%s == '%s'" % (key, value))
        requests_filter = ' AND '.join(requests) if requests else '*'
        if relation:
            relation = '$%s, ' % relation

        left_operand = '-'
        right_operand = '-'
        if direction & QueryDirection.RIGHT:
            right_operand = '>'
        if direction & QueryDirection.LEFT:
            left_operand = '<'

        query = "# %s(%s%s)%s %s" % (left_operand, relation, depth, right_operand, requests_filter)
        return self.traverse_item(source_key, query)

    @need_session
    def find_items_with_relations(self, parent_key, direction=QueryDirection.RIGHT, in_relation="Child",
                                  with_relations="", with_relations_type='', depth=1,
                                  data=None, relations_data=None):
        requests = []
        relation_requests = []
        if not data:
            data = dict()
        if not relations_data:
            relations_data = dict()

        for key, value in data.items():
            requests.append("item.data.%s == '%s'" % (key, value))

        if with_relations_type:
            requests.append("item.type == '%s'" % with_relations_type)

        for key, value in relations_data.items():
            relation_requests.append("item.data.%s == '%s'" % (key, value))

        requests_filter = ' AND '.join(requests) if requests else '*'

        if in_relation:
            in_relation = '$%s, ' % in_relation
        if with_relations:
            with_relations = '$%s' % with_relations
        if relation_requests:
            relation_requests_filter = ' AND -(%s)> (%s)' % (with_relations, ' AND '.join(relation_requests))
        else:
            relation_requests_filter = ' AND -(%s)> *' % with_relations

        left_operand = '-'
        right_operand = '-'
        if direction & QueryDirection.RIGHT:
            right_operand = '>'
        if direction & QueryDirection.LEFT:
            left_operand = '<'

        query = "# %s(%s%s)%s %s%s" % (left_operand, in_relation, depth, right_operand,
                                       requests_filter, relation_requests_filter)

        return self.traverse_item(parent_key, query)

    @need_session
    def update_item(self, item_key, data):
        url = '%s/items/%s' % (self._api_url, item_key)

        response = requests.patch(url, headers=self._request_header, json=data)
        if response.status_code == 200:
            return response.json()
        else:
            raise AquariumRequestError("Error when connecting to %s:\n%s" % (
                url, response.text
            ))

    def get_projects(self):
        projects = []
        for project in self.send_query('# $Project'):
            projects.append(self._make_item(self, project, None))
        return projects

    def get_project(self, name):
        projects = self.send_query("# $Project AND item.data.name == '%s'" % name)
        if projects:
            return self._make_item(self, projects[0], None)
        raise AquariumNoResultError("Cannot find project %r" % name)

    def get_users(self):
        users = []
        for user in self.send_query('# $User'):
            users.append(self._make_item(self, user, None))
        return users

    def get_user(self, name):
        users = self.send_query("# $User AND item.data.name LIKE '%s%%'" % name)
        if users:
            return self._make_item(self, users[0], None)
        raise AquariumNoResultError("Cannot find project %r" % name)


if __name__ == '__main__':
    import sys
    import random

    aquarium = AquariumClient()
    aquarium.connect(*sys.argv[1:])

    # project = print(aquarium.get_project("MyProject"))

    for project in aquarium.get_projects()[1:]:
        users = project.connected_users()
        print("Using Project", project.name(), ':')
        groups = project.find_children(name="PyAquariumTest")
        if not groups:
            group = project.create_group("PyAquariumTest")
        else:
            group = groups[0]

        shot = group.create_shot("PyAquariumShot", description="Shot created from PyAquarium")

        print("\tCreated group and shot:", group, shot)
        print("\t", group.name(), "children:", group.get_children())
        print("\tProject children", project.get_children())

        shots = group.find_related(item_type='Shot', relation='Child')

        for shot in shots:
            shot.assign_to(users[random.randint(0, len(users) - 1)].name())

        shots = project.find_all_related(item_type='Shot', relation='Child', depth=3)
        print("\tProject shots", shots)

        for shot in shots:
            print("\t\tShot", shot, shot.get_assigned(), shot.find_all_related())
        break
