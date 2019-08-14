if (typeof(args) === "undefined")
{
    app.exitCode = 1;
    app.quit();
}
app.beginSuppressDialogs();

$.evalFile("I:/apps/AE_SCRIPT/rootscript.jsx");
var stdout = new File(args[1]) ;
var stderr = new File(args[2]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); }
app.onError = err;

 
var project_file = new File(args[0]);
project = app.open(project_file); 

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
app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
app.exitCode = 0;
app.quit();
