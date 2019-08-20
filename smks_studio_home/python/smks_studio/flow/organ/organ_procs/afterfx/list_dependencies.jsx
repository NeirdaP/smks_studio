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

if (app.project.file && app.project.file.exists)
    app.exitAfterLaunchAndEval = false;
 
var project_file = new File(args[0]);
if (app.project.file && app.project.file.name != project_file.name)
    project = app.open(project_file); 
else
    project = app.project;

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