import pprint
import os

from slop.app.input import FormInput

from ..value_types import AColor

from .._base_entities import Settings, Gizmo, Geom, Light, Shader, Util, Param, FolderParam
from .._base_entities import Render as _Render, EntityWithTargets

from .factory import VRAKRenderFactory


def get_user_disk():
    try:
        user_path = os.environ["USERPROFILE"]
    except KeyError:
        user_path = os.path.expanduser('~')
    return os.path.splitdrive(user_path)[0]


@VRAKRenderFactory.register
class Render(_Render):
    entities = Param(None)
    verbose = Param(False)
    camera = Param()
    use_yeti = Param(False)
    use_glm = Param(True)
    clear_vray_script_params = Param(True)

    def _get_camera(self):
        return self.camera or ''  # Empty string will use the default camera (which does not always work...)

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
        import traceback
        import sys

        cook_context.set_verbose(self.verbose)

        with cook_context.log_section('Setting Cook Context user data from Render Entity'):
            cook_context.set_user_data('render_eid', self.eid)
            for name, value in self.get_params().items():
                cook_context.set_user_data(name, value)
            for name, value in self.get_user_params().items():
                cook_context.set_user_data(name, value)

        scene = cook_context.scene
        if scene is None:
            raise Exception('Render Entity without scene!?!')

        self.check_modifications_before_render(cook_context)

        etypes = (Settings, Gizmo, Geom, Light, Shader, Util)
        entities = scene.get_typed_entities(self.entities)
        errors = []
        with cook_context.log_section('[Render %r: Pre-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Pre-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Pre-Cook %r', eid):
                            try:
                                entity.pre_cook(cook_context)
                            except Exception:
                                errors.append(('PRECOOK %s' % eid, sys.exc_info()))

        with cook_context.log_section('[Render %r: Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Cook %r', eid):
                            try:
                                entity.cook(cook_context)
                            except Exception:
                                errors.append(('COOK %s' % eid, sys.exc_info()))

        with cook_context.log_section('[Render %r: Post-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Post-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Post-Cook %r', eid):
                            try:
                                entity.post_cook(cook_context)
                            except Exception:
                                errors.append(('POSTCOOK %s' % eid, sys.exc_info()))

        cleanup = self.get_user_params().get('CLEANUP', False)
        if cleanup:
            self._cleanup(cook_context)

        cook_context.display_warnings()

        if errors:
            for message, exc_info in errors:
                traceback.print_exception(exc_info[0], exc_info[1], exc_info[2])
            errors = [
                message.replace(',', ',<br/>\n') + '<br/>\n' +
                '\n'.join(traceback.format_exception(exc_info[0], exc_info[1], exc_info[2])[-2:])
                for message, exc_info in errors
            ]
            FormInput.message_box(cook_context.app, "Error when cooking VRAK",
                                  '\n<br/> - '.join(["Following errors have occurred:"] + errors))
            vray = cook_context.get_vray()
            nodes = vray.utils.findByType('Node')
            for node in nodes:
                vray.utils.delete(node)
            raise RuntimeError("Vray Render Abort: ")

    def _cleanup(self, cook_context):
        vray = cook_context.get_vray()
        with cook_context.log_section('Cleaning Up Shaders'):
            with cook_context.log_section('Reversing Connections'):
                plugin_names = set()
                downstream_connections = {}
                for plugin in vray.utils.findByName('*'):
                    if plugin.type() == 'SettingsEXR':
                        continue  # bugged plugin :/
                    #  cook_context.log("%s %s", plugin.type(), plugin.name())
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
                cook_context.log('Found %s plugins, %s usage connections', len(plugin_names),
                                 len(downstream_connections))

            with cook_context.log_section('Finding unconnected'):
                unconnected = []
                for name in sorted(plugin_names):
                    if name not in downstream_connections:
                        plugins = vray.utils.findByName(name)
                        if not plugins:
                            cook_context.log('Cannot find any plugin for %r', name)

                        plugin = plugins.pop()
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
                    if 1 or force:
                        vray.utils.delete(plugin.name())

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
                    delete(plugin)

    def _collect_upstream_plugins(self, vray, plugin, collection, param_name=None):
        if param_name is None:
            # follow all:
            plugin_params = vray.utils.getPluginParams(plugin, True)
        else:
            # follow only this one
            connected = plugin.get('material')
            plugin_params = {param_name: connected}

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

    _LAST_REPORT_SAVE_PATH = os.path.join(get_user_disk(), '/temp/vrscene_inpect.txt')

    inspect_after_cook = Param(None)
    list_names = Param(True)
    type_pattern = Param()
    name_pattern = Param()
    show_params = Param(True)
    show_values = Param(True)

    def get_report(self, app):
        ret = [
            super(VRSceneInspect, self).get_report(app),
            '<p>This Entity store informations about the vray scene content and shows it in its report.</p>'
            '<p>If the "inspect_after_cook" param is not empty it must contain the path of a '
            'Render node to trigger before the inspection.</p>'
        ]

        data = self.__class__._DATA
        if not data:
            ret.append('<p>No data found. Please launch a render.</p>')
        else:
            ret.append('<pre>%s</pre>' % (pprint.pformat(data),))
        return '\n'.join(ret)

    @_Render.exec_name
    def save_report(self, exec_context):

        inputs = FormInput('Save VRSceneInspect Report')
        inputs.add_field('Save To', 'browse_save', value=str(self._LAST_REPORT_SAVE_PATH or ''))
        inputs.add_button('Save', 1)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        report_path = inputs.get_value('Save To').strip()
        self._LAST_REPORT_SAVE_PATH = report_path

        report = self.get_report(exec_context.app)
        with open(report_path, 'w') as fh:
            fh.write(report)
        exec_context.log('VRSceneInspect report saved to %r' % (report_path,))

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
                        params.append('%s-->%s' % (pname, v.name()))
                    else:
                        rv = repr(v)
                        if len(rv) > 200:
                            rv = rv[:200] + '...(truncated)'
                        params.append('%s = %s' % (pname, rv))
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
class VrayExporter(_Render):
    entities = Param(None)
    verbose = Param(False)
    camera = Param()
    first = Param()
    last = Param()
    use_yeti = Param(False)
    use_glm = Param(False)
    vrscene_export_folder = FolderParam("")
    separate_files = Param(True)

    def __init__(self, eid, **param_values):
        super(VrayExporter, self).__init__(eid, **param_values)
        self.materials = dict()
        self.textures = dict()
        self.bitmaps = dict()
        self.do_packaging = False

    def _create_bat_file(self, file_path, frame_range):
        import maya.cmds
        '''
        Create a bat file with current VRay version set
        '''
        # Get path
        vray_root_path = maya.cmds.pluginInfo('vrayformaya.mll', query=True, path=True).split('maya_vray')[0].replace(
            '/', '\\')
        bat_file_path = file_path.replace('vrscene', 'bat')
        layers = maya.cmds.ls("VRAK", type='renderSetupLayer') or maya.cmds.ls(type='renderLayer')

        env = dict((key, value) for key, value in os.environ.items()
                   if any(asked in key for asked in ('VRAY',)))
        env["PATH"] = env.get("PATH", '') + ";%s" % ';'.join((
            os.path.join(vray_root_path, "vray/bin"),
            os.path.join(vray_root_path, "maya_vray/bin"),
            os.path.join(vray_root_path, "maya_root/bin"),
        ))

        bat_file_content = [
            "@echo off",
            "cd %s" % os.path.dirname(file_path)
        ]
        for key, value in env.items():
            if len(value) > 1:
                bat_file_content.append("set %s=%s" % (key, value))

        w, h = maya.cmds.getAttr("vraySettings.width"), maya.cmds.getAttr("vraySettings.height")

        bat_file_content.append(
            '%s/maya_vray/bin/vray -sceneFile="%s" '
            '-imgFile="./OUTPUTS/%s.%s" -imgWidth %s -imgHeight %s -region=0;0;%s;%s -display=0 -frames=%d;%d '
            '-verboseLevel=2 -progressUpdateFreq=30000'
            % (vray_root_path, file_path.replace('\\', '/'),
               "%s-Render_%s" % (os.path.basename(file_path).rsplit(".", 1)[0], self._name),
               maya.cmds.getAttr("vraySettings.imageFormatStr").split('(', 1)[0].strip(),
               w, h, w, h,
               frame_range[0], frame_range[1])
        )

        with open(bat_file_path, 'w') as fh:
            fh.write('\n'.join(bat_file_content))

    def _configure_maya_export_vrscene(self, render, exec_context):
        '''
        Configure maya to export vrscene file.
        Setting vray export options (disable render, enable export vrscene, activate file separation)
        Setting animation export
        '''
        import maya.cmds
        import os

        # Manage folders
        scene_file = maya.cmds.file(q=True, sn=True)
        scene_name = os.path.basename(scene_file)

        try:
            export_path = self.vrscene_export_folder.get()
        except:
            export_path = str(self.vrscene_export_folder)

        file_path = os.path.join(export_path, scene_name.rsplit('.', 1)[0] + '_%s.vrscene' % self._name)
        if not os.path.exists(export_path):
            os.makedirs(export_path)

        # Get frame range
        start_frame = self.first
        if not start_frame:
            start_frame = maya.cmds.playbackOptions(query=True, ast=True)

        end_frame = self.last
        if not end_frame:
            end_frame = maya.cmds.playbackOptions(query=True, aet=True)

        # Enable vrscene export
        maya.cmds.setAttr('vraySettings.vrscene_on', not render)
        maya.cmds.setAttr('vraySettings.vrscene_render_on', render)
        maya.cmds.setAttr('vraySettings.vrscene_filename', file_path, type="string")
        maya.cmds.setAttr('vraySettings.misc_separateFiles', self.separate_files)

        # Enable animation export
        maya.cmds.setAttr("vraySettings.animBatchOnly", render)
        maya.cmds.setAttr('vraySettings.animType', not render)
        maya.cmds.setAttr('defaultRenderGlobals.startFrame', start_frame)
        maya.cmds.setAttr('defaultRenderGlobals.endFrame', end_frame)
        frame_range = [start_frame, end_frame]

        return file_path, frame_range

    def _clean_config_vrscene(self, exec_context):
        '''
        Clean export configuration (activate render, disable export, disable anim)
        '''
        import maya.cmds

        # Disable vrscene export
        maya.cmds.setAttr('vraySettings.vrscene_on', 0)
        maya.cmds.setAttr('vraySettings.vrscene_render_on', 1)

        # Disable animation export
        maya.cmds.setAttr('vraySettings.animType', 0)

    def _get_camera(self):
        return self.camera or ''  # Empty string will use the default camera (which does not always work...)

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

    def render(self, exec_context):
        self.do_packaging = False
        self._configure_maya_export_vrscene(True, exec_context)
        super(VrayExporter, self).render(exec_context)

    def _repath_includes_of_vrscenes(self, vrscene_path, exec_context):
        export_path = os.path.dirname(vrscene_path)

        vrscene_content = []
        with exec_context.log_section("Repathing vrscenes"):
            with open(vrscene_path, "r") as fp:
                for line in fp:
                    if "#include" in line:
                        path = os.path.abspath(line.split('"')[1])
                        exec_context.debug_log(path)
                        path = './' + os.path.relpath(path, export_path).replace('\\', '/')
                        exec_context.debug_log(path)
                        line = "#include \"{}\"\n".format(path)
                    vrscene_content.append(line)
        with open(vrscene_path, "w") as fp:
            fp.writelines(vrscene_content)

    def create_process_metadata_json(self, time, folder):
        """
        Write process info into a JSON ,we can possibly add more info.
        :param (str) time: time of the process
        :param folder: where the .JSON is done
        """
        import json
        info_process = {"Time": time}
        with open(os.path.join(folder, "process_time.json"), 'w') as file:
            json.dump(info_process, file)

    @_Render.exec_name
    def export(self, exec_context):
        '''
        Right click option to export this render entity to vrscene. And write into a JSON the time of the
        process in the vrscene_export_folder folder
        '''
        from smks_kabaret.utils import print_time
        import time

        try:
            export_path = self.vrscene_export_folder.get()
        except:
            export_path = str(self.vrscene_export_folder)

        start_time = print_time("-_-_-_-Start of Export-_-_-_-")

        self.do_packaging = True
        exec_context.build_all_entities()

        # Prepare maya to export render
        print("CONFIG")
        file_path, frame_range = self._configure_maya_export_vrscene(False, exec_context)
        # Create bat launcher
        print("BAT")
        self._create_bat_file(file_path, frame_range)
        # Launch render using VRAK entities
        print("RENDER")
        self._configure_and_launch_maya_render(exec_context)

        end_time = print_time("-_-_-_-End of Export-_-_-_-")
        delta_time = end_time - start_time
        time_str = time.strftime("%Hh %Mmin %Ssec", time.gmtime(delta_time))
        self.create_process_metadata_json(time_str, export_path)
        self._repath_includes_of_vrscenes(file_path, exec_context)

    def add_material(self, material, node, recursive=False):
        if material.name() not in self.materials:
            self.materials[material.name()] = list()
        self.materials[material.name()].append(node)
        if recursive:
            for param in material.params(onlyExisting=True):
                if param.startswith("base"):  # some brdf wrap other brdf
                    self.find_materials(node, material.get(param))
                elif param == "brdfs":
                    for child in material.get('brdfs'):
                        self.find_materials(node, child)

    def find_materials(self, node, current_plugin=None):
        """
        It seeks recursively materials in the Vray scene from the given node
        if current_plugin is None (default value), then the search start from node
        :param node: Vray Node from which we started to find materials
        :param current_plugin: current Vray Plugin from which we are seeking materials
        """
        import vray
        import vray.utils
        import vray.transform

        if not current_plugin:
            current_plugin = node

        if isinstance(current_plugin, vray.utils.PluginOutput):
            current_plugin = current_plugin.plugin
        if isinstance(current_plugin, vray.utils.Plugin):
            if current_plugin.type() == 'Node':
                self.find_materials(node, current_plugin.get('material'))
                self.add_material(current_plugin.get('geometry'), node, recursive=False)
            elif current_plugin.type().endswith('BRDF'):
                self.find_materials(node, current_plugin.get('brdf'))
            elif current_plugin.type() == 'MtlWrapper':
                self.find_materials(node, current_plugin.get('base_material'))
            elif current_plugin.type() in ('MtlMaterialID', 'MtlRenderStats'):
                self.find_materials(node, current_plugin.get('base_mtl'))
            elif current_plugin.type().startswith('BRDF'):
                self.add_material(current_plugin, node, recursive=True)
            elif current_plugin.type().startswith('Mtl2Sided'):
                print(current_plugin)
                self.find_materials(node, current_plugin.get('front'))
                self.find_materials(node, current_plugin.get('back'))
                for param in current_plugin.params(onlyExisting=True):
                    print(param)
                    # self.find_materials(node, current_plugin.get(param))
            else:
                for param in current_plugin.params(onlyExisting=True):
                    self.find_materials(node, current_plugin.get(param))

    def find_textures(self, node, vray_plugin):
        """
        Finds all textures recursively from a vray object
        It fills the "textures" attribute
        You may call it like this self.find_texture(vray_node, this_node's_material)
        :param node: First vray.Node we start searching from
        :param vray_plugin: Current Vray object being checked
        """
        import vray
        import vray.utils
        import vray.transform

        if isinstance(vray_plugin, vray.utils.PluginOutput):
            vray_plugin = vray_plugin.plugin
        if isinstance(vray_plugin, vray.utils.Plugin):
            if vray_plugin.type() == "TexBitmap":
                self.find_textures(node, vray_plugin.get("bitmap"))
            elif vray_plugin.type() == "ColorCorrect":
                self.find_textures(node, vray_plugin.get("texture_map"))
            elif vray_plugin.type() == "BitmapBuffer":
                if node.name() not in self.textures:
                    self.textures[node.name()] = set()
                self.textures[node.name()].add(vray_plugin.name())
            elif vray_plugin.type() == "TexLayered":
                for texture in vray_plugin.get("textures"):
                    self.find_textures(node, texture)
            elif vray_plugin.type() == "BRDFVRayMtl":
                for param in vray_plugin.params():
                    self.find_textures(node, vray_plugin.get(param))
            else:
                for param in vray_plugin.params(onlyExisting=True):
                    l_param = param.lower()
                    if any(key in l_param
                           for key in ('color', 'diffuse', 'reflect', 'texture', '_tex', 'input', '_map')):
                        self.find_textures(node, vray_plugin.get(param))
        elif isinstance(vray_plugin, list):
            for child in vray_plugin:
                self.find_textures(node, child)

    def package(self, destination_dir, cook_context):
        import os
        import maya.cmds
        import glob
        import vray
        import vray.utils
        import vray.transform

        from smks_studio.utils import file as file_utils

        self.materials = dict()
        self.textures = dict()
        self.bitmaps = dict()
        w, h = maya.cmds.getAttr("vraySettings.width"), maya.cmds.getAttr("vraySettings.height")

        maya.cmds.vray("vfbControl", "-setregion", "reset")
        with cook_context.log_section("Configuring for Standalone Render"):
            for settings in vray.utils.findByType('SettingsOutput'):
                pass  # do things with settings.set

        with cook_context.log_section("Packaging"):
            for node in vray.utils.findByType('Node'):
                self.find_materials(node, node)

            for node in vray.utils.findByType('Light*'):
                self.find_textures(node, node)

            for material, nodes in self.materials.items():
                for node in nodes:
                    self.find_textures(node, vray.utils.Plugin(material))

            for node, bitmaps_set in self.textures.items():
                for bitmap in bitmaps_set:
                    node = vray.utils.Plugin(node)
                    bitmap = vray.utils.Plugin(bitmap)
                    file = bitmap.get("file").replace('\\', '/')
                    try:
                        user_attributes = node.get("user_attributes").split(';')
                    except Exception:
                        user_attributes = []
                    for attribute in user_attributes:
                        if '=' in attribute:
                            key, value = attribute.split('=')
                            file = file.replace('<%s>' % key, value)
                    if bitmap.name() not in self.bitmaps:
                        self.bitmaps[bitmap.name()] = set()
                    self.bitmaps[bitmap.name()].add(file)

            dirs = []
            for bitmap, files in self.bitmaps.items():
                for file in files:
                    dirs.append(os.path.dirname(file))

            dirs = file_utils.find_common_dirs(dirs, 4)

            for bitmap, files in self.bitmaps.items():
                bitmap = vray.utils.Plugin(bitmap)
                for file in files:
                    for dir in dirs:
                        if file.startswith(dir):
                            for f in glob.glob(file.replace('<UDIM>', '*')):
                                dst = os.path.join(destination_dir, os.path.relpath(f, dir))
                                file_utils.copy_file(f, os.path.dirname(dst),
                                                     if_exists_behavior=file_utils.UPDATE_IF_EXISTS, ensure_dir_exists=True)

                file = bitmap.get('file').replace('\\', '/')
                for dir in dirs:
                    if file.startswith(dir):
                        file = os.path.join(r".", os.path.relpath(file, dir)).replace('\\', '/')
                bitmap.set('file', file)

    def cook(self, cook_context):
        import traceback
        import sys
        try:
            export_path = self.vrscene_export_folder.get()
        except:
            export_path = str(self.vrscene_export_folder)

        cook_context.set_verbose(self.verbose)

        with cook_context.log_section('Setting Cook Context user data from Render Entity'):
            cook_context.set_user_data('render_eid', self.eid)
            for name, value in self.get_params().items():
                cook_context.set_user_data(name, value)
            for name, value in self.get_user_params().items():
                cook_context.set_user_data(name, value)

        scene = cook_context.scene
        if scene is None:
            raise Exception('Render Entity without scene!?!')

        self.check_modifications_before_render(cook_context)

        etypes = (Settings, Gizmo, Geom, Light, Shader, Util)
        entities = scene.get_typed_entities(self.entities)
        errors = []
        with cook_context.log_section('[Render %r: Pre-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Pre-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Pre-Cook %r', eid):
                            try:
                                entity.pre_cook(cook_context)
                            except Exception:
                                errors.append(('PRECOOK %s' % eid, sys.exc_info()))

        with cook_context.log_section('[Render %r: Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Cook %r', eid):
                            try:
                                entity.cook(cook_context)
                            except Exception:
                                errors.append(('COOK %s' % eid, sys.exc_info()))

        with cook_context.log_section('[Render %r: Post-Cook]', self.eid):
            for etype in etypes:
                with cook_context.log_section('Post-Cook %s', etype.__name__):
                    eids = sorted(entities.get(etype, {}).keys())
                    for eid in eids:
                        entity = entities[etype][eid]
                        with cook_context.log_section('Post-Cook %r', eid):
                            try:
                                entity.post_cook(cook_context)
                            except Exception:
                                errors.append(('POSTCOOK %s' % eid, sys.exc_info()))

        try:
            do_packaging = self.do_packaging
        except AttributeError as e:
            print(e)
            do_packaging = False

        if do_packaging:
            self.package(export_path, cook_context)

        if errors:
            for message, exc_info in errors:
                traceback.print_exception(exc_info[0], exc_info[1], exc_info[2])
            errors = [
                message.replace(',', ',<br/>\n') + '<br/>\n' +
                '\n'.join(traceback.format_exception(exc_info[0], exc_info[1], exc_info[2])[-2:])
                for message, exc_info in errors
            ]
            FormInput.message_box(cook_context.app, "Error when cooking VRAK",
                                  '\n<br/> - '.join(["Following errors have occurred:"] + errors))
            vray = cook_context.get_vray()
            nodes = vray.utils.findByType('Node')
            for node in nodes:
                vray.utils.delete(node)
            raise RuntimeError("Vray Render Abort: ")

        else:
            cook_context.log("Cooking ended with success !")


@VRAKRenderFactory.register
class RenderMask(_Render, EntityWithTargets):
    targets = Param("")
    verbose = Param(True)

    extra_entities = Param(None)

    camera = Param()

    @_Render.exec_name
    def create_selector(self, exec_context):
        EntityWithTargets.create_selector(self, exec_context)

    def cook(self, cook_context):
        from .shaders.surface_shader import BlackHole, SurfaceShader
        from .selectors import Selector

        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        if self.extra_entities:
            with cook_context.log_section('Init RenderMask Extra Entities and Cook them'):
                classic_render = Render(
                    self.eid + '::RenderExtraEntities',
                    entities=self.extra_entities,
                    verbose=self.verbose,
                    camera=self.camera,
                )
                classic_render.cook(cook_context)

        with cook_context.log_section('Init RenderMask Sub-Entities and Pre-Cook them'):
            black = BlackHole(self.eid + '::BlackHole')
            black.pre_cook(cook_context)

            white = SurfaceShader(
                self.eid + '::White_SurfaceShader',
                color=AColor(1.0, 1.0, 1.0, 1.0),
                matte_opacity=AColor(1.0, 1.0, 1.0, 1.0),
            )
            white.pre_cook(cook_context)

        with cook_context.log_section('Assigning RenderMask Materials'):
            black_mat = black.get_material_plugin(cook_context)
            white_mat = white.get_material_plugin(cook_context)

            with cook_context.log_section('BlackHole EveryWhere'):
                all_nodes = cook_context.get_vray().utils.findByType('Node')
                for node in all_nodes:
                    node.set('material', black_mat)

            nodes = self.get_nodes_from_pattern(cook_context, targets)
            with cook_context.log_section('White Surface on Selected shapes'):
                for node in nodes:
                    node.set('material', white_mat)

        with cook_context.log_section('Post-Cook RenderMask Sub-Entities.'):
            black.post_cook(cook_context)
            white.post_cook(cook_context)


