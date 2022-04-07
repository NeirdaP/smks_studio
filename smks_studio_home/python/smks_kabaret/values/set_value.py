# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from .value import SmksValue


class SetValue(SmksValue):
    """
    A list of non-ordered items.
    """

    DEFAULT_EDITOR = 'set'

    def revert_to_default(self):
        self._mng.del_value()

    def set(self, value):
        if not isinstance(value, (list, tuple)):
            value = list(value)
        key = self._mng.value_store._key(self.oid())
        self._mng.value_store._db.sadd(key, *value)
        self.notify(None, dict(added=value))

    def get(self):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        """
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.smembers(key)

    def iter(self):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        """
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sscan_iter(key)

    def find(self, pattern):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        :param pattern: wildcard to filter result
        """
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sscan(key, match=pattern)

    def find_iter(self, pattern):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        :param pattern: wildcard to filter result
        """
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sscan_iter(key, match=pattern)

    def has(self, member):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        """
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sismember(key, member)

    def add(self, member):
        key = self._mng.value_store._key(self.oid())
        if isinstance(member, (list, tuple)):
            self._mng.value_store._db.sadd(key, *member)
        else:
            self._mng.value_store._db.sadd(key, member)
        self.notify(None, dict(added=[member]))

    def remove(self, member):
        key = self._mng.value_store._key(self.oid())
        if isinstance(member, (list, tuple)):
            self._mng.value_store._db.srem(key, *member)
        else:
            self._mng.value_store._db.srem(key, member)
        self.notify(None, dict(removed=[member]))

    def len(self):
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.scard(key)

    def __contains__(self, item):
        return self.has(item)

    def __len__(self, item):
        return self.len()


class MultiSetValue(SmksValue):
    """
    A list of non-ordered lists.
    Cannot directly set a value
    """

    DEFAULT_EDITOR = 'set'

    def revert_to_default(self):
        self._mng.del_value()

    def set(self, value):
        raise NotImplementedError("Cannot set a value for this type")

    def redis_keys_key(self):
        return self._mng.value_store._key(self.oid()) + '.__keys__'

    def redis_key(self):
        return self._mng.value_store._key(self.oid())

    def get(self):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        NOTE: is this getter heavy ? if so, we should store a set of available keys
        """
        return self._mng.value_store._db.smembers(self.redis_keys_key())

    def set_names(self):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        NOTE: is this getter heavy ? if so, we should store a set of available keys
        """
        return self._mng.value_store._db.smembers(self.redis_keys_key())

    def iter(self):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        NOTE: is this getter heavy ? if so, we should store a set of available keys
        """
        return self._mng.value_store._db.sscan(self.redis_keys_key())

    def find(self, pattern):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        :param pattern: wildcard to filter result
        """
        return self._mng.value_store._db.sscan(self.redis_keys_key(), match=pattern)

    def find_iter(self, pattern):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        :param pattern: wildcard to filter result
        """
        return self._mng.value_store._db.sscan_iter(self.redis_keys_key(), match=pattern)

    def has(self, member):
        """
        Direct access to RedisValueStore, should be implemented in this class and
        defined in AbstractValueStore and Manager
        """
        return self._mng.value_store._db.sismember(self.redis_keys_key(), member)

    def add_set_member(self, set_name, member):
        key = self.redis_key()
        keys_key = self.redis_keys_key()
        self._mng.value_store._db.sadd(keys_key, set_name)
        self._mng.value_store._db.sadd(key + '/' + set_name, member)
        self.notify(None, dict(added=dict({set_name: member})))

    def remove_set_member(self, set_name, member):
        key = self._mng.value_store._key(self.oid())
        self._mng.value_store._db.srem(key + '/' + set_name, member)
        self.notify(None, dict(removed=dict({set_name: member})))

    def add_set_members(self, set_name, members):
        if not isinstance(members, (list, tuple)):
            members = list(members)
        key = self.redis_key()
        keys_key = self.redis_keys_key()
        self._mng.value_store._db.sadd(keys_key, set_name)
        self._mng.value_store._db.sadd(key + '/' + set_name, *members)
        self.notify(None, dict(added=dict({set_name: members})))

    def remove_set_members(self, set_name, members):
        if not isinstance(members, (list, tuple)):
            members = list(members)
        key = self._mng.value_store._key(self.oid())
        self._mng.value_store._db.srem(key + '/' + set_name, *members)
        self.notify(None, dict(removed=dict({set_name: members})))

    def get_set_members(self, set_name):
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.smembers(key + '/' + set_name)

    def iter_set_members(self, set_name):
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sscan_iter(key + '/' + set_name)

    def set_contains_member(self, set_name, member):
        key = self._mng.value_store._key(self.oid())
        return self._mng.value_store._db.sismember(key + '/' + set_name, member)

    def __contains__(self, item):
        return self.has(item)
