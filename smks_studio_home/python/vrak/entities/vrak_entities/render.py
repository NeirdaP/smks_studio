'''


'''

import pprint

from slop.app.input import Input

from ..value_types import AColor

from .._base_entities import Settings, Gizmo, Geom, Light, Shader, Util, Param
from .._base_entities import Render as _Render

from .factory import VRAKRenderFactory

@VRAKRenderFactory.register
class Render(_Render):
    
    entities = Param(None)
    verbose = Param(False)
    camera = Param()
    first = Param()
    last = Param()

    def _get_camera(self):
        return self.camera or '' # Empty string will use the default camera (which does not always work...)

    def check_modifications_before_render(self, exec_context):
        exec_context.log('Installing VRAK Render for entity %r.', self.eid)

        scene = exec_context.scene
        if scene is None:
            raise Exception('Render Entity without scene!?!')

        entities = scene.get_typed_entities([], Light.__name__)
        with exec_context.log_section('Applying Gizmos'):
            eids = entities.get(Light, {}).keys()
            for eid in eids:
                entity = entities[Light][eid]
                with exec_context.log_section('Applying Gizmo of %r', eid):
                    try:
                        entity.apply_gizmo_before_render(exec_context)
                    except NotImplementedError:
                        pass

    def cook(self, cook_context):
        cook_context.set_verbose(self.verbose and True or False)

        with cook_context.log_section('Setting Cook Context user data from Render Entity'):
            cook_context.log('render_eid: %r', self.eid)
            cook_context.set_user_data('render_eid', self.eid)
            for name, value in self.get_params().items():
                cook_context.log('param %s: %r', name, value)
                cook_context.set_user_data(name, value)
            for name, value in self.get_user_params().items():
                cook_context.log('extra param %s: %r', name, value)
                cook_context.set_user_data(name, value)
            
        scene = cook_context.scene
        if scene is None:
            raise Exception('Render Entity without scene!?!')

        self.check_modifications_before_render(cook_context)

        etypes = (Settings, Gizmo, Geom, Light, Shader, Util)
        entities = scene.get_typed_entities(self.entities)

        with cook_context.log_section('[Render %r: Pre-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Pre-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype,{}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Pre-Cook %r', eid):
                            entity.pre_cook(cook_context)

        with cook_context.log_section('[Render %r: Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype,{}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Cook %r', eid):
                            entity.cook(cook_context)

        with cook_context.log_section('[Render %r: Post-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Post-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype,{}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Post-Cook %r', eid):
                            entity.post_cook(cook_context)
        
        cleanup = self.get_user_params().get('CLEANUP', False)
        if cleanup:
            self._cleanup(cook_context)
            # with cook_context.log_section('Cleaning Up Shaders'):
            #     all_nodes = vray.utils.findByType('Node')+vray.utils.findByType('*Light*')+vray.utils.findByType('Light*')
            #     used_plugins = []
            #     for node in all_nodes:
            #         self._collect_upstream_plugins(vray, node, used_plugins)
            #     used_plugins = dict([ (p.name(), p) for p in used_plugins ])
            #     used_plugins = used_plugins.values()
            #     cook_context.log("Got %s connected plugins", len(used_plugins))

            #     all_mtl = vray.utils.findByType('Mtl*')
            #     cook_context.log("Got %s Mtl* type plugins", len(all_mtl))
            #     to_delete = []
            #     for plugin in all_mtl:
            #         if plugin not in used_plugins:
            #             cook_context.log("Do not seams to be used (deleting it): %s %r", plugin.type(), plugin.name())
            #             connected = []
            #             self._collect_upstream_plugins(vray, plugin, connected)
            #             cook_context.log("  -> %s plugins()", len(connected))
            #             to_delete.extend(connected)
                        
            #     to_delete = dict([ (p.name(), p) for p in to_delete ])
            #     with cook_context.log_section('Total to delete: %s', len(to_delete)):
            #         i = 0
            #         min = 10
            #         max = 11
            #         for name in sorted(to_delete.keys()):
            #             i += 1
            #             if i < min:
            #                 continue
            #             if i > max:
            #                 break
            #             plugin = to_delete[name]
            #             cook_context.log('%s %r', plugin.type(), plugin.name())
            #             cook_context.log('-> %r', plugin in used_plugins)
            #             if 1:
            #                 vray.utils.delete(plugin.name())
            #             else:
            #                 param_names = vray.utils.getPluginParams(plugin, False)
            #                 cook_context.log('params: %r', param_names)
            #                 if 'specular_subdivs' in param_names:
            #                     plugin.set('specular_subdivs', 0)
            #                 if 'subdivs' in param_names:
            #                     plugin.set('subdivs', 0)

    def _cleanup(self, cook_context):
        vray = cook_context.get_vray()
        with cook_context.log_section('Cleaning Up Shaders'):
            with cook_context.log_section('Reversing Connections'):
                plugin_names = set()
                downstream_connections = {}
                for plugin in vray.utils.findByName('*'):
                    if plugin.type() == 'SettingsEXR':
                        continue # bugged plugin :/
                    #cook_context.log("%s %s", plugin.type(), plugin.name())
                    plugin_names.add(plugin.name())
                    params = vray.utils.getPluginParams(plugin, True)
                    for pname, pvalue in params.items():
                        sources = None
                        if isinstance(pvalue, vray.utils.Plugin):
                            sources = [pvalue]
                        elif isinstance(pvalue, vray.utils.PluginOutput):
                            sources = [pvalue.plugin]
                        elif isinstance(pvalue, list):
                            sources = []
                            for i in pvalue:
                                if isinstance(i, vray.utils.Plugin):
                                    sources.append(i)
                                elif isinstance(i, vray.utils.PluginOutput):
                                    sources.append(i.plugin)
                        if sources is not None:
                            for source in sources:
                                cl = downstream_connections.get(source.name(), [])
                                cl.append((plugin, pname))
                                downstream_connections[source.name()] = cl
                cook_context.log('Found %s plugins, %s usage connections', len(plugin_names), len(downstream_connections))

            with cook_context.log_section('Finding unconnected'):
                unconnected = []
                for name in sorted(plugin_names):
                    if name not in downstream_connections:
                        plugins = vray.utils.findByName(name)
                        if not plugins:
                            cook_context.log('  -> NOT FOUND??? %s', name)
                        plugin = plugins.pop()
                        if plugins:
                            cook_context.log('  -> FOUND MORE THAN ONE??? (more is %s)', plugins)
                        ptype = plugin.type()
                        if ptype in ('Node', 'RenderView', 'FilterArea', 'CameraDefault'):
                            continue
                        if 'Settings' in ptype:
                            continue
                        if 'Light' in ptype:
                            continue
                        if 'RenderChannel' in ptype:
                            continue
                        if 'default' in name:
                            continue
                        cook_context.log('  -> not connected %s (%s)', ptype, name)
                        unconnected.append(plugin)

            with cook_context.log_section('Deleting %s Branches', len(unconnected)):
                deleted = set()
                def delete(plugin, force=False):
                    if plugin.name() in deleted:
                        return
                    deleted.add(plugin.name())
                    cook_context.log('   delete %s %r', plugin.type(), plugin.name())
                    if 1 or force:
                        vray.utils.delete(plugin.name())

                
                # compute all branches BEFORE deleting some plugins
                branches = {}
                for plugin in unconnected:
                    branch = []
                    self._collect_upstream_plugins(vray, plugin, branch)
                    branches[plugin.name()] = branch

                for plugin in unconnected:
                    branch = branches[plugin.name()]
                    cook_context.log('%d plugins connected to %s %r'%(len(branch), plugin.type(), plugin.name()))
                    for up in branch:
                        delete(up)
                        # if up.name() in deleted:
                        #     continue
                        # deleted.add(up.name())
                        # cook_context.log('delete %s %r', up.type(), up.name())
                        # vray.utils.delete(up.name())
                    delete(plugin, 0)
                    # if plugin.name() in deleted:
                    #     continue
                    # deleted.add(plugin.name())
                    # cook_context.log('delete %s %r', plugin.type(), plugin.name())
                    # vray.utils.delete(plugin.name())


    def _collect_upstream_plugins(self, vray, plugin, collection, param_name=None):
        if param_name is None:
            # follow all:
            plugin_params = vray.utils.getPluginParams(plugin, True)
        else:
            # follow only this one
            connected = plugin.get('material')
            plugin_params = {param_name:connected}

        connected_plugins = None
        for pname, pvalue in plugin_params.items():
            if isinstance(pvalue, vray.utils.Plugin):
                connected_plugins = [pvalue]
            elif isinstance(pvalue, vray.utils.PluginOutput):
                connected_plugins = [pvalue.plugin]
            elif isinstance(pvalue, list):
                connected_plugins = []
                for i in pvalue:
                    if isinstance(i, vray.utils.Plugin):
                        connected_plugins.append(i)
                    elif isinstance(i, vray.utils.PluginOutput):
                        connected_plugins.append(i.plugin)
        if connected_plugins is None:
            return

        collection.extend(connected_plugins)
        for connected_plugin in connected_plugins:
            self._collect_upstream_plugins(vray, connected_plugin, collection)

@VRAKRenderFactory.register
class VRSceneInspect(_Render):
    _DATA = {}
    
    _LAST_REPORT_SAVE_PATH = 'E:/temp/vrscene_inpect.txt'
    
    inspect_after_cook = Param(None)
    list_names = Param(True)
    type_pattern = Param()
    name_pattern = Param()
    show_params = Param(True)
    show_values = Param(True)
    
    def get_report(self, app):
        ret = [super(VRSceneInspect, self).get_report(app)]
        ret.append(
            '<p>This Entity store informations about the vray scene content and shows it in its report.</p>'
            '<p>If the "inspect_after_cook" param is not empty it must contain the path of a '
            'Render node to trigger before the inspection.</p>'
        )

        data = self.__class__._DATA
        if not data:
            ret.append('<p>No data found. Please launch a render.</p>')
        else:
            ret.append('<pre>%s</pre>'%(pprint.pformat(data),))
        return '\n'.join(ret)

    @_Render.exec_name
    def save_report(self, exec_context):

        inputs = Input('Save VRSceneInspect Report')
        inputs.add_field('Save To', 'browse_save', str(self._LAST_REPORT_SAVE_PATH or ''))
        inputs.add_button('Save', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return
        
        report_path = inputs.get_value('Save To')
        self._LAST_REPORT_SAVE_PATH = report_path
        
        report = self.get_report(exec_context.app)
        with open(report_path, 'w') as fh:
            fh.write(report)
        exec_context.log('VRSceneInspect report saved to %r'%(report_path,))
        
    def inspect(self, cook_context):
        data = self.__class__._DATA
        
        vray = cook_context.get_vray()
        if self.list_names:
            data['All'] = {}
            for plugin in vray.utils.findByName('*'):
                ptype = plugin.type()
                try:
                    l = data['All'][ptype]
                except KeyError:
                    l = []
                    data['All'][ptype] = l
                l.append(self._collect_plugin(vray, plugin))
        
        type_pattern = self.type_pattern
        if type_pattern:
            type_pattern = type_pattern.strip()
            data['Matching Types'] = [ plugin.name() for plugin in vray.utils.findByType(type_pattern) ]
        
        name_pattern = self.name_pattern
        if name_pattern:
            name_pattern = name_pattern.strip()
            data['Matching Names'] = [ self._collect_plugin(vray, plugin) for plugin in vray.utils.findByName(name_pattern) ]
    
    def cook(self, cook_context):
        data = self.__class__._DATA
        data.clear()

        with cook_context.log_section('Scene Inspect Render %s', self.eid):
            if self.inspect_after_cook:
                cook_context.log('Inspecting after upstream cook %r', self.inspect_after_cook)
                try:
                    render = self.get_entity_from_path(cook_context.app, self.inspect_after_cook)
                except Exception as err:
                    data['ERROR'] = 'Could not find Render %r'%(self.inspect_after_cook,)
                    cook_context.log('Error finding upstream cook %r: %s', self.inspect_after_cook, err)
                    return
                try:
                    render.cook(cook_context)
                except Exception as err:
                    data['ERROR'] = 'There was an error while cooking %r: %s'%(self.inspect_after_cook, err)
                    cook_context.log('Error in upstream cook %r: %s', self.inspect_after_cook, err)
                    
            self.inspect(cook_context)
                
    def _collect_plugin(self, vray, plugin):
        if plugin.name() in ('vraySettingsEXR', ):
            return plugin.name()+' (cant get params w/o crashing on this! :/)'
        
        if self.show_params:
            if self.show_values:
                params = []
                plugin_params = vray.utils.getPluginParams(plugin, True)
                for pname in sorted(plugin_params.keys()):
                    v = plugin_params[pname]
                    if isinstance(v, vray.utils.Plugin):
                        params.append('%s-->%s'%(pname, v.name()))
                    else:
                        rv = repr(v)
                        if len(rv) > 200:
                            rv = rv[:200]+'...(truncated)'
                        params.append('%s = %s'%(pname, rv))
            else:
                params = vray.utils.getPluginParams(plugin, False)
            return {
                'PLUGIN TYPE': plugin.type(),
                'PLUGIN NAME': plugin.name(),
                'PLUGIN PARAMS': params,
            }
            
        else:
            return plugin.name()


@VRAKRenderFactory.register
class RenderMask(_Render):

    shapes = Param(None)
    verbose = Param(True)

    extra_entities = Param(None)

    camera = Param()
    
    def cook(self, cook_context):
        from .shaders.surface_shader import BlackHole, SurfaceShader
        from .selectors import Selector
        
        if self.extra_entities:
            with cook_context.log_section('Init RenderMask Extra Entities and Cook them'):
                classic_render = Render(
                    self.eid+'::RenderExtraEntities',
                    entities=self.extra_entities,
                    verbose=self.verbose,
                    camera=self.camera,
                )
                classic_render.cook(cook_context)
                
        with cook_context.log_section('Init RenderMask Sub-Entities and Pre-Cook them'):
            black = BlackHole(self.eid+'::BlackHole')
            black.pre_cook(cook_context)
            
            white = SurfaceShader(
                self.eid+'::White_SurfaceShader',
                color=AColor(1.0, 1.0, 1.0, 1.0),
                matte_opacity = AColor(1.0, 1.0, 1.0, 1.0),
            )
            white.pre_cook(cook_context)
        
            selector = Selector(
                self.eid+'::Selector',
                patterns=self.shapes
            )
            selector.pre_cook(cook_context)
        
        with cook_context.log_section('Assigning RenderMask Materials'):
            black_mat = black.get_material_plugin(cook_context)
            white_mat = white.get_material_plugin(cook_context)
            
            with cook_context.log_section('BlackHole EveryWhere'):
                all_nodes = cook_context.get_vray().utils.findByType('Node')
                for node in all_nodes:
                    node.set('material', black_mat)
                    if self.verbose:
                        cook_context.log(node.name())
                        
            with cook_context.log_section('White Surface on Selected shapes'):
                to_white = selector.get_selected_nodes(cook_context)
                for node in to_white:
                    node.set('material', white_mat)
                    if self.verbose:
                        cook_context.log(node.name())
                
        with cook_context.log_section('Post-Cook RenderMask Sub-Entities.'):
            black.post_cook(cook_context)
            white.post_cook(cook_context)
            selector.post_cook(cook_context)
            

