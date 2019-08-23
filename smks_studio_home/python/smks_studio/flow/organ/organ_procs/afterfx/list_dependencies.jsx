function error(message)
{
    alert(message);
    app.exitCode = 2;
    app.quit();
    throw new Error(message);
}
if (typeof(args) === "undefined")
{
    error("no arguments !");
}
app.beginSuppressDialogs();

$.evalFile("I:/bin/AEScript/rootscript.jsx");
var stdout = new File(args[1]) ;
var stderr = new File(args[2]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); }
app.onError = err;

var project_file = new File(args[0]);
var current_project_file = null;
if (app.project.file && app.project.file.exists)
{
    app.exitAfterLaunchAndEval = false;
    current_project_file = app.project.file;
    if (app.project.file.name != project_file.name)
    {
        app.project.close(CloseOptions.PROMPT_TO_SAVE_CHANGES);
        project = app.open(project_file);
    }
    else
        project = app.project;
}
else
{
    project = app.open(project_file);
}


var result = {};
for(var i = 1; i <= app.project.numItems; i++) 
{ 
    item = app.project.item(i);
    if(item instanceof FootageItem && item.file != null) 
    {
        result[item.name] = item.file.fsName;
    }
}
stdout.writeln(JSON.stringify(result));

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