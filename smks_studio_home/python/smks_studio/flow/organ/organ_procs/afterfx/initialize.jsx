var main_comp_name = args[1];
var comp_settings = {};
var inputs = [];
try {
    comp_settings = JSON.parse(args[2]);
} catch(e) {
    error("error when reading argument \n" + args[2]);
}
try {
    inputs = JSON.parse(args[3].split("\\").join("\\\\"));
} catch(e) {
    error("error when reading argument \n" + args[3]);
}

/*** INIT ***/
new_project();
app.preferences.savePrefAsLong("Import Options Preference Section", "Import Options Default Sequence FPS", comp_settings['frame_rate'],
PREFType.PREF_Type_MACHINE_INDEPENDENT)

src_folder = app.project.items.addFolder("SRC")
images_folder = app.project.items.addFolder("IMAGES")
images_folder.parentFolder = src_folder
inputs_folder = app.project.items.addFolder("INPUTS")
inputs_folder.parentFolder = images_folder
sounds_folder = app.project.items.addFolder("SOUNDS")
sounds_folder.parentFolder = src_folder

compos_folder = app.project.items.addFolder("COMPOS")
solids_folder = app.project.items.addFolder("SOLIDS")

main_comp = app.project.items.addComp(main_comp_name, comp_settings['width'], comp_settings['height'], 1,
                                      comp_settings['duration']/comp_settings['frame_rate'],
                                       comp_settings['frame_rate']);
main_comp.parentFolder = compos_folder
frame_comp = app.project.items.addComp("SUPA_FRAME", comp_settings['width'], comp_settings['height'], 1,
                                      comp_settings['duration']/comp_settings['frame_rate'],
                                       comp_settings['frame_rate']);
frame_comp.parentFolder = compos_folder
beep_comp = app.project.items.addComp("SUPA_BEEP", comp_settings['width'], comp_settings['height'], 1,
                                      50/comp_settings['frame_rate'], comp_settings['frame_rate']);
beep_comp.parentFolder = compos_folder


/*** SUPABEEP ***/
import_options = new ImportOptions(new File("L:/IMAGESBANK/_SUPA_LOGO/SUPAMONKS-PICTO_white.png"));
supa_logo = project.importFile(import_options);
supa_logo.parentFolder = images_folder
layer = beep_comp.layers.add(supa_logo);
layer.endTime = 50;

import_options = new ImportOptions(new File("L:/SONOBANK/Beep_50fr.mov"));
beep = project.importFile(import_options);
beep.parentFolder = sounds_folder
layer = beep_comp.layers.add(beep);
layer.endTime = 50;


for(var i = 0; i < inputs.length; i++)
{ 
    name = inputs[i][0];
    path = inputs[i][1];
    start = inputs[i][2];
    end = inputs[i][3];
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
        layer.startTime = start/comp_settings['frame_rate'];
    }
    catch(e) {
        stderr.writeln(e.toString());
    }
    progress(5.0 + 90.0 * i /inputs.length);
}

/*** TIMECODE FRAME ***/
timecode_layer = frame_comp.layers.addSolid([1.0,1.0,1.0], "Timecode", comp_settings['width'], comp_settings['height'], 1,
                                      comp_settings['duration']*2)
timecode = timecode_layer.source
timecode.parentFolder = solids_folder

timecode_scale = comp_settings['height']/1080.0;

effect = timecode_layer.property("Effects").addProperty("ADBE Timecode");
effect.name = "Frame display";
effect.property("Format d'affichage").setValue(2);
effect.property("Source temporelle").setValue(1);
effect.property("Corps des caractères").setValue(45*timecode_scale);
effect.property("Position du texte").setValue([10*timecode_scale, comp_settings['height']-75*timecode_scale]);

effect = timecode_layer.property("Effects").addProperty("ADBE Timecode");
effect.name = "Timecode display";
effect.property("Format d'affichage").setValue(1);
effect.property("Source temporelle").setValue(3);
effect.property("Corps des caractères").setValue(45*timecode_scale);
effect.property("Position du texte").setValue([comp_settings['width']-300*timecode_scale, comp_settings['height']-75*timecode_scale]);
timecode_layer.adjustmentLayer = true;

import_options = new ImportOptions(new File("L:/IMAGESBANK/_SUPA_LOGO/SUPAMONKS-STUDIO-LOGO-MONTAGE.png"));
supa_logo = project.importFile(import_options);
supa_logo.parentFolder = images_folder
layer = frame_comp.layers.add(supa_logo);
layer.endTime = comp_settings['duration'];
var scale = 33 * comp_settings['width'] / layer.width;
layer.property("Transform").property("Scale").setValue([scale, scale])
layer.property("Transform").property("Position").setValue([comp_settings['width']*0.5, comp_settings['height']-supa_logo.height*scale/200-10])
layer.property("Effects").addProperty("Inverser");


item = main_comp.layers.add(frame_comp);
item.enabled = false;

save_project();