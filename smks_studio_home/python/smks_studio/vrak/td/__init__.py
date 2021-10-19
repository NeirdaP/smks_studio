from . import shaders
from . import utils
from . import shadnet
from . import lights
from . import tweaks


def install_shaders_factory(factory):
    factory.register(shaders.metal.MetalShader)
    factory.register(shaders.skin.SkinShader)
    factory.register(shaders.hair.HairShader)
    factory.register(shaders.hair2.Hair2Shader)
    factory.register(shaders.cloth_fur.ClothFurShader)
    factory.register(shaders.fur.FurShader)
    factory.register(shaders.lashes.LashesShader)
    factory.register(shaders.cornea.CorneaShader)
    factory.register(shaders.eyeball.EyeballShader)
    factory.register(shaders.iris.IrisShader)
    factory.register(shaders.chrome.ChromeShader)
    factory.register(shaders.teeth.TeethShader)
    factory.register(shaders.tongue.TongueShader)
    factory.register(shaders.velvet.VelvetShader)
    factory.register(shaders.eyeball_map.EyeballMapShader)
    factory.register(shaders.surface_shader_tex.SurfaceTexShader)


def install_shadnet_factory(factory):
    factory.register(shadnet.standard_base.Standard_Base)
    factory.register(shadnet.particles_base.Particles_Base)
    factory.register(shadnet.hair_base.Hair_Base)
    factory.register(shadnet.skin_base.Skin_Base)
    factory.register(shadnet.blend_base.Blend_Base)
    factory.register(shadnet.layer_tex.SN_LayerTex)

    factory.register(shadnet.nodes.nodal_standard.Nodal_Standard)
    factory.register(shadnet.nodes.nodal_bitmap.Nodal_Bitmap)
    factory.register(shadnet.nodes.nodal_colorcorrect.Nodal_ColorCorrect)
    factory.register(shadnet.nodes.nodal_triplanar.Nodal_Triplanar)
    factory.register(shadnet.nodes.nodal_uv.Nodal_Uv)


def install_bds_shadnet_factory(factory):
    factory.register(shadnet.bds.base.Cloth)
    factory.register(shadnet.bds.base.Base)
    factory.register(shadnet.bds.base.Brows)
    factory.register(shadnet.bds.base.Grass)
    factory.register(shadnet.bds.base.Wood)
    factory.register(shadnet.bds.base.Plastic)
    factory.register(shadnet.bds.base.Metal)
    factory.register(shadnet.bds.base.Concrete)
    factory.register(shadnet.bds.base.Zip)
    factory.register(shadnet.bds.base.Silk)


def install_utils_factory(factory):
    factory.register(utils.partitions.ExportPartitions)
    factory.register(utils.export_uvs.ExportUV)
    factory.register(utils.exporter.TD_Render)
    factory.register(utils.add_settings.SettingsRaycaster)
    factory.register(utils.add_settings.SettingsRegionsGenerator)
    factory.register(utils.add_settings.RenderChannelCryptomatte)
    factory.register(utils.add_settings.RenderChannelMtlID)
    factory.register(utils.add_TD_settings.RenderChannelAtmosphere)
    factory.register(utils.add_TD_settings.TD_RenderChannelLights)
    factory.register(utils.add_TD_settings.TD_SettingsLightCache)
    factory.register(utils.add_TD_settings.TD_SettingsOptions)
    factory.register(utils.add_vrscene.AddVRScene)
    factory.register(utils.delete_alllights.AllLightsDelete)
    factory.register(utils.grabber.Grabber)
    factory.register(utils.localize.Localize)
    factory.register(utils.maketx.MakeTx)
    factory.register(utils.object_select.ObjectSelect)
    factory.register(utils.proxy_shader_assign.ProxyShaderAssign)
    factory.register(utils.proxy_to_local.ProxyToLocal)
    factory.register(utils.set_matId.SetMatID)
    factory.register(utils.toon_outline.Toon_Outline)
    factory.register(utils.volume_fog.Volume_material)
    factory.register(utils.assign_from_vrscene.AssignVRSMaterial)
    factory.register(utils.assign_VRS_Partitions.AssignVRSPartitions)
    factory.register(utils.bitmap_stock.BitmapStock)
    factory.register(utils.delete_geo.Delete_Geo)
    factory.register(utils.delete_light.Delete_Light)
    factory.register(utils.delete_toon.Delete_Toon)
    factory.register(utils.delete_vrscene.VRsceneDelete)
    factory.register(utils.displacement.DisplacementMesh)
    factory.register(utils.gpucache_to_vrmesh.GPUCache_Translator)
    factory.register(utils.switch_gpucache.SwitchGPUCache)
    factory.register(utils.ignore_partitions.IgnorePartitions)
    factory.register(utils.multi_shader_assign.MultiShaderAssign)
    factory.register(utils.nodal_displacement.Nodal_DisplacementMesh)
    factory.register(utils.customAO.customAmbientOcclusion)


def install_tweak_factory(factory):
    factory.register(tweaks.force_raytrace.ForceRaytrace)
    factory.register(tweaks.subdiv_tweak.SubdivisionTweak)
    factory.register(tweaks.bitmap_tweak.BitmapTweak)
    factory.register(tweaks.camera_tweak.CameraTweak)
    factory.register(tweaks.curves_tweak.CurveDelete)
    factory.register(tweaks.lightmesh_tweak.LightMeshTweak)
    factory.register(tweaks.directory_tweak.DirectoryTweak)
    factory.register(tweaks.light_tweak.Light_Tweak)
    factory.register(tweaks.light_tweak.Light_Rectangle_Tweak)
    factory.register(tweaks.light_tweak.Maya_Light_Direct_Tweak)
    factory.register(tweaks.light_tweak.Sun_Light_Tweak)
    factory.register(tweaks.light_tweak.Light_Sphere_Tweak)
    factory.register(tweaks.netmarboule_switch.NetmarbouleSwitch)
    factory.register(tweaks.proxy_tweak.ProxyTweak)
    factory.register(tweaks.stickerface.StickerfaceSwitch)
    factory.register(tweaks.plugin_switch.PluginSwitch)
    factory.register(tweaks.masking_tweak.MaskingTweak)
    factory.register(tweaks.plugin_tweak.PluginTweak)
    factory.register(tweaks.relocalize_tweak.RelocalizeTweak)


def install_lights_factory(factory):
    factory.register(lights.procedural_vrsky.VRAKSky)
    factory.register(lights.domelight.DomeLight)
