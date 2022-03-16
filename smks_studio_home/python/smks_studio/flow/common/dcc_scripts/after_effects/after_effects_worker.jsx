// We cannot import javascript as module, so these script is the main script which should run the
// others, it contains some utils for running a job correctly
// It contains a JS lib for Date and String management
// It manage output and error stream
// And give some utils for AfterEffects scripting (project open/save/close, progressbar, ...)

/*********************************************** ROOT SCRIPT (JS UTILS) ***********************************************/
Date.now||(Date.now=function(){return(new Date).getTime()}),Date.prototype.toISOString||function(){function t(t){return t<10?"0"+t:t}Date.prototype.toISOString=function(){return this.getUTCFullYear()+"-"+t(this.getUTCMonth()+1)+"-"+t(this.getUTCDate())+"T"+t(this.getUTCHours())+":"+t(this.getUTCMinutes())+":"+t(this.getUTCSeconds())+"."+(this.getUTCMilliseconds()/1e3).toFixed(3).slice(2,5)+"Z"}}(),"object"!=typeof JSON&&(JSON={}),function(){"use strict";function f(t){return t<10?"0"+t:t}function this_value(){return this.valueOf()}var cx,escapable,gap,indent,meta,rep;function quote(t){return escapable.lastIndex=0,escapable.test(t)?'"'+t.replace(escapable,function(t){var e=meta[t];return"string"==typeof e?e:"\\u"+("0000"+t.charCodeAt(0).toString(16)).slice(-4)})+'"':'"'+t+'"'}function str(t,e){var r,n,o,i,f,u=gap,a=e[t];switch(a&&"object"==typeof a&&"function"==typeof a.toJSON&&(a=a.toJSON(t)),"function"==typeof rep&&(a=rep.call(e,t,a)),typeof a){case"string":return quote(a);case"number":return isFinite(a)?String(a):"null";case"boolean":case"null":return String(a);case"object":if(!a)return"null";if(gap+=indent,f=[],"[object Array]"===Object.prototype.toString.apply(a)){for(i=a.length,r=0;r<i;r+=1)f[r]=str(r,a)||"null";return o=0===f.length?"[]":gap?"[\n"+gap+f.join(",\n"+gap)+"\n"+u+"]":"["+f.join(",")+"]",gap=u,o}if(rep&&"object"==typeof rep)for(i=rep.length,r=0;r<i;r+=1)"string"==typeof rep[r]&&(o=str(n=rep[r],a))&&f.push(quote(n)+(gap?": ":":")+o);else for(n in a)Object.prototype.hasOwnProperty.call(a,n)&&(o=str(n,a))&&f.push(quote(n)+(gap?": ":":")+o);return o=0===f.length?"{}":gap?"{\n"+gap+f.join(",\n"+gap)+"\n"+u+"}":"{"+f.join(",")+"}",gap=u,o}}"function"!=typeof Date.prototype.toJSON&&(Date.prototype.toJSON=function(){return isFinite(this.valueOf())?this.getUTCFullYear()+"-"+f(this.getUTCMonth()+1)+"-"+f(this.getUTCDate())+"T"+f(this.getUTCHours())+":"+f(this.getUTCMinutes())+":"+f(this.getUTCSeconds())+"Z":null},Boolean.prototype.toJSON=this_value,Number.prototype.toJSON=this_value,String.prototype.toJSON=this_value),"function"!=typeof JSON.stringify&&(escapable=/[\\\"\u0000-\u001f\u007f-\u009f\u00ad\u0600-\u0604\u070f\u17b4\u17b5\u200c-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufff0-\uffff]/g,meta={"\b":"\\b","\t":"\\t","\n":"\\n","\f":"\\f","\r":"\\r",'"':'\\"',"\\":"\\\\"},JSON.stringify=function(t,e,r){var n;if(gap="",indent="","number"==typeof r)for(n=0;n<r;n+=1)indent+=" ";else"string"==typeof r&&(indent=r);if(rep=e,e&&"function"!=typeof e&&("object"!=typeof e||"number"!=typeof e.length))throw new Error("JSON.stringify");return str("",{"":t})}),"function"!=typeof JSON.parse&&(cx=/[\u0000\u00ad\u0600-\u0604\u070f\u17b4\u17b5\u200c-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufff0-\uffff]/g,JSON.parse=function(text,reviver){var j;function walk(t,e){var r,n,o=t[e];if(o&&"object"==typeof o)for(r in o)Object.prototype.hasOwnProperty.call(o,r)&&(void 0!==(n=walk(o,r))?o[r]=n:delete o[r]);return reviver.call(t,e,o)}if(text=String(text),cx.lastIndex=0,cx.test(text)&&(text=text.replace(cx,function(t){return"\\u"+("0000"+t.charCodeAt(0).toString(16)).slice(-4)})),/^[\],:{}\s]*$/.test(text.replace(/\\(?:["\\\/bfnrt]|u[0-9a-fA-F]{4})/g,"@").replace(/"[^"\\\n\r]*"|true|false|null|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?/g,"]").replace(/(?:^|:|,)(?:\s*\[)+/g,"")))return j=eval("("+text+")"),"function"==typeof reviver?walk({"":j},""):j;throw new SyntaxError("JSON.parse")})}(),"function"!=typeof Object.create&&(Object.create=function(t){var e=function(){};return function(t,r){if(t!==Object(t)&&null!==t)throw TypeError("Argument must be an object, or null");e.prototype=t||{},void 0!==r&&Object.defineProperties(e.prototype,r);var n=new e;return e.prototype=null,null===t&&(n.__proto__=null),n}}()),Array.prototype.forEach||(Array.prototype.forEach=function(t,e){var r,n;if(null==this)throw new TypeError(" this is null or not defined");var o=Object(this),i=o.length>>>0;if("function"!=typeof t)throw new TypeError(t+" is not a function");for(arguments.length>1&&(r=e),n=0;i>n;){var f;n in o&&(f=o[n],t.call(r,f,n,o)),n++}}),Array.isArray||(Array.isArray=function(t){return"[object Array]"===Object.prototype.toString.call(t)}),Array.prototype.every||(Array.prototype.every=function(t,e){"use strict";var r,n;if(null==this)throw new TypeError("this is null or not defined");var o=Object(this),i=o.length>>>0;if("function"!=typeof t)throw new TypeError;for(arguments.length>1&&(r=e),n=0;n<i;){var f;if(n in o)if(f=o[n],!t.call(r,f,n,o))return!1;n++}return!0}),Array.prototype.filter||(Array.prototype.filter=function(t){"use strict";if(null==this)throw new TypeError;var e=Object(this),r=e.length>>>0;if("function"!=typeof t)throw new TypeError;for(var n=[],o=arguments.length>=2?arguments[1]:void 0,i=0;i<r;i++)if(i in e){var f=e[i];t.call(o,f,i,e)&&n.push(f)}return n}),Array.prototype.indexOf||(Array.prototype.indexOf=function(t,e){var r;if(null==this)throw new TypeError('"this" is null or not defined');var n=Object(this),o=n.length>>>0;if(0===o)return-1;var i=+e||0;if(Math.abs(i)===1/0&&(i=0),i>=o)return-1;for(r=Math.max(i>=0?i:o-Math.abs(i),0);r<o;){if(r in n&&n[r]===t)return r;r++}return-1}),Array.prototype.lastIndexOf||(Array.prototype.lastIndexOf=function(t){"use strict";if(null==this)throw new TypeError;var e,r,n=Object(this),o=n.length>>>0;if(0===o)return-1;for(e=o-1,arguments.length>1&&((e=Number(arguments[1]))!=e?e=0:0!=e&&e!=1/0&&e!=-1/0&&(e=(e>0||-1)*Math.floor(Math.abs(e)))),r=e>=0?Math.min(e,o-1):o-Math.abs(e);r>=0;r--)if(r in n&&n[r]===t)return r;return-1}),Array.prototype.map||(Array.prototype.map=function(t,e){var r,n,o;if(null==this)throw new TypeError(" this is null or not defined");var i=Object(this),f=i.length>>>0;if("function"!=typeof t)throw new TypeError(t+" is not a function");for(arguments.length>1&&(r=e),n=new Array(f),o=0;o<f;){var u,a;o in i&&(u=i[o],a=t.call(r,u,o,i),n[o]=a),o++}return n}),Array.prototype.reduce||(Array.prototype.reduce=function(t){"use strict";if(null==this)throw new TypeError("Array.prototype.reduce called on null or undefined");if("function"!=typeof t)throw new TypeError(t+" is not a function");var e,r=Object(this),n=r.length>>>0,o=0;if(2==arguments.length)e=arguments[1];else{for(;o<n&&!(o in r);)o++;if(o>=n)throw new TypeError("Reduce of empty array with no initial value");e=r[o++]}for(;o<n;o++)o in r&&(e=t(e,r[o],o,r));return e}),Array.prototype.some||(Array.prototype.some=function(t){"use strict";if(null==this)throw new TypeError("Array.prototype.some called on null or undefined");if("function"!=typeof t)throw new TypeError;for(var e=Object(this),r=e.length>>>0,n=arguments.length>=2?arguments[1]:void 0,o=0;o<r;o++)if(o in e&&t.call(n,e[o],o,e))return!0;return!1}),"undefined"==typeof $&&($={}),$.init={evalFile:function(t){try{$.evalFile(t)}catch(t){alert("Exception:"+t)}},evalFiles:function(t){var e=new Folder(t);if(e.exists)for(var r=e.getFiles("*.jsx"),n=0,o=r.length;n<o;n++){var i=r[n];$.init.evalFile(i)}}};var obj={name:"<%= appName %>",message:"Hello from Gizmo!"};$.getExampleObject=JSON.stringify(obj);
/*********************************************** ROOT SCRIPT (JS UTILS) ***********************************************/



function error(message)
{
    alert(message);
    if (progress_dialog)
        progress_dialog.close();
    app.exitCode = 2;
    throw new Error(message);
}
if (typeof(args) === "undefined")
{
    error("no arguments !");
}
app.beginSuppressDialogs();

var progress_dialog = null;
try{
    var progress_dialog = new Window("palette{text:'Kabaret Processing...',bounds:[100,100,580,140]," +
                                         "progress: Progressbar{bounds:[20,10,460,30] , minvalue:0, maxvalue:100}};" );
}
catch(e){
    stderr.writeln(e.toString());
}

function progress(value, message)
{
    if (!progress_dialog)
        return;
    progress_dialog.progress.value = value;
    if (value > 98)
    {
        progress_dialog.close();
        return;
    }
    if (message !== undefined)
    {
        progress_dialog.text = "Kabaret Processing:" + message;
    }
    progress_dialog.center();
    progress_dialog.show();
    progress_dialog.update();
    progress_dialog.layout.layout(true);
}

progress(0);

var stdout = new File(args[1]) ;
var stderr = new File(args[2]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); if (progress_dialog) progress_dialog.close();}
app.onError = err;

if (app.project.numItems > 1)
{
    app.exitAfterLaunchAndEval = false;
}
else
{
    app.exitAfterLaunchAndEval = true;
}

current_project_file = null;
opened_project_file = app.project.file;

function open_project(project_file) {
    open = false;
    if(!(project_file instanceof File))
    {
        project_file = new File(project_file);
    }
    if (!app.project.file || !app.project.file.exists)
        open = true
    else
        open = app.project.file.absoluteURI != project_file.absoluteURI

    if (open)
    {
        if (app.project.numItems > 0)
            app.project.close(CloseOptions.SAVE_CHANGES);
        project = app.open(project_file);
        current_project_file = app.project.file;
    }
    else
        project = app.project;
}

function new_project() {
    if (app.project.numItems > 0)
        app.project.close(CloseOptions.SAVE_CHANGES);
    project = app.newProject();
    current_project_file = app.project.file;
}

function save_project(project_file) {
    if (project_file === undefined)
    {
        project_file = current_project_file;
    }
    else if(!(project_file instanceof File))
    {
        project_file = new File(project_file);
    }
    app.project.save(project_file);
    current_project_file = app.project.file;
}

function find_folder_item(name)
{
    for (var i=1; i<=app.project.items.length; i++)
    {
        if (app.project.items[i].name == name)
            return app.project.items[i];
    }
    return undefined;
}

function find_item(name)
{
    for (var i=1; i<=app.project.items.length; i++)
    {
        if (app.project.items[i].name == name)
            return app.project.items[i];
    }
    return undefined;
}

function ensure_folder_item(name)
{
    for (var i=1; i<=app.project.items.length; i++)
    {
        if (app.project.items[i].name == name)
            return app.project.items[i];
    }
    return app.project.items.addFolder(name);
}

script_file = args[0]
if (!app.exitAfterLaunchAndEval)
{
    alert("Execution of " + script_file);
}
args = [args[0]].concat(args.slice(3, args.length))
$.evalFile(script_file);
progress(100);
if (progress_dialog)
        progress_dialog.close();

app.endSuppressDialogs(false);



stdout.close();
stderr.close();
app.exitCode = 0;
if (current_project_file)
{
    app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
}
if (!app.exitAfterLaunchAndEval)
{
    app.open(opened_project_file);
}

