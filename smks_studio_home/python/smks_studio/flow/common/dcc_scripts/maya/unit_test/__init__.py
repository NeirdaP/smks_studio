try:
    import maya.cmds as cmds
    import maya.mel as mel
except ImportError:
    cmds = None
    mel = None


TEST_CUBES_NAMES = ["TEST_CUBEBOTTOM", "TEST_CUBEMIDDLE", "TEST_CUBETOP"]
TEST_JOINT_NAMES = ["c_leg_TEST", "c_body_TEST", "c_arm_TEST"]
TEST_POSITIONS = [(0 + i % 2, 0.5 + i * 2, 0) for i in range(len(TEST_CUBES_NAMES))]


def create_template_sky():

    dome_light = cmds.shadingNode('VRayLightDomeShape', asLight=True)
    cmds.setAttr(dome_light + '.invisible', 0)
    cmds.setAttr(dome_light + '.domeSpherical', 1)
    cmds.setAttr(dome_light + '.intensityMult', 1.5)
    cmds.setAttr(dome_light + '.locatorScale', 3)
    cmds.setAttr(dome_light + ".texResolution", 1024)

    dome_file = cmds.shadingNode('file', name=dome_light + '_file', asTexture=True)
    dome_texture = cmds.shadingNode('VRayPlaceEnvTex', name='vrayPlaceEnvTex', asUtility=True)

    # connect the selected image to the file node. Set filter type.
    cmds.setAttr(dome_file + '.fileTextureName',
                 r"L:\IMAGESBANK\ENV_HDRI\sIBL_collection\Sierra_Madre_B\Sierra_Madre_B_HiRes_TMap.jpg", type='string')
    cmds.setAttr(dome_file + '.filterType', 0)

    # set environment texture to sphereical
    cmds.setAttr(dome_texture + '.mappingType', 2)

    # connect VRayPlaceEnvTex node
    cmds.connectAttr(dome_texture + '.outUV', dome_file + '.uvCoord')
    cmds.connectAttr(dome_light + '.worldMatrix[0]', dome_texture + '.transform')

    # Turn on rect tex
    cmds.setAttr(dome_light + '.useDomeTex', 1)

    # Get Light Shape Node
    shapes = cmds.listRelatives(dome_light, shapes=True)

    # connect file to light
    cmds.connectAttr(dome_file + '.outColor', shapes[0] + '.domeTex')

    return [dome_light, dome_file, dome_texture]


def create_render_template_scene(shader):
    from ..lighting import ensure_vray_loaded

    ensure_vray_loaded(lambda message: None)

    sphere = cmds.polySphere(sx=30, sy=30, r=5)[0]
    cmds.setAttr(sphere + ".translateY", 10)
    sphere_shape = cmds.listRelatives(sphere, shapes=True)[0]
    shdSG = cmds.sets(name='%sSG' % sphere_shape, empty=True, renderable=True, noSurfaceShader=True)
    cmds.connectAttr('%s.outColor' % shader, '%s.surfaceShader' % shdSG)
    cmds.sets(sphere_shape, e=True, forceElement=shdSG)

    plane = cmds.polyPlane(width=60, height=60, sx=15, sy=15)[0]
    plane_shape = cmds.listRelatives(plane, shapes=True)[0]
    plane_shd_group = cmds.sets(name='%sSG' % plane_shape, empty=True, renderable=True, noSurfaceShader=True)

    plane_file = cmds.shadingNode('file', name=plane + '_file', asTexture=True)
    pattern_shader = cmds.createNode('VRayMtl')

    cmds.setAttr(plane_file + '.fileTextureName', r"L:\IMAGESBANK\Mire\hv10_mire.jpg", type='string')
    cmds.setAttr(plane_file + '.filterType', 0)

    cmds.connectAttr(plane_file + '.outColor', pattern_shader + '.color')
    cmds.connectAttr('%s.outColor' % pattern_shader, '%s.surfaceShader' % plane_shd_group)

    # cmds.setAttr(pattern_shader + ".illumColor", 0.1, 0.1, 0.1, type="double3")

    cmds.sets(plane_shape, e=True, forceElement=plane_shd_group)

    light = cmds.directionalLight(rotation=(-90, 15, 50), intensity=1.2, decayRate=1)

    sky_lights = create_template_sky()
    return [sphere, plane, shdSG, plane_shd_group, pattern_shader, light] + sky_lights


def render_vray(output, width, height, format='png'):
    vray = cmds.ls('vraySettings')[0]
    cmds.undoInfo(openChunk=True)

    cmds.setAttr('%s.fileNamePrefix' % vray, output, type="string")
    cmds.setAttr('%s.imageFormatStr' % vray, format, type="string")
    name = cmds.createNode('VRaySettingsNode', name='vraySettings')
    cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
    cmds.setAttr(name + ".height", width)
    cmds.setAttr(name + ".width", height)
    cmds.setAttr(name + ".globopt_geom_displacement", 1)
    cmds.setAttr(name + ".globopt_render_viewport_subdivision", 1)
    cmds.setAttr(name + ".ddisplac_maxSubdivs", 64)
    cmds.undoInfo(closeChunk=True)
    try:
        cmds.vrend()
    except Exception:
        pass
    cmds.undo()


def create_template_camera(targets):
    """
    Make a camera which look at the targets
    :param targets: list of maya objects
    :return: camera_transform, camera_shape
    """

    cameras = cmds.camera()
    camera = cameras[0]
    box = cmds.exactWorldBoundingBox(targets)
    if not box:
        raise RuntimeError("Cannot find any object in the scene !")
    cmds.setAttr("%s.translateX" % camera, box[0] * 0.75)
    cmds.setAttr("%s.translateY" % camera, box[4] * 1.5)
    cmds.setAttr("%s.translateZ" % camera, box[2] * 0.75)
    cmds.viewLookAt(camera, pos=((box[0] + box[3]) * 0.5, 1 + (box[1] + box[4]) * 0.5, (box[2] + box[5]) * 0.5))
    panels = cmds.getPanel(visiblePanels=True)
    panel = None
    for model_panel in cmds.getPanel(type='modelPanel'):
        if model_panel in panels:
            panel = model_panel
            break
    if panel:
        cmds.modelPanel(panel, edit=True, camera=camera)
    return cameras


def make_mod_test_scene():
    cubes = []

    for i in range(len(TEST_CUBES_NAMES)):
        cube = cmds.polyCube(name=TEST_CUBES_NAMES[i], w=1, h=1, d=1, sx=1, sz=1, ax=[0, 1, 0], cuv=4, ch=1)
        cmds.select(cube[0], r=True)
        cmds.move(*TEST_POSITIONS[i])
        cubes += cube

    cmds.select(cubes)


def mak_setup_test_scene():
    joints = []

    joints.append(cmds.joint(name=TEST_JOINT_NAMES[0], p=TEST_POSITIONS[0]))
    for i in range(1, len(TEST_JOINT_NAMES)):
        joints.append(cmds.joint(name=TEST_JOINT_NAMES[i], p=TEST_POSITIONS[i]))
        cmds.joint(TEST_JOINT_NAMES[i - 1], e=True, sao="yup", zso=True, oj='xyz')

    for i in range(0, len(TEST_CUBES_NAMES)):
        cmds.select(cmds.ls([TEST_CUBES_NAMES[i], TEST_JOINT_NAMES[i]]), r=True)
        cmds.parent()

    for i in range(0, len(TEST_CUBES_NAMES) - 1, 2):
        cmds.select(cmds.ls([TEST_JOINT_NAMES[i + 2], TEST_JOINT_NAMES[i]]), r=True)
        cmds.ikHandle()

    cmds.select(joints)


def make_lighting_test_scene():
    from ..lighting import ensure_vray_loaded

    ensure_vray_loaded(lambda message: None)

    plane = cmds.polyPlane(width=60, height=60, sx=15, sy=15)[0]
    plane_shape = cmds.listRelatives(plane, shapes=True)[0]
    plane_shd_group = cmds.sets(name='%sSG' % plane_shape, empty=True, renderable=True, noSurfaceShader=True)

    plane_file = cmds.shadingNode('file', name=plane + '_file', asTexture=True)
    pattern_shader = cmds.createNode('VRayMtl')

    cmds.setAttr(plane_file + '.fileTextureName', r"L:\IMAGESBANK\Mire\hv10_mire.jpg", type='string')
    cmds.setAttr(plane_file + '.filterType', 0)

    cmds.connectAttr(plane_file + '.outColor', pattern_shader + '.color')
    cmds.connectAttr('%s.outColor' % pattern_shader, '%s.surfaceShader' % plane_shd_group)

    # cmds.setAttr(pattern_shader + ".illumColor", 0.1, 0.1, 0.1, type="double3")

    cmds.sets(plane_shape, e=True, forceElement=plane_shd_group)

    light = cmds.directionalLight(rotation=(-90, 15, 50), intensity=1.2, decayRate=1)

    sky_lights = create_template_sky()
