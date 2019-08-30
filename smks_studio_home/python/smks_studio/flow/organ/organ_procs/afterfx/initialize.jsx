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

new_project();
app.project.items.addComp(main_comp_name, comp_settings['width'], comp_settings['height'], 1, comp_settings['duration'], comp_settings['frame_rate'])

for(var i = 0; i < inputs.length; i++)
{ 
    name = inputs[i][0];
    path = inputs[i][1];
    is_seq = inputs[i][2];
    try{
        import_options = new ImportOptions(new File(path));
        if (is_seq)
        {
            import_options.sequence = true;
            import_options.forceAlphabetical = true;
        }
        item = project.importFile(import_options);
        item.name = name;
    }
    catch(e) {
        stderr.writeln(e.toString());
    }
    progress(5.0 + 90.0 * i /inputs.length);
}

save_project()