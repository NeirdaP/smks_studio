from vrak.entities.vrak_entities.shadnet._sn_entity import VRAKShadNetFactory, SN_BaseEntity, Param, VRSceneObject
from vrak.entities._base_entities import ChoiceParam


@VRAKShadNetFactory.register
class Nodal_Uv(SN_BaseEntity):

    repeat_u = Param(1.0)
    repeat_v = Param(1.0)
    rotate_uv = Param(0.0)
    translate_frame_u = Param(0)
    translate_frame_v = Param(0)

    coverage_u = Param(1.0)
    coverage_v = Param(1.0)
    mirror_u = Param(0)
    mirror_v = Param(0)
    noise_u = Param(0)
    noise_v = Param(0)
    offset_u = Param(0)
    offset_v = Param(0)
    rotate_frame = Param(0)
    stagger = Param(0)
    wrap_u = Param(1.0)
    wrap_v = Param(1.0)

    @classmethod
    def create_plugin(cls, scene, namespace,
                      repeat_u,
                      repeat_v,
                      rotate_uv,
                      translate_frame_u,
                      translate_frame_v,
                      coverage_u,
                      coverage_v,
                      mirror_u,
                      mirror_v,
                      noise_u,
                      noise_v,
                      offset_u,
                      offset_v,
                      rotate_frame,
                      stagger,
                      wrap_u,
                      wrap_v,
                      ):

        rotate_uv = float(rotate_uv)*3.1416/180

        uvwgen = VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'Nodal_uvwgen_' + namespace)
        uvwgen.set(
            coverage_u=1.0,
            coverage_u_tex=coverage_u,
            coverage_v=1.0,
            coverage_v_tex=coverage_v,
            mirror_u=mirror_u,
            mirror_v=mirror_v,
            noise_u=0.0,
            noise_u_tex=noise_u,
            noise_v=0.0,
            noise_v_tex=noise_v,
            nsamples=1,
            offset_u=0.0,
            offset_u_tex=offset_u,
            offset_v=0.0,
            offset_v_tex=offset_v,
            repeat_u=1.0,
            repeat_u_tex=repeat_u,
            repeat_v=1.0,
            repeat_v_tex=repeat_v,
            rotate_frame=0.0,
            rotate_frame_tex=rotate_frame,
            rotate_uv=0.0,
            rotate_uv_tex=rotate_uv,
            stagger=stagger,
            translate_frame_u=0.0,
            translate_frame_u_tex=translate_frame_u,
            translate_frame_v=0.0,
            translate_frame_v_tex=translate_frame_v,
            uv_set_name='',
            uvw_channel=0,
            uvw_channel_tex=None,
            uvwgen=None,
            wrap_u=wrap_u,
            wrap_v=wrap_v,
        )

        return uvwgen

    def get_plugin(self, scene):

        repeat_u = self.repeat_u
        repeat_v = self.repeat_v
        rotate_uv = self.rotate_uv
        translate_frame_u = self.translate_frame_u
        translate_frame_v = self.translate_frame_v
        coverage_u = self.coverage_u
        coverage_v = self.coverage_v
        mirror_u = self.mirror_u
        mirror_v = self.mirror_v
        noise_u = self.noise_u
        noise_v = self.noise_v
        offset_u = self.offset_u
        offset_v = self.offset_v
        rotate_frame = self.rotate_frame
        stagger = self.stagger
        wrap_u = self.wrap_u
        wrap_v = self.wrap_v

        return self.create_plugin(scene, self.eid,
                                    repeat_u,
                                    repeat_v,
                                    rotate_uv,
                                    translate_frame_u,
                                    translate_frame_v,
                                    coverage_u,
                                    coverage_v,
                                    mirror_u,
                                    mirror_v,
                                    noise_u,
                                    noise_v,
                                    offset_u,
                                    offset_v,
                                    rotate_frame,
                                    stagger,
                                    wrap_u,
                                    wrap_v,
                                  )

