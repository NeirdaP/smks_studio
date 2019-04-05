'''

This entity is meant to be used in conjunction with this script:
P:\KABARET_PROJECTS\Keke\AWAY\_SCRIPT\_MAYA\pipe\netmarboule_ctrl.py

The following steps are needed:
-use a cgfx shader named "facial_cgfxshader" in setup/anim
-in a setup scene launch create_transfer_ctrl(), this will create a cube named "transfer_ctrl" connected to cgfxshader
-make sure that the generated cube is in BKSN asset set
-transfer_ctrl attributes will be baked in alembic due to "smks_" prefix
-in lighting scene launch create_netmarboule_texs(), this will create netmarboule texture plugin for each of the main characters and connect it to the transfer_ctrl
-every character asset need to have a specificly named shading network

This entity will look for each netmarboule plugin coming from maya and vrak.
Then it will replace those from vrak (static) by those from maya (animated)
Based on two anchors including name "color_anchor" and "alpha_anchor"

'''

from vrak.entities._base_entities import Geom

class NetmarbouleSwitch(Geom):
    def get_report(self, app):
        report = super(NetmarbouleSwitch, self).get_report(app)
        report += '<br>'.join((
            '''
This entity is meant to be used in conjunction with this script:
P:/KABARET_PROJECTS/Keke/AWAY/_SCRIPT/_MAYA/pipe/netmarboule_ctrl.py

The following steps are needed:
-use a cgfx shader named "facial_cgfxshader" in setup/anim
-in a setup scene launch create_transfer_ctrl(), this will create a cube named "transfer_ctrl" connected to cgfxshader
-make sure that the generated cube is in BKSN asset set
-transfer_ctrl attributes will be baked in alembic due to "smks_" prefix
-in lighting scene launch create_netmarboule_texs(), this will create netmarboule texture plugin for each of the main characters and connect it to the transfer_ctrl
-every character asset need to have a specificly named shading network

This entity will look for each netmarboule plugin coming from maya and vrak.
Then it will replace those from vrak (static) by those from maya (animated)
Based on two anchors including name "color_anchor" and "alpha_anchor"
            '''
        ))
        return report

    def post_cook(self, cook_context):

        # Get netmarboule_tex
        netmarboule_tex_list = cook_context.get_vray().utils.findByType('Baka_with_both_eyelids')
        # Sort those from maya(animated)
        netmarboule_tex_maya = []
        for netmarboule_tex in netmarboule_tex_list:
            if not 'VSL_Load' in netmarboule_tex.name():
                netmarboule_tex_maya.append(netmarboule_tex)

        cook_context.log(
            'Found %s texnet, %s from maya...' % (str(len(netmarboule_tex_list)), str(len(netmarboule_tex_maya))))

        if len(netmarboule_tex_maya) > 0:
            # Looking for color anchor
            color_anchor = cook_context.get_vray().utils.findByType('MayaGamma')
            for anchor in color_anchor:
                if '_color_anchor_' in anchor.name():
                    anchor_input = anchor.get('input')
                    if 'netmarboule' in anchor_input.name():
                        for netmarboule_maya in netmarboule_tex_maya:
                            if netmarboule_maya.name().split('_')[1] in anchor_input.name():
                                print netmarboule_maya.name().split('_')[1]
                                cook_context.log('Setting color %s in %s' % (netmarboule_maya.name(), anchor_input.name()))
                                anchor.set('input', netmarboule_maya)

            float3toacolors = cook_context.get_vray().utils.findByType('Float3ToAColor')
            for float3toacolor in float3toacolors:
                if '_alpha_anchor_' in float3toacolor.name():
                    float_target = float3toacolor.get('float1')
                    for netmarboule_maya in netmarboule_tex_maya:
                        if netmarboule_maya.name().split('_')[1] in str(float_target):
                            cook_context.log('Setting alpha %s' % (netmarboule_maya.name(),))
                            float3toacolor.set('float1', netmarboule_maya.output('outAlpha'))
                            float3toacolor.set('float2', netmarboule_maya.output('outAlpha'))
                            float3toacolor.set('float3', netmarboule_maya.output('outAlpha'))
        else:
            cook_context.log('No textures found coming from maya, keeping vrak shading network')
