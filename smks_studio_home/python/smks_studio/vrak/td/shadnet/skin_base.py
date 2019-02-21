'''
scene = VRScene()

#--- Declaration
VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_0_gsRGB')
VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_1_gsRGB')
VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_2_g1_0')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_base_2dT')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_base_2dT1')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_base_2dT2')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_base_2dT3')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_base_2dT4')
VRSceneObject(scene, 'TexBitmap', 'skin_base_file1@skin_base_2dT1')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_file1@skin_base_2dT1@color')
VRSceneObject(scene, 'TexBitmap', 'skin_base_file2@skin_base_2dT2')
VRSceneObject(scene, 'TexBitmap', 'skin_base_file@skin_base_2dT')
VRSceneObject(scene, 'MayaGamma', 'skin_base_gamma')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_layeredT@_2')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_layeredT@texlayer_0')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_layeredT@texlayer_1')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_layeredT@texlayer_2')
VRSceneObject(scene, 'TexLayered', 'skin_base_layeredT@texlayered')
VRSceneObject(scene, 'TexNoiseMaya', 'skin_base_noise')
VRSceneObject(scene, 'TexNoiseMaya', 'skin_base_noise1')
VRSceneObject(scene, 'BRDFLayered', 'skin_base_vrBl_Mtl@brdf')
VRSceneObject(scene, 'TexAColor', 'skin_base_vrBl_Mtl@brdf_base_blend_color')
VRSceneObject(scene, 'TexAColor', 'skin_base_vrBl_Mtl@brdf_blend_amount_0_color')
VRSceneObject(scene, 'MtlSingleBRDF', 'skin_base_vrBl_Mtl@mtl')
VRSceneObject(scene, 'BRDFGGX', 'skin_base_vr_Mtl@blinn')
VRSceneObject(scene, 'BRDFLayered', 'skin_base_vr_Mtl@brdflayered')
VRSceneObject(scene, 'BRDFBump', 'skin_base_vr_Mtl@bump')
VRSceneObject(scene, 'BRDFDiffuse', 'skin_base_vr_Mtl@diffuse')
VRSceneObject(scene, 'TexFresnel', 'skin_base_vr_Mtl@fresnel')
VRSceneObject(scene, 'TexAColorOp', 'skin_base_vr_Mtl@fresnel_black_color@tex_with_amount')
VRSceneObject(scene, 'BRDFSkinComplex', 'skin_base_vr_skin')
VRSceneObject(scene, 'BRDFBump', 'skin_base_vr_skin@bump')

#--- Configuration
scene['bitmapBuffer_0_gsRGB'].set(
    allow_negative_colors=1,
    color_space=1,
    file='P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Shared/Shared-Shad-Maps/Shared-Shad-Maps/SPEC.<UDIM>.jpg',
    filter_blur=1.0,
    filter_type=0,
    frame_number=0,
    frame_offset=0,
    frame_sequence=None,
    gamma=0.45454543828964233,
    ifl_end_condition=0,
    ifl_playback_rate=1.0,
    ifl_start_frame=0,
    interpolation=0,
    load_file=1,
    maya_compatible=1,
    psd_alpha_name=None,
    psd_group_name=None,
    use_data_window=None,
)
scene['bitmapBuffer_1_gsRGB'].set(
    allow_negative_colors=1,
    color_space=1,
    file='P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Shared/Shared-Shad-Maps/Shared-Shad-Maps/RGB.<UDIM>.jpg',
    filter_blur=1.0,
    filter_type=0,
    frame_number=0,
    frame_offset=0,
    frame_sequence=None,
    gamma=0.45454543828964233,
    ifl_end_condition=0,
    ifl_playback_rate=1.0,
    ifl_start_frame=0,
    interpolation=0,
    load_file=1,
    maya_compatible=1,
    psd_alpha_name=None,
    psd_group_name=None,
    use_data_window=None,
)
scene['bitmapBuffer_2_g1_0'].set(
    allow_negative_colors=1,
    color_space=0,
    file='P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Shared/Shared-Shad-Maps/Shared-Shad-Maps/SSS.<UDIM>.jpg',
    filter_blur=1.0,
    filter_type=0,
    frame_number=0,
    frame_offset=0,
    frame_sequence=None,
    gamma=1.0,
    ifl_end_condition=0,
    ifl_playback_rate=1.0,
    ifl_start_frame=0,
    interpolation=0,
    load_file=1,
    maya_compatible=1,
    psd_alpha_name=None,
    psd_group_name=None,
    use_data_window=None,
)
scene['skin_base_2dT'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=1.0,
    repeat_u_tex=1.0,
    repeat_v=1.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['skin_base_2dT1'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=1.0,
    repeat_u_tex=1.0,
    repeat_v=1.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['skin_base_2dT2'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=1.0,
    repeat_u_tex=1.0,
    repeat_v=1.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['skin_base_2dT3'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=200.0,
    repeat_u_tex=1.0,
    repeat_v=200.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['skin_base_2dT4'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=20.0,
    repeat_u_tex=1.0,
    repeat_v=20.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['skin_base_file1@skin_base_2dT1'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    bitmap=scene['bitmapBuffer_2_g1_0'],
    color=None,
    color_mult=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    h=1.0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    tile=1,
    tile_u=None,
    tile_v=None,
    u=0.0,
    un_noise_phase=0.0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['skin_base_2dT1'],
    v=0.0,
    w=1.0,
)
scene['skin_base_file1@skin_base_2dT1@color'].set(
    alpha=None,
    blue=None,
    color_a=scene['skin_base_file1@skin_base_2dT1'],
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=None,
    result_b=None,
    sum=None,
)
scene['skin_base_file2@skin_base_2dT2'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    bitmap=scene['bitmapBuffer_0_gsRGB'],
    color=None,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    h=1.0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    tile=1,
    tile_u=None,
    tile_v=None,
    u=0.0,
    un_noise_phase=0.0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['skin_base_2dT2'],
    v=0.0,
    w=1.0,
)
scene['skin_base_file@skin_base_2dT'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    bitmap=scene['bitmapBuffer_1_gsRGB'],
    color=None,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    h=1.0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    tile=1,
    tile_u=None,
    tile_v=None,
    u=0.0,
    un_noise_phase=0.0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['skin_base_2dT'],
    v=0.0,
    w=1.0,
)
scene['skin_base_gamma'].set(
    color=None,
    gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
    input=vray.color.Color(0.590000, 0.050000, 0.070000),
)
scene['skin_base_layeredT@_2'].set(
    alpha=None,
    blue=None,
    color_a=vray.color.Color(0.500000, 0.500000, 0.500000),
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=None,
    result_b=None,
    sum=None,
)
scene['skin_base_layeredT@texlayer_0'].set(
    alpha=None,
    blue=None,
    color_a=scene['skin_base_noise'],
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=0.019999999552965164,
    result_b=None,
    sum=None,
)
scene['skin_base_layeredT@texlayer_1'].set(
    alpha=None,
    blue=None,
    color_a=scene['skin_base_noise1'],
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=0.009999999776482582,
    result_b=None,
    sum=None,
)
scene['skin_base_layeredT@texlayer_2'].set(
    alpha=None,
    blue=None,
    color_a=scene['skin_base_layeredT@_2'],
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=1.0,
    result_b=None,
    sum=None,
)
scene['skin_base_layeredT@texlayered'].set(
    alpha=None,
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    blend_modes=[0, 1, 1],
    color=None,
    color_mult=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
    color_offset=vray.acolor.AColor(Color(0.000000, 0.000000, 0.000000), 0.000000),
    compatibility_with=0,
    invert=None,
    invert_alpha=None,
    nouvw_color=vray.acolor.AColor(Color(0.500000, 0.500000, 0.500000), 1.000000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    textures=[scene['skin_base_layeredT@texlayer_2'], scene['skin_base_layeredT@texlayer_1'], scene['skin_base_layeredT@texlayer_0']],
)
scene['skin_base_noise'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    amplitude=1.0,
    color=None,
    color1=vray.color.Color(0.000000, 0.000000, 0.000000),
    color1_tex=None,
    color1_tex_mult=1.0,
    color2=vray.color.Color(1.000000, 1.000000, 1.000000),
    color2_tex=None,
    color2_tex_mult=1.0,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    density=1.0,
    depth_max=3.0,
    dimensions=2,
    falloff=2.0,
    frequency=8.0,
    frequency_ratio=2.9787232875823975,
    h=1.0,
    implode=0.0,
    implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
    inflection=0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    noise_type=0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    num_waves=5.0,
    origin=vray.acolor.AColor(Color(0.000000, 0.000000, 0.000000), 1.000000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    randomness=1.0,
    ratio=1.0,
    scale=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
    size_rand=0.0,
    spottyness=0.10000000149011612,
    threshold=0.0,
    tile_u=None,
    tile_v=None,
    time=0.0,
    u=0.0,
    un_noise_phase=0.0,
    use_3d_mapping=0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['skin_base_2dT3'],
    v=0.0,
    w=1.0,
    wrap=None,
)
scene['skin_base_noise1'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    amplitude=0.7801418304443359,
    color=None,
    color1=vray.color.Color(0.000000, 0.000000, 0.000000),
    color1_tex=None,
    color1_tex_mult=1.0,
    color2=vray.color.Color(1.000000, 1.000000, 1.000000),
    color2_tex=None,
    color2_tex_mult=1.0,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    density=1.0,
    depth_max=3.0,
    dimensions=2,
    falloff=2.0,
    frequency=4.255319118499756,
    frequency_ratio=2.340425491333008,
    h=1.0,
    implode=0.0,
    implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
    inflection=0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    noise_type=1,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    num_waves=5.0,
    origin=vray.acolor.AColor(Color(0.000000, 0.000000, 0.000000), 1.000000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    randomness=1.0,
    ratio=0.9432623982429504,
    scale=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
    size_rand=0.3120567500591278,
    spottyness=1.0,
    threshold=0.0,
    tile_u=None,
    tile_v=None,
    time=0.0,
    u=0.0,
    un_noise_phase=0.0,
    use_3d_mapping=0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['skin_base_2dT4'],
    v=0.0,
    w=1.0,
    wrap=None,
)
scene['skin_base_vrBl_Mtl@brdf'].set(
    additive_mode=1,
    brdfs=[scene['skin_base_vr_Mtl@bump'], scene['skin_base_vr_skin@bump']],
    channels=None,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=None,
    transparency_tex_mult=1.0,
    weights=[scene['skin_base_vrBl_Mtl@brdf_blend_amount_0_color'], scene['skin_base_vrBl_Mtl@brdf_base_blend_color']],
)
scene['skin_base_vrBl_Mtl@brdf_base_blend_color'].set(
    texture=vray.color.Color(1.000000, 1.000000, 1.000000),
    uvwgen=None,
)
scene['skin_base_vrBl_Mtl@brdf_blend_amount_0_color'].set(
    texture=vray.color.Color(1.000000, 1.000000, 1.000000),
    uvwgen=None,
)
scene['skin_base_vrBl_Mtl@mtl'].set(
    allow_negative_colors=1,
    brdf=scene['skin_base_vrBl_Mtl@brdf'],
    double_sided=1,
    filter=vray.color.Color(1.000000, 1.000000, 1.000000),
)
scene['skin_base_vr_Mtl@blinn'].set(
    affect_alpha=0,
    anisotropy=0.0,
    anisotropy_rotation=0.0,
    anisotropy_uvwgen=None,
    back_side=0,
    color=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_tex=None,
    color_tex_mult=1.0,
    cutoff=0.0010000000474974513,
    fix_dark_edges=1,
    glossyAsGI=1,
    gtr_gamma=2.0,
    gtr_oldGamma=0,
    hilightGlossiness=0.800000011920929,
    hilightGlossiness_tex=0.6000000238418579,
    hilightGlossiness_tex_mult=1.0,
    imap_color_thresh=0.25,
    imap_max_rate=1,
    imap_min_rate=-1,
    imap_norm_thresh=0.4000000059604645,
    imap_samples=20,
    interpolation_on=0,
    reflect_dim_distance=100.0,
    reflect_dim_distance_falloff=0.0,
    reflect_dim_distance_on=0,
    reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    reflectionGlossiness=0.800000011920929,
    reflectionGlossiness_tex=0.6000000238418579,
    reflectionGlossiness_tex_mult=1.0,
    soften_edge=0.0,
    subdivs=150,
    trace_depth=3,
    trace_reflections=1,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=scene['skin_base_vr_Mtl@fresnel'],
    transparency_tex_mult=1.0,
)
scene['skin_base_vr_Mtl@brdflayered'].set(
    additive_mode=None,
    brdfs=[scene['skin_base_vr_Mtl@blinn'], scene['skin_base_vr_Mtl@diffuse']],
    channels=None,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=None,
    transparency_tex_mult=1.0,
    weights=None,
)
scene['skin_base_vr_Mtl@bump'].set(
    additional_bump=None,
    base_brdf=scene['skin_base_vr_Mtl@brdflayered'],
    bump_delta_scale=1.0,
    bump_map_mult=1.0,
    bump_shadows=0,
    bump_tex=None,
    bump_tex_color=scene['skin_base_layeredT@texlayered'],
    bump_tex_float=None,
    bump_tex_mult=1.0,
    bump_tex_mult_tex=0.3499999940395355,
    compute_bump_for_shadows=0,
    map_type=0,
    maya_compatible=1,
    normal_map_mult=1.0,
    normal_uvwgen=None,
)
scene['skin_base_vr_Mtl@diffuse'].set(
    color=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_tex_alpha_as_transparency=None,
    color_tex_mult=1.0,
    roughness=0.0,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex_mult=1.0,
    use_irradiance_map=1,
)
scene['skin_base_vr_Mtl@fresnel'].set(
    black_color=scene['skin_base_vr_Mtl@fresnel_black_color@tex_with_amount']['difference'],
    fresnel_ior=1.3329999446868896,
    fresnel_ior_tex=None,
    refract_ior=1.3329999446868896,
    refract_ior_tex=None,
    white_color=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
)
scene['skin_base_vr_Mtl@fresnel_black_color@tex_with_amount'].set(
    alpha=None,
    blue=None,
    color_a=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
    color_b=scene['skin_base_file2@skin_base_2dT2'],
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=0.19859999418258667,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=1.0,
    result_b=None,
    sum=None,
)
scene['skin_base_vr_skin'].set(
    channels=None,
    deep_amount=0.4000000059604645,
    deep_color=scene['skin_base_gamma']['color'],
    deep_radius=2.0,
    diffuse_amount=scene['skin_base_file1@skin_base_2dT1@color']['red'],
    diffuse_color=scene['skin_base_file@skin_base_2dT'],
    geom_auto_density=0,
    geom_background_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    geom_max_distance=0.10000000149011612,
    geom_preview_samples=0,
    geom_samples_color=vray.color.Color(1.000000, 1.000000, 1.000000),
    geom_samples_per_unit_area=16.0,
    geom_surface_offset=0.0010000000474974513,
    max_reflection_amount=1.0,
    max_sss_amount=1.0,
    medium_amount=1.0,
    medium_color=scene['skin_base_file@skin_base_2dT'],
    medium_radius=0.5,
    multiple_scattering=2,
    opacity=vray.color.Color(1.000000, 1.000000, 1.000000),
    option_reflections_cutoff=0.0010000000474974513,
    option_reflections_maxDepth=5,
    option_reflections_trace=0,
    prepass_id=0,
    prepass_interpolation_accuracy=1.0,
    prepass_rate=-1,
    primary_reflection_amount=0.0,
    primary_reflection_fresnel=1,
    primary_reflection_fresnel_ior=1.3300000429153442,
    primary_reflection_glossiness=0.6000000238418579,
    primary_reflection_subdivs=8,
    primary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    raytraced_scatter_textures=1,
    raytraced_subdivs=20,
    scale=1.0,
    scatter_gi=0,
    secondary_reflection_amount=0.0,
    secondary_reflection_fresnel=1,
    secondary_reflection_fresnel_ior=1.3300000429153442,
    secondary_reflection_glossiness=0.800000011920929,
    secondary_reflection_subdivs=8,
    secondary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    shallow_amount=1.0,
    shallow_color=scene['skin_base_file@skin_base_2dT'],
    shallow_radius=0.10000000149011612,
)
scene['skin_base_vr_skin@bump'].set(
    additional_bump=None,
    base_brdf=scene['skin_base_vr_skin'],
    bump_delta_scale=1.0,
    bump_map_mult=1.0,
    bump_shadows=0,
    bump_tex=None,
    bump_tex_color=scene['skin_base_file2@skin_base_2dT2'],
    bump_tex_float=None,
    bump_tex_mult=1.0,
    bump_tex_mult_tex=0.3499999940395355,
    compute_bump_for_shadows=1,
    map_type=0,
    maya_compatible=1,
    normal_map_mult=1.0,
    normal_uvwgen=None,
)
'''

from vrak.entities.value_types import Color, AColor                    #@UnusedImport for convenient import in modules using this one
from vrak.entities._base_entities import VRAKEntity, Shader, Param     #@UnusedImport for convenient import in modules using this one
from vrak.entities.vrak_entities.factory import VRAKShadNetFactory                    #@UnusedImport for convenient import in modules using this one

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput #@UnusedImport for convenient import in modules using this one
from vrak.entities.vrak_entities.shadnet._sn_entity import SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.color import SN_Color

from vrak.entities.value_types import Transform, Matrix, Vector

def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent

class Skin_Base(Shader):

    #--- Declaring Params

    # sss_amount = Param(1)
    sss_subdivs = Param(20)
    bump_mult = Param(0.35)
    medium_radius = Param(0.5)
    shallow_radius = Param(0.1)
    sss_scale = Param(1)
    reflection_subdivs = Param(150)
    # reflection_glossiness = Param(0.6)
    reflection_ior = Param(1.333)
    reflection_amount = Param(1)
    raytraced_scatter_textures=Param(True)
    deep_radius = Param(2.0)
    normal_type = Param(1)
    normal_amount = Param(1)

    #--- Sub entities fonctions

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    #--- Creating sub entities

    @Shader.exec_name
    def create_diffuse_color(self, exec_context):
        self.create_sub_ent(exec_context, 'diffuse_color', 'SN_Color')

    @Shader.exec_name
    def create_diffuse_amount(self, exec_context):
        self.create_sub_ent(exec_context, 'diffuse_amount', 'SN_Color')

    @Shader.exec_name
    def create_medium_color(self, exec_context):
        self.create_sub_ent(exec_context, 'medium_color', 'SN_Color')

    @Shader.exec_name
    def create_shallow_color(self, exec_context):
        self.create_sub_ent(exec_context, 'shallow_color', 'SN_Color')

    @Shader.exec_name
    def create_deep_color(self, exec_context):
        self.create_sub_ent(exec_context, 'deep_color', 'SN_Color')

    @Shader.exec_name
    def create_specular_color(self, exec_context):
        self.create_sub_ent(exec_context, 'specular_color', 'SN_Color')

    @Shader.exec_name
    def create_specular_glossiness(self, exec_context):
        self.create_sub_ent(exec_context, 'specular_glossiness', 'SN_Color')

    @Shader.exec_name
    def create_sss_amount(self, exec_context):
        self.create_sub_ent(exec_context, 'sss_amount', 'SN_Color')

    @Shader.exec_name
    def create_bump(self, exec_context):
        self.create_sub_ent(exec_context, 'bump', 'SN_BitmapTex')

    @Shader.exec_name
    def create_normal(self, exec_context):
        self.create_sub_ent(exec_context, 'normal', 'SN_BitmapTex')

    @Shader.exec_name
    def create_All(self, exec_context):
        self.create_sub_ent(exec_context, 'diffuse_color', 'SN_Color')
        self.create_sub_ent(exec_context, 'diffuse_amount', 'SN_Color')
        self.create_sub_ent(exec_context, 'medium_color', 'SN_Color')
        self.create_sub_ent(exec_context, 'shallow_color', 'SN_Color')
        self.create_sub_ent(exec_context, 'deep_color', 'SN_Color')
        self.create_sub_ent(exec_context, 'specular_color', 'SN_Color')
        self.create_sub_ent(exec_context, 'specular_glossiness', 'SN_Color')
        self.create_sub_ent(exec_context, 'sss_amount', 'SN_Color')

    #--- Core

    def pre_cook(self, exec_context):
        self._vrscene = None
        self._material = None
        self._texture = None

    def _build_scene(self, scene):

        #--- Preparing sub entites variables

        diffuse_color_ent = self.get_sub_entity(scene.cook_context, 'diffuse_color')

        diffuse_color = None
        if diffuse_color_ent is None:
            diffuse_color = SN_Color.create_plugin(scene, self.eid+'/Default_diffuse_color', scene.vray.color.Color(0.77, 0.60, 0.54))
        else:
            diffuse_color = diffuse_color_ent.get_plugin(scene)

        diffuse_amount_ent = self.get_sub_entity(scene.cook_context, 'diffuse_amount')
        diffuse_amount = None
        if diffuse_amount_ent is None:
            diffuse_amount = SN_Color.create_plugin(scene, self.eid+'/Default_diffuse_amount', scene.vray.color.Color(0.0, 0.0, 0.0))
        else:
            diffuse_amount = diffuse_amount_ent.get_plugin(scene)

        medium_color_ent = self.get_sub_entity(scene.cook_context, 'medium_color')
        medium_color = None
        if medium_color_ent is None:
            medium_color = SN_Color.create_plugin(scene, self.eid+'/Default_medium_color', scene.vray.color.Color(0.68, 0.40, 0.13))
        else:
            medium_color = medium_color_ent.get_plugin(scene)

        shallow_color_ent = self.get_sub_entity(scene.cook_context, 'shallow_color')
        shallow_color = None
        if shallow_color_ent is None:
            shallow_color = SN_Color.create_plugin(scene, self.eid+'/Default_shallow_color', scene.vray.color.Color(0.77, 0.60, 0.54))
        else:
            shallow_color = shallow_color_ent.get_plugin(scene)

        deep_color_ent = self.get_sub_entity(scene.cook_context, 'deep_color')
        deep_color = None
        if deep_color_ent is None:
            deep_color = SN_Color.create_plugin(scene, self.eid+'/Default_deep_color', scene.vray.color.Color(0.7, 0.038, 0.0))
        else:
            deep_color = deep_color_ent.get_plugin(scene)

        specular_color_ent = self.get_sub_entity(scene.cook_context, 'specular_color')
        specular_color = None
        if specular_color_ent is None:
            specular_color = SN_Color.create_plugin(scene, self.eid+'/Default_specular_color', scene.vray.color.Color(0.8, 0.8, 0.8))
        else:
            specular_color = specular_color_ent.get_plugin(scene)

        specular_glossiness_ent = self.get_sub_entity(scene.cook_context, 'specular_glossiness')
        specular_glossiness = None
        if specular_glossiness_ent is None:
            specular_glossiness = SN_Color.create_plugin(scene, self.eid+'/Default_specular_glossiness', scene.vray.color.Color(0.6, 0.6, 0.6))
        else:
            specular_glossiness = specular_glossiness_ent.get_plugin(scene)

        sss_amount_ent = self.get_sub_entity(scene.cook_context, 'sss_amount')
        sss_amount = None
        if sss_amount_ent is None:
            sss_amount = SN_Color.create_plugin(scene, self.eid+'/Default_sss_amount', scene.vray.color.Color(1, 1, 1))
        else:
            sss_amount = sss_amount_ent.get_plugin(scene)

        vray = scene.vray

        #--- Converting Material to python script
        #--- Declaration

        VRSceneObject(scene, 'TexInvert', 'TexInvert_spec')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_2dT')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_2dT1')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@_2')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_1')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_2')
        VRSceneObject(scene, 'TexLayered', 'skin_layeredT@texlayered')
        VRSceneObject(scene, 'TexNoiseMaya', 'skin_noise')
        VRSceneObject(scene, 'TexNoiseMaya', 'skin_noise1')
        VRSceneObject(scene, 'BRDFLayered', 'skin_vrBl_Mtl@brdf')
        VRSceneObject(scene, 'TexAColor', 'skin_vrBl_Mtl@brdf_base_blend_color')
        VRSceneObject(scene, 'TexAColor', 'skin_vrBl_Mtl@brdf_blend_amount_0_color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'skin_vrBl_Mtl@mtl')
        VRSceneObject(scene, 'BRDFGGX', 'skin_vr_Mtl@blinn')
        VRSceneObject(scene, 'BRDFLayered', 'skin_vr_Mtl@brdflayered')
        VRSceneObject(scene, 'BRDFBump', 'skin_vr_Mtl@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'skin_vr_Mtl@diffuse')
        VRSceneObject(scene, 'TexFresnel', 'skin_vr_Mtl@fresnel')
        VRSceneObject(scene, 'BRDFBump', 'skin_vr_fSSS@bump')
        VRSceneObject(scene, 'BRDFSkinComplex', 'SkinMtl')

        VRSceneObject(scene, 'TexInvert', 'reverse1')
        VRSceneObject(scene, 'TexAColorOp', 'reverse1_color@color')

        VRSceneObject(scene, 'TexAColorOp', 'sss_to_color')
        VRSceneObject(scene, 'TexAColorOp', 'sss_amount_to_color')
        VRSceneObject(scene, 'TexAColorOp', 'sss_amount_to_float')

        VRSceneObject(scene, 'BRDFBump', 'normal_brdf')

        # --- Configuration

        normal_ent = self.get_sub_entity(scene.cook_context, 'normal')
        normal = None
        if normal_ent is None:
            # normal = scene['normal_file']
            normal = None
        else:
            normal = normal_ent.get_plugin(scene)

        defaultUVWGen = VRSceneObject(scene, 'UVWGenChannel', self.eid+'UVWGenChannel')
        defaultUVWGen.set(
            coverage=Vector(1.000000, 1.000000, 1.000000),
            crop_u=0,
            crop_v=0,
            crop_w=0,
            duvw_scale=1.0,
            nsamples=0,
            tex_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            use_double_sided_mode=None,
            uvw_channel=0,
            uvw_coords=None,
            uvw_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvw_transform_tex=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvwgen=None,
            wrap_mode=0,
            wrap_u=0,
            wrap_v=0,
            wrap_w=0,
        )

        scene['normal_brdf'].set(
            additional_bump=None,
            base_brdf=scene['skin_vrBl_Mtl@brdf'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=normal,
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=self.normal_amount,
            compute_bump_for_shadows=1,
            map_type=self.normal_type,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=defaultUVWGen,
        )

        tex_with_amount = VRSceneObject(scene, 'TexAColorOp', self.eid+'_tex_with_amount')
        tex_with_amount.set(
            alpha=None,
            blue=None,
            color_a=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_b=specular_color,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=self.reflection_amount,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['skin_2dT'].set(
            coverage_u=1.0,
            coverage_u_tex=1.0,
            coverage_v=1.0,
            coverage_v_tex=1.0,
            mirror_u=0,
            mirror_v=0,
            noise_u=0.0,
            noise_u_tex=0.0,
            noise_v=0.0,
            noise_v_tex=0.0,
            nsamples=1,
            offset_u=0.0,
            offset_u_tex=0.0,
            offset_v=0.0,
            offset_v_tex=0.0,
            repeat_u=200.0,
            repeat_u_tex=200.0,
            repeat_v=200.0,
            repeat_v_tex=200.0,
            rotate_frame=0.0,
            rotate_frame_tex=0.0,
            rotate_uv=0.0,
            rotate_uv_tex=0.0,
            stagger=0,
            translate_frame_u=0.0,
            translate_frame_u_tex=0.0,
            translate_frame_v=0.0,
            translate_frame_v_tex=0.0,
            uv_set_name='',
            uvw_channel=0,
            uvw_channel_tex=None,
            uvwgen=None,
            wrap_u=1,
            wrap_v=1,
        )
        scene['skin_2dT1'].set(
            coverage_u=1.0,
            coverage_u_tex=1.0,
            coverage_v=1.0,
            coverage_v_tex=1.0,
            mirror_u=0,
            mirror_v=0,
            noise_u=0.0,
            noise_u_tex=0.0,
            noise_v=0.0,
            noise_v_tex=0.0,
            nsamples=1,
            offset_u=0.0,
            offset_u_tex=0.0,
            offset_v=0.0,
            offset_v_tex=0.0,
            repeat_u=20.0,
            repeat_u_tex=20.0,
            repeat_v=20.0,
            repeat_v_tex=20.0,
            rotate_frame=0.0,
            rotate_frame_tex=0.0,
            rotate_uv=0.0,
            rotate_uv_tex=0.0,
            stagger=0,
            translate_frame_u=0.0,
            translate_frame_u_tex=0.0,
            translate_frame_v=0.0,
            translate_frame_v_tex=0.0,
            uv_set_name='',
            uvw_channel=0,
            uvw_channel_tex=None,
            uvwgen=None,
            wrap_u=1,
            wrap_v=1,
        )
        scene['skin_layeredT@_2'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(0.500000, 0.500000, 0.500000),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_noise'],
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=0.019999999552965164,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_noise1'],
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=0.009999999776482582,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayer_2'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_layeredT@_2'],
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayered'].set(
            alpha=None,
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 1, 1],
            color=None,
            color_mult=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_offset=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 0.000000),
            compatibility_with=0,
            invert=None,
            invert_alpha=None,
            nouvw_color=vray.acolor.AColor(vray.color.Color(0.500000, 0.500000, 0.500000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            textures=[scene['skin_layeredT@texlayer_2'], scene['skin_layeredT@texlayer_1'], scene['skin_layeredT@texlayer_0']],
        )
        scene['skin_noise'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude=1.0,
            color=None,
            color1=vray.color.Color(0.000000, 0.000000, 0.000000),
            color1_tex=None,
            color1_tex_mult=1.0,
            color2=vray.color.Color(1.000000, 1.000000, 1.000000),
            color2_tex=None,
            color2_tex_mult=1.0,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            compatibility_with=1,
            density=1.0,
            depth_max=3.0,
            dimensions=2,
            falloff=2.0,
            frequency=8.0,
            frequency_ratio=2.9787232875823975,
            h=1.0,
            implode=0.0,
            implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
            inflection=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_type=0,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            num_waves=5.0,
            origin=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            randomness=1.0,
            ratio=1.0,
            scale=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            size_rand=0.0,
            spottyness=0.10000000149011612,
            threshold=0.0,
            tile_u=None,
            tile_v=None,
            time=0.0,
            u=0.0,
            un_noise_phase=0.0,
            use_3d_mapping=0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['skin_2dT'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['skin_noise1'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude=0.7801418304443359,
            color=None,
            color1=vray.color.Color(0.000000, 0.000000, 0.000000),
            color1_tex=None,
            color1_tex_mult=1.0,
            color2=vray.color.Color(1.000000, 1.000000, 1.000000),
            color2_tex=None,
            color2_tex_mult=1.0,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            compatibility_with=1,
            density=1.0,
            depth_max=3.0,
            dimensions=2,
            falloff=2.0,
            frequency=4.255319118499756,
            frequency_ratio=2.340425491333008,
            h=1.0,
            implode=0.0,
            implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
            inflection=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_type=1,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            num_waves=5.0,
            origin=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            randomness=1.0,
            ratio=0.9432623982429504,
            scale=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            size_rand=0.3120567500591278,
            spottyness=1.0,
            threshold=0.0,
            tile_u=None,
            tile_v=None,
            time=0.0,
            u=0.0,
            un_noise_phase=0.0,
            use_3d_mapping=0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['skin_2dT1'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['skin_vrBl_Mtl@brdf'].set(
            additive_mode=1,
            brdfs=[scene['skin_vr_Mtl@bump'], scene['skin_vr_fSSS@bump']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=[scene['skin_vrBl_Mtl@brdf_blend_amount_0_color'], scene['skin_vrBl_Mtl@brdf_base_blend_color']],
        )
        scene['skin_vrBl_Mtl@brdf_base_blend_color'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['skin_vrBl_Mtl@brdf_blend_amount_0_color'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )

        if normal is None:
            brdf = scene['skin_vrBl_Mtl@brdf']
        if normal:
            brdf = scene['normal_brdf']

        scene['skin_vrBl_Mtl@mtl'].set(
            allow_negative_colors=1,
            brdf=brdf,
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        specular_glossiness_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'_specular_glossiness_color')
        specular_glossiness_color.set(
            alpha=None,
            blue=None,
            color_a=specular_glossiness,
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['skin_vr_Mtl@blinn'].set(
            affect_alpha=0,
            anisotropy=0.0,
            anisotropy_rotation=0.0,
            anisotropy_uvwgen=None,
            back_side=0,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=None,
            cutoff=0.0010000000474974513,
            fix_dark_edges=1,
            glossyAsGI=1,
            gtr_gamma=2.0,
            gtr_oldGamma=0,
            hilightGlossiness=0.800000011920929,
            hilightGlossiness_tex=specular_glossiness_color['red'],
            hilightGlossiness_tex_mult=1.0,
            imap_color_thresh=0.25,
            imap_max_rate=1,
            imap_min_rate=-1,
            imap_norm_thresh=0.4000000059604645,
            imap_samples=20,
            interpolation_on=0,
            reflect_dim_distance=100.0,
            reflect_dim_distance_falloff=0.0,
            reflect_dim_distance_on=0,
            reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            reflectionGlossiness=0.800000011920929,
            reflectionGlossiness_tex=specular_glossiness_color['red'],
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=self.reflection_subdivs,
            trace_depth=3,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['skin_vr_Mtl@fresnel'],
            transparency_tex_mult=1.0,
        )
        scene['skin_vr_Mtl@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['skin_vr_Mtl@blinn'], scene['skin_vr_Mtl@diffuse']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )

        bump_ent = self.get_sub_entity(scene.cook_context, 'bump')
        bump = None
        if bump_ent is None:
            bump = scene['skin_layeredT@texlayered']
        else:
            bump = bump_ent.get_plugin(scene)

        scene['skin_vr_Mtl@bump'].set(
            additional_bump=None,
            base_brdf=scene['skin_vr_Mtl@brdflayered'],
            bump_delta_scale=1.0,
            bump_map_mult=self.bump_mult,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=bump,
            bump_tex_float=None,
            bump_tex_mult=self.bump_mult,
            bump_tex_mult_tex=self.bump_mult,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=self.bump_mult,
            normal_uvwgen=None,
        )
        scene['skin_vr_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )

        invert = VRSceneObject(scene, 'TexInvert', 'TexInvert')
        invert.set(
            color=None,
            invert_alpha=None,
            texture=tex_with_amount,
        )

        scene['skin_vr_Mtl@fresnel'].set(
            black_color=tex_with_amount['difference'],
            fresnel_ior=self.reflection_ior,
            fresnel_ior_tex=None,
            refract_ior=self.reflection_ior,
            refract_ior_tex=None,
            white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )
        scene['skin_vr_fSSS@bump'].set(
            additional_bump=None,
            base_brdf=scene['SkinMtl'],
            bump_delta_scale=1.0,
            bump_map_mult=self.bump_mult,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=bump,
            bump_tex_float=None,
            bump_tex_mult=self.bump_mult,
            bump_tex_mult_tex=self.bump_mult,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=self.bump_mult,
            normal_uvwgen=None,
        )
        scene['sss_to_color'].set(
            alpha=None,
            blue=None,
            color_a=diffuse_amount,
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )

        scene['sss_amount_to_color'].set(
            alpha=None,
            blue=None,
            color_a=sss_amount,
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['SkinMtl'].set(
            channels=None,
            deep_amount=0.4000000059604645,
            deep_color=deep_color,
            deep_radius=self.deep_radius,
            diffuse_amount=scene['sss_to_color']['red'],
            diffuse_color=diffuse_color,
            geom_auto_density=0,
            geom_background_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            geom_max_distance=0.10000000149011612,
            geom_preview_samples=0,
            geom_samples_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            geom_samples_per_unit_area=16.0,
            geom_surface_offset=0.0010000000474974513,
            max_reflection_amount=0.0,
            max_sss_amount=scene['sss_amount_to_color']['red'],
            medium_amount=1.0,
            medium_color=medium_color,
            medium_radius=self.medium_radius,
            multiple_scattering=2,
            opacity=vray.color.Color(1.000000, 1.000000, 1.000000),
            option_reflections_cutoff=0.0010000000474974513,
            option_reflections_maxDepth=5,
            option_reflections_trace=0,
            prepass_id=0,
            prepass_interpolation_accuracy=1.0,
            prepass_rate=-1,
            primary_reflection_amount=0.0,
            primary_reflection_fresnel=1,
            primary_reflection_fresnel_ior=1.3300000429153442,
            primary_reflection_glossiness=0.6000000238418579,
            primary_reflection_subdivs=8,
            primary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            raytraced_scatter_textures=self.raytraced_scatter_textures,
            raytraced_subdivs=self.sss_subdivs,
            scale=self.sss_scale,
            scatter_gi=0,
            secondary_reflection_amount=0.0,
            secondary_reflection_fresnel=1,
            secondary_reflection_fresnel_ior=1.3300000429153442,
            secondary_reflection_glossiness=0.800000011920929,
            secondary_reflection_subdivs=8,
            secondary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            shallow_amount=1.0,
            shallow_color=shallow_color,
            shallow_radius=self.shallow_radius,
        )


        self._material = scene['skin_vrBl_Mtl@mtl']
        self._texture = scene['SkinMtl']
        return scene
    
    def _init_vrscene(self, cook_context):
        vray = cook_context.get_vray()

        with cook_context.log_section('Create ShadNet Scene %r', self.eid):

            self._vrscene = VRScene()
            self._vrscene.vray = vray
            self._vrscene.cook_context = cook_context

            try:
                self._build_scene(self._vrscene)
            except:
                import traceback
                print traceback.print_exc()
                raise
            
    def get_material_plugin(self, cook_context):
        if self._material is None:
            self._init_vrscene(cook_context)
        if self._material is None:
            raise Exception('SN Material %r did not build its material plugin'%(self.eid,))

        return self._material.plugin(self.eid.replace('/', '__'), cook_context.get_vray())

    def get_texture_plugin(self, cook_context):
        if self._texture is None:
            self._init_vrscene(cook_context)
        if self._texture is None:
            raise Exception('SN Material %r did not build its texture plugin'%(self.eid,))

        return self._texture.plugin(self.eid.replace('/', '__'), cook_context.get_vray())