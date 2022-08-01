var file_path = args[1];
var main_comp_name = args[2];
var comp_settings = {};
var inputs = [];
try {
    comp_settings = JSON.parse(args[3]);
} catch(e) {
    stderr.writeln("error when reading argument \n" + e.toString() + "\n" + args[3]);
    comp_settings = {};
}

try {
    inputs = JSON.parse(args[4].split("\\").join("\\\\"));
} catch(e) {
    stderr.writeln("error when reading argument \n" + e.toString() + "\n" + args[4]);
    inputs = [];
}

try {
    outputs = JSON.parse(args[5].split("\\").join("\\\\"));
} catch(e) {
    stderr.writeln("error when reading argument \n" + e.toString() + "\n" + args[5]);
    outputs = [];
}

/*** INIT ***/
new_project();
progress(5, "Init");
app.preferences.savePrefAsLong("Import Options Preference Section", "Import Options Default Sequence FPS",
                                (comp_settings['frame_rate'] || 25), PREFType.PREF_Type_MACHINE_INDEPENDENT);
app.project.timeDisplayType = TimeDisplayType.FRAMES;

if (comp_settings['color_space'] != undefined)
{
    color_space = comp_settings['color_space'];
    color_spaces = app.project.listColorProfiles();
    for(var i=0;i<color_spaces.length;i++)
        if (color_spaces[i].indexOf(color_space) >= 0)
            app.project.workingSpace = color_spaces[i];
    app.project.bitsPerChannel = 16;
}

src_folder = app.project.items.addFolder("SRC");
images_folder = app.project.items.addFolder("IMAGES");
images_folder.parentFolder = src_folder;
inputs_folder = app.project.items.addFolder("INPUTS");
inputs_folder.parentFolder = images_folder;
sounds_folder = app.project.items.addFolder("SOUNDS");
sounds_folder.parentFolder = src_folder;

compos_folder = app.project.items.addFolder("COMPOS");
works_folder = app.project.items.addFolder("WORKS");
works_folder.parentFolder = compos_folder;
out_folder = app.project.items.addFolder("OUT");
out_folder.parentFolder = compos_folder;

solids_folder = app.project.items.addFolder("SOLIDS");

progress(7, "Init Template");
comp_duration =  (comp_settings['duration']+1)/comp_settings['frame_rate'];
main_comp = app.project.items.addComp(main_comp_name+"_WORK", comp_settings['width'], comp_settings['height'], 1,
                                      comp_duration, comp_settings['frame_rate']);
main_comp.parentFolder = works_folder;
main_comp.displayStartTime = 1/comp_settings['frame_rate'];

render_duration = Math.floor((2 + comp_duration)*100)/100;
render_comp = app.project.items.addComp(main_comp_name + '-Render[' + comp_settings['width'] + 'x' + comp_settings['height'] + '_' +
                                        render_duration + 's]', comp_settings['width'], comp_settings['height'], 1,
                                        render_duration, comp_settings['frame_rate']);
render_comp.parentFolder = out_folder
frame_comp = app.project.items.addComp("SUPA_FRAME_N_BEEP", comp_settings['width'], comp_settings['height'], 1,
                                      render_duration, comp_settings['frame_rate']);
frame_comp.parentFolder = out_folder;


scaled = comp_settings['height']/1080.0;

/*** SUPABEEP ***/
background_layer = frame_comp.layers.addSolid([0.0,0.0,0.0], "Background", comp_settings['width'], comp_settings['height'], 1,
                                      comp_settings['duration']*2/comp_settings['frame_rate']);
background_layer.startTime = 0;
background = background_layer.source;
background.parentFolder = solids_folder;


use_beep = false
if (comp_settings['use_beep'] != undefined)
    use_beep = comp_settings['use_beep']

import_options = new ImportOptions(new File("L:/SONOBANK/Beep_50fr.mov"));
beep = project.importFile(import_options);
beep.parentFolder = sounds_folder;
layer = frame_comp.layers.add(beep);
layer.endTime = 2;
if (!use_beep)
    layer.enabled = false;


import_options = new ImportOptions(new File("L:/IMAGESBANK/_SUPA_LOGO/SUPAMONKS-PICTO_white.png"));
supa_logo = project.importFile(import_options);
supa_logo.parentFolder = images_folder;
layer = frame_comp.layers.add(supa_logo);
layer.endTime = 2;
var scale = 13 * scaled;
layer.property("Transform").property("Scale").setValue([scale, scale]);
layer.enabled = false;

progress(10, "Import images");
for(var i = 0; i < inputs.length; i++)
{
    name = inputs[i][0];
    path = inputs[i][1];
    start = inputs[i][2];
    end = inputs[i][3];
    position = inputs[i][4];

    progress(10.0 + 85.0 * i /inputs.length, "Import " + name);
    try{
        import_options = new ImportOptions(new File(path));
        if (end > start)
        {
            import_options.sequence = true;
            import_options.rangeStart = start;
            import_options.rangeEnd = end;
        }
        item = project.importFile(import_options);
        item.parentFolder = inputs_folder;
        path = String(path);
        parts = path.split(".")
        item.name = name + ".[" + start + "-" + end + "]." + parts[parts.length-1];
        layer = main_comp.layers.add(item);
        layer.startTime = position/comp_settings['frame_rate'];
    }
    catch(e) {
        stderr.writeln(e.toString());
    }
}

/*** TIMECODE FRAME ***/
if (use_beep)
    startTime = 2;
else
    startTime = 0;
timecode_layer = frame_comp.layers.addSolid([1.0,1.0,1.0], "Timecode", comp_settings['width'], comp_settings['height'], 1,
                                      comp_settings['duration']*2/comp_settings['frame_rate']);
timecode_layer.startTime = startTime;
timecode = timecode_layer.source;
timecode.parentFolder = solids_folder;


progress(90, "Create Comp")
effect = timecode_layer.property("Effects").addProperty("ADBE Timecode");
effect.name = "Frame display";
effect.property("Format d'affichage").setValue(2);
effect.property("Source temporelle").setValue(1);
effect.property("Corps des caractères").setValue(30*scaled);
effect.property("Position du texte").setValue([10*scaled, comp_settings['height']-45*scaled]);

effect = timecode_layer.property("Effects").addProperty("ADBE Timecode");
effect.name = "Timecode display";
effect.property("Format d'affichage").setValue(1);
effect.property("Source temporelle").setValue(3);
effect.property("Corps des caractères").setValue(30*scaled);
effect.property("Position du texte").setValue([comp_settings['width']-210*scaled, comp_settings['height']-45*scaled]);
timecode_layer.adjustmentLayer = true;

import_options = new ImportOptions(new File("L:/IMAGESBANK/_SUPA_LOGO/SUPAMONKS-STUDIO-LOGO-MONTAGE.png"));
supa_logo = project.importFile(import_options);
supa_logo.parentFolder = images_folder;
layer = frame_comp.layers.add(supa_logo);
layer.startTime = startTime;
layer.endTime = comp_settings['duration']/comp_settings['frame_rate'];
var scale = 20 * scaled;
layer.property("Transform").property("Scale").setValue([scale, scale]);
layer.property("Transform").property("Position").setValue([comp_settings['width']*0.5, comp_settings['height']-supa_logo.height*scale/200-2]);
layer.property("Effects").addProperty("Inverser");

layer = render_comp.layers.add(frame_comp);
layer = render_comp.layers.add(main_comp);
layer.startTime = 2;
layer.property("Transform").property("Scale").setValue([95, 95]);
layer.property("Transform").property("Position").setValue([comp_settings['width']*0.5, comp_settings['height'] * 0.5 - 20 * scaled]);


for (var i=0; i<outputs.length; i++)
{
    comps = [main_comp, render_comp]
    for (var j=0; j<comps.length; j++)
    {
        comp = comps[j];
        render = app.project.renderQueue.items.add(comp); // add a render item
        om = render.outputModule(1); // get output settings

        // find PNG template, normally it will not but Inch'Allah it would be
        var template_to_apply = "";
        for (var t_id=0; t_id<om.templates.length; t_id++)
        {
            var template = om.templates[t_id];
            stderr.writeln(template)
            // find template for sequence PNG
            if (template.indexOf("PNG", 0)>=0)
            {
                template_to_apply = template;
                break;
            }
            // take at least images sequence if no PNG
            // "quence" rather than "sequence" because After is set in french
            // and its settings so on (-_- )
            if (template.indexOf("quence", 0)>=0 && template.indexOf("multiple", 0)<0)
            {
                template_to_apply = template;
            }

        }

        if (template_to_apply.length) // apply template if found
            om.applyTemplate(template_to_apply)

        // set path
        render_settings = om.getSettings(GetSettingsFormat.STRING_SETTABLE);
        render_settings["Output File Info"]["Base Path"] = outputs[0];
        render_settings["Output File Info"]["Subfolder Path"] = "";
        render_settings["Output File Info"]["File Template"] = "[compName].[####].[fileextention]";
        // Currently, the format setting in the output module is not settable
        // render_settings["Format"] = "PNG";
        om.setSettings(render_settings);
    }
}


save_project(file_path);
