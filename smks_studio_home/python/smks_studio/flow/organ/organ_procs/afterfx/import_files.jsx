var inputs = [];
try {
    inputs = JSON.parse(args[1].split("\\").join("\\\\"));
} catch(e) {
    error("error when reading argument \n" + args[3]);
}

open_project();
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
        item.name = name;
    }
    catch(e) {
        stderr.writeln(e.toString());
    }
    progress(5.0 + 90.0 * i /inputs.length);
}

save_project()