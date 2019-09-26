from six import string_types as basestring

from vrak.entities._base_entities import Util
from vrak.entities._base_entities import BoolParam


class DirectoryTweak(Util):
    work_to_repo = BoolParam(True)
    yetis = BoolParam(True)
    vdbs = BoolParam(True)
    proxies = BoolParam(True)
    bitmaps = BoolParam(True)
    vrscenes = BoolParam(True)

    def get_report(self, app):
        report = super(DirectoryTweak, self).get_report(app)
        return report

    def post_cook(self, cook_context):
        yetis = self.yetis
        vdbs = self.vdbs
        proxies = self.proxies
        bitmaps = self.bitmaps
        vrscenes = self.vrscenes
        work_to_repo = self.work_to_repo
        if work_to_repo is True:
            allowed = {
                'pgYetiVRay': yetis,
                'PhxShaderCache': vdbs,
                'GeomMeshFile': proxies,
                'BitmapBuffer': bitmaps,
                'VRayScene': vrscenes
            }

            for node_type, activation in allowed.iteritems():
                if activation:
                    nodes = cook_context.get_vray().utils.findByType(node_type)
                    for node in nodes:
                        params = cook_context.get_vray().utils.getPluginParams(node, getValues=True, onlyExisting=True)
                        for param, value in params.iteritems():
                            if isinstance(value, basestring):
                                if 'WORK' in value and 'KABARET' in value:
                                    cook_context.debug_log('Node : %s, old value : %s, new value : %s' % (node.name(), str(value), str(value).replace('WORK', 'SYSTEM/RVS/Repo')))
                                    new_value = value.replace('WORK', 'SYSTEM/RVS/Repo')
                                    node.set(param, new_value)
