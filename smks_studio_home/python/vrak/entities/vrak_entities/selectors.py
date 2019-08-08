import fnmatch

from slop.app.input import FormInput

from .._base_entities import etype, VRAKEntity, Param, ChoiceParam
from .factory import VRAKToolsFactory

@VRAKToolsFactory.register
@etype
class Selector(VRAKEntity):
    
    patterns = Param('')
    composition_mode = ChoiceParam(['Remove', 'Add'], 'Add')
    _use_cache = Param(False)
    
    def __init__(self, eid, **param_values):
        super(Selector, self).__init__(eid, **param_values)
        self._selected_lights = None
        self._selected_nodes = None
        self._selected_meshes = None
        
    def pre_cook(self, render_context):
        self._selected_lights = None
        self._selected_nodes = None
        self._selected_meshes = None
    
    def _get_plugin_patterns(self):
        shape_full_names = self._get_patterns(self.patterns)
        return [
            n.rsplit('|',1)[-1].replace(':', '__')
            for n in shape_full_names
        ]

    def _compose_plugin_patterns(self, incl_patterns_set, excl_patterns_set):
        '''
        Updates the givens sets with the pattern of this selector, depending on
        its composition_mode.
        ''' 
        patterns = self._get_plugin_patterns()
        if self.composition_mode == 'Add':
            incl_patterns_set.update(patterns)
        else:
            excl_patterns_set.update(patterns)
    
    def get_all_patterns(self, scene=None):
        '''
        Returns two lists of patterns: include_patterns, exclude_patterns
        The lists are build using this selector all the selectors under it.
        '''
        #FIXME: we should have an exec_context to get the scene.
        # For now, the get_report does not gives an exec_context so we 
        # do this ugly stuff:
        scene = scene or self._scene 
        
        incl_patterns, excl_patterns = set(self._get_plugin_patterns()), set([])
        #/!\ we use self.eid+'/*' as eid_filters here because we DONT WANT to hit ourself:
        typed_ent_lists = scene.get_typed_entities(self.eid+'/*', [self.etype.__name__])
        for etype, path_to_ent in typed_ent_lists.iteritems():
            for selector in path_to_ent.values():
                selector._compose_plugin_patterns(incl_patterns, excl_patterns)
                
        return sorted(incl_patterns), sorted(excl_patterns)

    def _select_lights(self, cook_context):
        vray = cook_context.get_vray()
        
        light_type_patterns = ('Light*', 'SunLight', 'MayaLight*')        
        all_lights = []
        for light_type_pattern in light_type_patterns:
            all_lights.extend(vray.utils.findByType(light_type_pattern))
            
        light_filter = lambda patt: [ light for light in all_lights if fnmatch.fnmatch(light.name(), pattern) ]
        
        incl_patterns, excl_patterns = self.get_all_patterns(cook_context.scene)
        with cook_context.log_section('Getting Lights for %s %r', self.__class__.__name__, self.eid):
            self._selected_lights = []
            if incl_patterns:
                for pattern in incl_patterns:
                    with cook_context.log_section('Include Pattern: %r', pattern):
                        if pattern.startswith('@'):
                            selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                            selected = selector.get_selected_lights(cook_context)
                            cook_context.debug_log('Selected here: %r', selected)
                            self._selected_lights.extend(selected)
                        else:
                            for light in light_filter(pattern):
                                cook_context.debug_log('Match %r', light.name())
                                self._selected_lights.append(light)
                                
                if excl_patterns:
                    for pattern in excl_patterns:
                        with cook_context.log_section('Exclude Pattern: %r', pattern):
                            if pattern.startswith('@'):
                                selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                                selected = selector.get_selected_lights(cook_context)
                                cook_context.debug_log('Selected here: %r', selected)
                                for light in selected:
                                    try:
                                        self._selected_lights.remove(light)
                                    except ValueError:
                                        pass
                            else:
                                for light in light_filter(pattern):
                                    cook_context.debug_log('Match %r', light.name())
                                    try:
                                        self._selected_nodes.remove(light)
                                    except ValueError:
                                        pass
                    
            else:
                cook_context.log('No pattern set...')

    def _select_nodes(self, cook_context):
        incl_patterns, excl_patterns = self.get_all_patterns(cook_context.scene)
        with cook_context.log_section('Getting nodes for %s %r', self.__class__.__name__, self.eid):
            self._selected_nodes = []
            if incl_patterns:
                vray = cook_context.get_vray()
                for pattern in incl_patterns:
                    with cook_context.log_section('Include Pattern: %r', pattern):
                        if pattern.startswith('@'):
                            selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                            selected = selector.get_selected_nodes(cook_context)
                            cook_context.debug_log('Selected here: %r', selected)
                            self._selected_nodes.extend(selected)
                        else:
                            for plugin in vray.utils.findByName(str(pattern)+'@node'): # we should not use @node!!!
                                cook_context.debug_log('Match %r', plugin.name())
                                self._selected_nodes.append(plugin)
                if excl_patterns:
                    for pattern in excl_patterns:
                        with cook_context.log_section('Exclude Pattern: %r', pattern):
                            if pattern.startswith('@'):
                                selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                                selected = selector.get_selected_nodes(cook_context)
                                cook_context.debug_log('Selected here: %r', selected)
                                for node in selected:
                                    try:
                                        self._selected_nodes.remove(node)
                                    except ValueError:
                                        pass
                            else:
                                for plugin in vray.utils.findByName(pattern+'@node'):
                                    cook_context.debug_log('Match %r', plugin.name())
                                    try:
                                        self._selected_nodes.remove(plugin)
                                    except ValueError:
                                        pass
                    
            else:
                cook_context.log('No pattern set...')
                
    def _select_meshes(self, cook_context):
        nodes = self.get_selected_nodes(cook_context)
        self._selected_meshes = []
        with cook_context.log_section('Selector: get meshes for %r', self.eid):
            if nodes:
                for node in nodes:
                    mesh = node.get('geometry')
                    if mesh is not None:
                        self._selected_meshes.append(mesh)
                        cook_context.debug_log(mesh.name())
            else:
                cook_context.log('No nodes selected, no mesh to find...')

    def get_report(self, app):
        ret = super(Selector, self).get_report(app)

        incl_patterns, excl_patterns = self.get_all_patterns()
        
        ret += '<h2>%d Include patterns in this Selector:</h2>\n'%(len(incl_patterns),)
        ret += '<ul>\n'
        for pattern in incl_patterns:
            ret += '  <li>%s</li>\n'%(pattern,)
        ret += '</ul>\n' 
        
        ret += '<h2>%d Exclude patterns in this Selector:</h2>\n'%(len(excl_patterns),)
        ret += '<ul>\n'
        for pattern in excl_patterns:
            ret += '  <li>%s</li>\n'%(pattern,)
        ret += '</ul>\n' 
        
        return ret

    def get_selected_nodes(self, cook_context):
        if not self._use_cache or self._selected_nodes is None: #TODO: decide if we use cached infos
            self._select_nodes(cook_context)
        return self._selected_nodes
    
    def get_selected_meshes(self, cook_context):
        if not self._use_cache or self._selected_meshes is None: #TODO: decide if we use cached infos
            self._select_meshes(cook_context)
        return self._selected_meshes
            
    def get_selected_lights(self, cook_context):
        if not self._use_cache or self._selected_lights is None:
            self._select_lights(cook_context)
        return self._selected_lights

class MatchExpr(object):
    
    def __init__(self, expr):
        super(MatchExpr, self).__init__()
        self._expr = expr
        self._code = None
    
    def __str__(self):
        return self.code()
    
    def _pattern_to_tokens(self, pattern):
        if pattern.startswith('$'):
            return ['match_flag(%r)'%(pattern[1:],)]
        return ['match_name(%r)'%(pattern,)]
    
    def _parse_expr(self):
        tokens = []
        last_is_op = True # no op before first patterns
        for token in self._expr.split(' '):
            token = token.strip()
            if not token:
                continue
            if token in '()':
                tokens.append(token)
                last_is_op = True
                continue
            
            while token.startswith('('):
                if not last_is_op:
                    tokens.append('or')
                tokens.append('(')
                token = token[1:]
                last_is_op = True

            extra = []
            while token.endswith(')'):
                token = token[:-1]
                extra.append(')')

            if token == 'and':
                tokens.append('and')
                last_is_op = True
            elif token == 'or':
                tokens.append('or')
                last_is_op = True
            else:
                if not last_is_op:
                    tokens.append('or')
                if token == 'not':
                    tokens.append('not')
                    last_is_op = True
                else:
                    tokens.extend(self._pattern_to_tokens(token))
                    last_is_op = False
                    
            tokens.extend(extra)
                
        return ' '.join(tokens)
        
        andeds = []
        for anded in self._expr.split('and'):
            oreds = ' or '.join([ repr(i) for i in anded.split('or') ])
            andeds.append(oreds)
        code = ' and '.join(andeds)
        return code
    
    def code(self):
        if self._code is None:
            self._code = self._parse_expr()
        return self._code
    
    def matches(self, plugin_infos):
        context = dict(
            match_name=lambda pattern, pi=plugin_infos: self._matches_name(pi, pattern),
            match_flag=lambda pattern, pi=plugin_infos: self._matches_flag(pi, pattern),
        )
        return eval(self.code(), context, context)
    
    def _matches_name(self, plugin_infos, pattern):
        return fnmatch.fnmatch(plugin_infos.name(), pattern)
    
    def _matches_flag(self, plugin_infos, pattern):
        for flag in plugin_infos.flags():
            if fnmatch.fnmatch(flag, pattern):
                return True
        return False
    
class PluginInfos(object): 
    
    def __init__(self, plugin):
        super(PluginInfos, self).__init__()
        self._plugin = plugin
        self._name = None
        self._flags = None
    
    def name(self):
        if self._name is not None:
            return self._name
        self._name = self._plugin.name()
        return self._name
    
    def flags(self):
        if self._flags is not None:
            return self._flags
    
        try:
            str_flags = self._plugin.get('user_attributes')
        except:
            str_flags = ''
        flags = [ i.strip() for i in str_flags.split(';') ]
        
        self._flags = flags
        return self._flags


class StaticInput(object):

    input_dialog = None
    current_context = None
    current_eids = []
    append = False

    def __init__(self):
        super(StaticInput, self).__init__()

    @classmethod
    def clear(cls):
        if cls.input_dialog:
            cls.input_dialog.deleteLater()
            cls.input_dialog = None
            cls.current_context = None

    @classmethod
    def show(cls, append=False):
        if cls.input_dialog:
            cls.append = append
            cls.input_dialog.finished.connect(cls.handle_input)
            cls.input_dialog.show()

    @classmethod
    def close(cls):
        if cls.input_dialog:
            cls.input_dialog.close()
            cls.clear()

    @classmethod
    def connect(cls, handler):
        if cls.input_dialog:
            cls.input_dialog.finished.connect(handler)

    @classmethod
    def handle_input(cls, result):
        from qtpy.QtWidgets import QDialog, QInputDialog

        if not cls.input_dialog:
            return

        separator = "and"
        if cls.append:
            separator, ok = QInputDialog.getItem(cls.input_dialog, "Append Pattern", "Separator", ["and", "or", ""])
            if not ok:
                return
        if result != QDialog.Rejected:
            app = cls.current_context.app
            for path in cls.current_eids:

                parent_path, selector = path.rsplit('/', 1)
                material_name = selector.replace('Selector', '')
                try:
                    targets = cls.input_dialog.process_pattern(material_name)
                except RuntimeError as e:
                    FormInput.message_box(app, "Change Selector", e.message)
                    return
                if cls.append:
                    old_pattern = app.cmds.ctrl.scenes.get_data(path + '.patterns', True)['Value']
                    targets = '(%s)' % targets + " %s " % separator.strip() + '(%s)' % old_pattern
                app.cmds.item.set_properties(path, [], patterns=targets)

                # Connect the shader with the ShaderAssign
                app.cmds.ctrl.opinions.refresh(path, [path])
                app.cmds.ctrl.scenes.refresh(path, [path])
        cls.clear()


@VRAKToolsFactory.register
class Selector_V2(VRAKEntity):
    '''
    This is Selector V2.
    It composes the patterns in the entities parameter with OR and AND's this with the children Selectors OR'ed together.
    
    It can negate some patterns or selector references using a leading '-':
        *Toto* -*UNUSED* -@HIDDEN_SHAPES
        
    It can access the vray user attributes using patterns like:
        $Smoothed_*

    It can reference patterns from another selector with:
        @PAHT/TO/SELECTOR

    The result of the selector is never cached. Each usage will rebuild an up to date list of matching plugins.
    '''
    
    patterns = Param('')

    def __init__(self, eid, **param_values):
        super(Selector_V2, self).__init__(eid, **param_values)
        self._building_pattern = False

    def _build_local_patterns(self):
        return self.patterns

    def _get_local_pattern(self, cook_context):
        if self._building_pattern:
            raise Exception('Cyclick reference in Selector patterns (eid: %r)'%(self.eid,))
        self._building_pattern = True
        
        patterns = self._get_patterns(self._build_local_patterns())

        # Transform maya shape names into plugin name pattern:
        # FIXME: this is a bit arch. maybe the match_name should deal with it, so that we can use ':' in flags...
        patterns = [
            n.replace(':', '__')
            for n in patterns
        ]
        
        # Resolve ref to other selectors:
        resolved_patterns = []
        for pattern in patterns:
            if pattern.startswith('@'):
                selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                pattern = '('+selector._get_pattern(cook_context)+')'
                resolved_patterns.append(pattern)
            else:
                resolved_patterns.append(pattern)
                
        pattern = ' '.join(resolved_patterns)
        self._building_pattern = False
        return pattern
    
    def _get_children_pattern(self, cook_context):
        children_patterns = []
        
        # /!\ we use self.eid+'/*' as eid_filters here because we DONT WANT to hit ourself:
        typed_ent_lists = cook_context.scene.get_typed_entities(self.eid+'/*', [self.etype.__name__])
        for etype, path_to_ent in typed_ent_lists.iteritems():
            for selector in path_to_ent.values():
                try:
                    pattern = selector._get_pattern(cook_context)
                except Exception as err:
                    cook_context.log('Could not use sub selector %r, error call _get_pattern: %s'%(selector.eid, err))
                else:
                    children_patterns.append(pattern)
        
        if children_patterns:
            return 'and ('+' or '.join(children_patterns)+')'
        return ''
    
    def _get_pattern(self, cook_context):
        local_pattern = self._get_local_pattern(cook_context)
        children_pattern = self._get_children_pattern(cook_context)

        pattern = ' '.join([local_pattern] + (children_pattern and [children_pattern] or []) )
        cook_context.debug_log('Whole Pattern for %r: %s', self.eid, pattern)
        return pattern
            
    def iter_nodes(self, cook_context, type='Node'):
        plugin_type_patterns = type.split('|')
        for plugin_type_pattern in plugin_type_patterns:
            for node in cook_context.get_vray().utils.findByType(plugin_type_pattern):
                yield node
    
    def iter_geometry(self, cook_context):
        for node in self.iter_nodes(cook_context):
            yield node.get('geometry')

    def iter_lights(self, cook_context):
        plugin_type_patterns = ['Light*', 'SunLight', 'MayaLight*']
        for plugin_type_pattern in plugin_type_patterns:
            for node in cook_context.get_vray().utils.findByType(plugin_type_pattern):
                yield node
    
    def _select(self, iterator, cook_context):
        ret = []
        pattern = self._get_pattern(cook_context)
        
        matcher = MatchExpr(pattern)
        cook_context.debug_log('STARTING SELECTION pattern: %s', matcher)
        for plugin in iterator(cook_context):
            plugin_infos = PluginInfos(plugin)
            if matcher.matches(plugin_infos):
                ret.append(plugin)
                cook_context.debug_log('Match '+plugin.name())
        return ret
                    
    def get_report(self, app):
        report = super(Selector_V2, self).get_report(app)
        
        pattern = self._get_pattern(self.ExecContext(app))
        matcher = MatchExpr(pattern)
        report += '<h3>Pattern:</h3><p>%s<br>%s</p>'%(pattern, matcher,)
        return report
    
    def get_selected_nodes(self, cook_context, type='Node'):
        try:
            return self._select(lambda context, _type=type: self.iter_nodes(context, _type), cook_context)
        except Exception as err:
            import traceback
            traceback.print_exc()
            raise
        
    def get_selected_meshes(self, cook_context):
        return self._select(self.iter_geometry, cook_context)
    
    def get_selected_lights(self, cook_context):
        return self._select(self.iter_lights, cook_context)

    @staticmethod
    def get_vray_attributes():
        try:
            import maya.cmds
        except ImportError:
            return []
        import re

        list_usr_attr = []

        matcher = re.compile(r"(\w+)(=[ \w]+)?")

        for node in maya.cmds.ls(transforms=True):
            try:
                usr_attr = maya.cmds.getAttr(node + '.vrayUserAttributes')
                if not usr_attr:
                    continue
                attributes = []
                for match in matcher.finditer(usr_attr):
                    print match.group()
                    if not match.group(2):
                        attributes.append(match.group() + '=sel')
                        list_usr_attr.append(match.group(1))
                    else:
                        if match.group(2) == "=sel":
                            list_usr_attr.append(match.group(1))
                        attributes.append(match.group())
                    list_usr_attr.append(match.group(1))
                maya.cmds.setAttr(node + '.vrayUserAttributes', ';'.join(attributes), type='string')
            except ValueError:
                pass
        return list_usr_attr

    @staticmethod
    def get_vsl_load_items(app):
        vsl_scenes = dict()
        scene = app.session().stage().scene(refreshed=True)
        for item_id, item in scene.iteritems():
            if item.is_active() and item.is_branch_active() and (item.kind() == 'VSL_Load'):
                vsl_scenes[item_id] = item
        return vsl_scenes

    @VRAKEntity.maya_exec_name
    def select_in_maya(self, exec_context):
        patterns = str(self.patterns).strip()
        self.select_from_pattern(patterns)

    class _MayaParent:

        def __init__(self, path, catch_vray_attribute):
            import maya.cmds
            import re

            self.path = path
            self.children = []
            self.vray_attributes = set()
            parents = [path]

            matcher = re.compile(r"(\w+)(=[ \w]+)?")
            if catch_vray_attribute:
                while parents:
                    for parent in parents:
                        try:
                            usr_attr = maya.cmds.getAttr(parent + '.vrayUserAttributes')
                            if not usr_attr:
                                continue
                            for match in matcher.finditer(usr_attr):
                                print match.group()
                                value = match.group(2)
                                if value == "=sel":
                                    self.vray_attributes.add(match.group(1))
                        except ValueError:
                            pass
                    parents = (maya.cmds.listRelatives(parents, fullPath=True, parent=True) or [])

        def add_child(self, child):
            self.children.append(child.rsplit(':', 1)[-1])

        def compute_pattern(self):
            if self.vray_attributes:
                return '(' + ' and '.join(['$%s*' % pattern for pattern in self.vray_attributes]) + ')'
            return ''

        def check_attribute(self, vray_attribute):
            attribute = vray_attribute.rsplit('=', 1)[0]
            return attribute in self.vray_attributes

        def __repr__(self):
            return '%s: %r' % (self.path, self.children)

    @classmethod
    def match_objects(cls, pattern, objects):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        matcher = MatchExpr(pattern)
        match = []

        def matches(object_name):
            def match_flag(pattern, obj=object_name):
                    parent = obj
                    while parent:
                        try:
                            if fnmatch.fnmatch(maya.cmds.getAttr('%s.vrayUserAttributes' % parent), pattern):
                                return True
                        except:
                            pass
                        parent = (maya.cmds.listRelatives(parent, fullPath=True, parent=True) or [''])[0]
                    return False

            context = dict(
                match_flag=match_flag,
                match_name=lambda pattern, obj=object_name: fnmatch.fnmatch(maya.cmds.ls(obj, shortNames=True)[0], pattern),
            )
            return eval(matcher.code(), context, context)
        for object_name in objects:
            if matches(object_name):
                match.append(object_name)
        return match

    @classmethod
    def select_from_pattern(cls, pattern):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")
        to_select = cls.match_objects(pattern, maya.cmds.ls('*'))
        maya.cmds.select(to_select)

    def match(self, objects):
        patterns = str(self.patterns).strip()
        return self.match_objects(patterns, objects)

    @classmethod
    def get_maya_parents(cls, maya, objects, catch_vray_attribute):
        all_shapes = maya.cmds.listRelatives(objects, allDescendents=True, path=True) or []
        all_shapes = set(maya.cmds.ls(objects + all_shapes, shapes=True) or [])

        parents = dict()
        for selected in all_shapes:
            shape_parents = maya.cmds.listRelatives(selected, allParents=True, path=True) or []
            print shape_parents
            if shape_parents:
                parent = shape_parents[0]
                for p in shape_parents:  # in case of instances
                    if p in objects:
                        parent = p
                        break
            else:
                parent = selected

            parent_short_name = '|'.join([part.rsplit(':', 1)[-1] for part in parent.split('|')])
            if parent_short_name not in parents:
                parents[parent_short_name] = cls._MayaParent(parent, catch_vray_attribute)
            parents[parent_short_name].add_child(selected)
        print parents.items()
        return parents

    @classmethod
    def check_vray_attribute(cls, vray_attribute, maya_objects):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        parents = cls.get_maya_parents(maya, maya_objects, True)

        if not parents:
            raise RuntimeError("Please select valid transforms !")

        not_valid = []
        for parent in parents.values():
            if not parent.check_attribute(vray_attribute):
                not_valid.append(parent.path)
        return not_valid

    @classmethod
    def set_vray_attribute(cls, maya_ids, vray_attribute):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        for maya_id in maya_ids:
            maya.cmds.vray('addAttributesFromGroup', maya_id, "vray_user_attributes", 1)
            maya.cmds.setAttr(maya_id + '.vrayUserAttributes', vray_attribute + '=sel', type='string')

    @classmethod
    def get_pattern_from_selection(cls, catch_vray_attribute):
        try:
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        selections = maya.cmds.ls(selection=True, long=True) or []
        parents = cls.get_maya_parents(maya, selections, catch_vray_attribute)

        if not parents:
            raise RuntimeError("Please select valid transforms !")

        pattern_list = []
        children_by_patterns = dict()
        root_children = set()

        for parent in parents.values():
            parent_pattern = parent.compute_pattern()
            child_patterns = set()

            for child in parent.children:
                child_patterns.add('*%s*' % child.rsplit(':', 1)[-1])

            if parent_pattern:
                if parent_pattern not in children_by_patterns:
                    children_by_patterns[parent_pattern] = set()
                children_by_patterns[parent_pattern].update(child_patterns)
            else:
                root_children.update(child_patterns)

        for pattern, children in children_by_patterns.iteritems():
            pattern_list.append('(' + pattern + ' and ' + '(' + ' or '.join(children) + '))')

        if root_children:
            pattern_list.append(' or '.join(child_patterns))

        if pattern_list:
            return ' or '.join(set(pattern_list))
        else:
            raise RuntimeError("Pattern building failed")

    @classmethod
    def make_create_selector_dialog(cls, main_window):
        from vrak.gui.selector_dialog import ExtendedCreateSelectorDialog
        return ExtendedCreateSelectorDialog(main_window)

    @classmethod
    def get_pattern_from_hypershade(cls, material_name, catch_vray_attribute):
        try:
            import maya
            import maya.cmds
        except ImportError:
            raise RuntimeError("You must be in maya to execute this action")

        if not maya.cmds.objExists(material_name):
            raise RuntimeError('Cannot find any material with name %r' % material_name)

        objects = cls.get_assigned(maya, material_name)
        if not objects:
            raise RuntimeError('Cannot find any object with shader %r' % material_name)

        parents = cls.get_maya_parents(maya, objects, catch_vray_attribute)

        if not parents:
            parents = objects

        pattern_list = []
        children_by_patterns = dict()
        root_children = set()

        for parent in parents.values():
            parent_pattern = parent.compute_pattern()
            child_patterns = set()

            for child in parent.children:
                child_patterns.add('*%s*' % child)

            if parent_pattern:
                if parent_pattern not in children_by_patterns:
                    children_by_patterns[parent_pattern] = set()
                children_by_patterns[parent_pattern].update(child_patterns)
            else:
                root_children.update(child_patterns)

        for pattern, children in children_by_patterns.iteritems():
            pattern_list.append('(' + pattern + ' and ' + '(' + ' or '.join(children) + '))')

        if root_children:
            pattern_list.append(' or '.join(root_children))

        if pattern_list:
            return ' or '.join(set(pattern_list))
        else:
            raise RuntimeError("Pattern building failed")


    @classmethod
    def get_assigned(cls, maya, material_name):
        maya.cmds.hyperShade(objects=material_name)
        objects = maya.cmds.ls(selection=True, long=True)
        return objects

    @VRAKEntity.exec_name
    def change_pattern(self, exec_context):
        StaticInput.close()

        with exec_context.log_section('Change Pattern'):
            StaticInput.current_context = exec_context
            app = exec_context.app

            StaticInput.input_dialog = self.make_create_selector_dialog(app.plugins().get_gui())
            StaticInput.input_dialog.set_vray_attributes_list(self.get_vray_attributes())
            StaticInput.input_dialog.set_vsl_load_items(self.get_vsl_load_items(app))
            StaticInput.current_eids = app.cmds.item.current.get_all()

            StaticInput.show()

    @VRAKEntity.exec_name
    def append_pattern(self, exec_context):
        StaticInput.close()

        with exec_context.log_section('Change Pattern'):
            StaticInput.current_context = exec_context
            app = exec_context.app

            StaticInput.input_dialog = self.make_create_selector_dialog(app.plugins().get_gui())
            StaticInput.input_dialog.set_vray_attributes_list(self.get_vray_attributes())
            StaticInput.input_dialog.set_vsl_load_items(self.get_vsl_load_items(app))
            StaticInput.current_eids = app.cmds.item.current.get_all()

            StaticInput.show(append=True)
