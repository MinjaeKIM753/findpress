const {app,BrowserWindow}=require('electron');
app.whenReady().then(()=>new BrowserWindow({width:1000,height:640,x:0,y:0}).loadFile('index.html'));
