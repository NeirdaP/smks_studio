from vrak.entities._base_entities import UtilWithTargets, Param


class Light_Tweak(UtilWithTargets):

    TYPE_PATTERN = "*Light*"

    targets = Param()

    enabled = Param()
    color = Param()
    shadows = Param()
    affectDiffuse = Param()
    affectSpecular = Param()
    intensity = Param()
    subdivs = Param()
    invisible = Param()

    def apply_params(self, light, cook_context):
        cook_context.debug_log('Applying light tweaks on node %s' % light.name())
        for param_name, param_value in self.get_params().iteritems():
            if param_value is not None:
                try:
                    param_value = param_value.to_vray()
                except AttributeError:
                    pass
                try:
                    light.set(param_name, param_value)
                except Exception:
                    cook_context.debug_log("The param %r does not exist for %r", param_name, light.name())

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.debug_log('No shape set. Aborting...')
            return

        nodes = self.get_nodes_from_pattern(cook_context, targets, self.TYPE_PATTERN)

        if nodes:
            for node in nodes:
                self.apply_params(node, cook_context)
        else:
            cook_context.debug_log('No targets found...')


class Maya_Light_Direct_Tweak(Light_Tweak):

    TYPE_PATTERN = "MayaLightDirect"

    targets = Param()

    color_tex = Param()
    intensity_tex = Param()
    shadows = Param()
    shadowRadius = Param()
    shadowSubdivs = Param()
    enabled = Param()
    affectDiffuse = Param()
    affectSpecular = Param()


class Light_Rectangle_Tweak(Light_Tweak):

    TYPE_PATTERN = "LightRectangle"

    targets = Param()

    enabled = Param()
    color = Param()
    shadows = Param()
    affectDiffuse = Param()
    affectSpecular = Param()
    intensity = Param()
    subdivs = Param()
    storeWithIrradianceMap = Param()
    invisible = Param()
    affectReflections = Param()
    lightPortal = Param()


class Sun_Light_Tweak(Light_Tweak):

    TYPE_PATTERN = "SunLight"

    targets = Param()

    intensity_multiplier = Param()
    size_multiplier = Param()
    invisible = Param()
    shadows = Param()
    shadow_subdivs = Param()
    enabled = Param()
    affectDiffuse = Param()
    affectSpecular = Param()


class Light_Sphere_Tweak(Light_Tweak):

    TYPE_PATTERN = "LightSphere"

    targets = Param()

    enabled = Param()
    color = Param()
    shadows = Param()
    affectDiffuse = Param()
    affectSpecular = Param()
    intensity = Param()
    subdivs = Param()
    storeWithIrradianceMap = Param()
    invisible = Param()
    affectReflections = Param()
    lightPortal = Param()
