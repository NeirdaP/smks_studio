function error(message)
{
    alert(message);
    app.exitCode = 2;
    throw new Error(message);
    app.quit();
}
if (typeof(args) === "undefined")
{
    error("no arguments !");
}
app.beginSuppressDialogs();

$.evalFile("I:/bin/AEScript/rootscript.jsx");
var stdout = new File(args[2]) ;
var stderr = new File(args[3]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); stderr.flush();}
app.onError = err;

var inputs = [];
try {
    inputs = JSON.parse(args[1].split("\\").join("\\\\"));
} catch(e) {
    error("error when reading argument \n" + args[1]);
}

var project_file = new File(args[0]);
var current_project_file = null;
if (app.project.file && app.project.file.exists)
{
    app.exitAfterLaunchAndEval = false;
    current_project_file = app.project.file;
    if (app.project.file.name != project_file.name)
    {
        app.project.close(CloseOptions.PROMPT_TO_SAVE_CHANGES);
    }
}
app.newProject();
project = app.project;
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
}

app.project.save(project_file);
stdout.close();
stderr.close();
if (app.exitAfterLaunchAndEval)
{
    app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
    app.exitCode = 0;
    app.quit();
}
else
{
    if (current_project_file)
         app.open(current_project_file);
}