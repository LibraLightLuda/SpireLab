using System.Reflection;
using System.Runtime.Loader;
using HarmonyLib;
using MegaCrit.Sts2.Core.Modding;
using MegaCrit.Sts2.Core.Saves;
using MegaCrit.Sts2.Core.Saves.Managers;
using MegaCrit.Sts2.Core.Platform;
using Sts2Headless;

class Probe
{
    // Never execute game migration or save I/O. Observe whether the previous prefix let the call through.
    static bool copyAllowed;
    static bool BlockCopy() { copyAllowed=true; return false; }
    static bool BlockMigration() => false;
    static void Check(bool b,string label){ if(!b)throw new Exception(label); }
    static void Main(string[] args){
        AssemblyLoadContext.Default.Resolving += (ctx,name) => {
            var f=Path.GetFullPath("runtime/"+name.Name+".dll");
            return File.Exists(f)?ctx.LoadFromAssemblyPath(f):null;
        };
        Run(args[0]);
    }
    static void Run(string mode){
        var asm=typeof(SpireLabBridge).Assembly;
        var route=asm.GetType("Sts2Headless.SaveRouting",true);
        var list=(List<Mod>)ModManager.Mods;
        var self=new Mod { path="SpireLab",manifest=new ModManifest{id="SpireLab"},state=ModLoadState.Loaded };
        if(mode!="wrong") self.assemblies.Add(asm);
        list.Add(self);
        var other=new Mod { path="Other",manifest=new ModManifest{id="Other"},state=mode switch {
            "disabled"=>ModLoadState.Disabled, "duplicate"=>ModLoadState.DisabledDuplicate,
            "failed"=>ModLoadState.Failed,"unknown"=>ModLoadState.None,"runtime"=>ModLoadState.AddedAtRuntime,
            _=>ModLoadState.Loaded }};
        if(mode=="first")list.Insert(0,other);
        else if(mode is not ("solo" or "wrong" or "early"))list.Add(other);
        var test=new Harmony("Probe.BlockIO");
        test.Patch(AccessTools.Method(typeof(AccountScopeUserDataMigrator),"MigrateToUserScopedDirectories"),
            prefix:new HarmonyMethod(typeof(Probe),nameof(BlockMigration)){ priority=Priority.Last });
        test.Patch(AccessTools.Method(typeof(ModManager),"CopyUnmoddedSaveFilesIfNeeded"),
            prefix:new HarmonyMethod(typeof(Probe),nameof(BlockCopy)){ priority=Priority.Last });
        AccessTools.Method(route,"Install").Invoke(null,null);
        if(mode!="early")AccessTools.Property(typeof(ModManager),"State").SetValue(null,ModManagerState.Initialized);
        var normal=mode is "solo" or "disabled" or "duplicate";
        ModManager.CopyUnmoddedSaveFilesIfNeeded(null);
        Check(copyAllowed!=normal,"initial copy");
        UserDataPathProvider.IsRunningModded=ModManager.IsRunningModded();
        Check(UserDataPathProvider.IsRunningModded,"initial path");
        AccountScopeUserDataMigrator.MigrateToUserScopedDirectories();
        Check(ModManager.IsRunningModded(),"game mod flag");
        var folder=normal?"":"modded/";
        var storage=normal?"normal":"modded";
        Check((string)AccessTools.Property(route,"Storage").GetValue(null)==storage,"storage");
        Check(ProfileSaveManager.GetProfileSavePath()==folder+"profile.save","last profile");
        for(int i=1;i<=3;i++){
            Check(UserDataPathProvider.GetProfileScopedPath(i,"saves",PlatformType.Steam,42)==$"user://steam/42/{folder}profile{i}/saves","profile "+i);
            Check(UserDataPathProvider.GetProfileDir(i,true)==$"modded/profile{i}","explicit modded");
            Check(UserDataPathProvider.GetProfileDir(i,false)==$"profile{i}","explicit normal");
        }
        list.Clear();list.Add(self);
        AccountScopeUserDataMigrator.MigrateToUserScopedDirectories();
        Check(UserDataPathProvider.IsRunningModded!=normal,"latched");
        Console.WriteLine($"PASS {mode} {storage} copy={copyAllowed}");
    }
}
