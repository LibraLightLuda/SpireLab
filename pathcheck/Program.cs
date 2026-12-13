using System.Reflection;
using System.Runtime.Loader;
using HarmonyLib;
using MegaCrit.Sts2.Core.Modding;
using MegaCrit.Sts2.Core.Saves;
using MegaCrit.Sts2.Core.Saves.Managers;
using MegaCrit.Sts2.Core.Platform;
using Sts2Headless;
using MegaCrit.Sts2.Core.Context;
using MegaCrit.Sts2.Core.Entities.Players;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.Unlocks;
using MegaCrit.Sts2.Core.Helpers;
using MegaCrit.Sts2.Core.Random;
using MegaCrit.Sts2.Core.Combat;

class Probe
{
    // Never execute game migration or save I/O. Observe whether the previous prefix let the call through.
    static bool copyAllowed;
    static bool BlockCopy() { copyAllowed=true; return false; }
    static bool BlockMigration() => false;
    static void Check(bool b,string label){ if(!b)throw new Exception(label); }
    static void Main(string[] args){
        if(args[0] is "coop" or "map" or "event" or "energy"){
            AppContext.SetData("Sts2GameDir",Path.GetFullPath("runtime"));
            GameAssemblies.Register();
            if(args[0]=="map"){MapPreview();return;}
            if(args[0] is "event" or "energy"){ChoicePreview(args[0]);return;}
            Coop(int.Parse(args[1]));
            return;
        }
        AssemblyLoadContext.Default.Resolving += (ctx,name) => {
            var f=Path.GetFullPath("runtime/"+name.Name+".dll");
            return File.Exists(f)?ctx.LoadFromAssemblyPath(f):null;
        };
        Run(args[0]);
    }
    static void ChoicePreview(string mode){
        Bootstrap.Init();
        Vocab.Load("package/SpireLab/vocab.txt");
        var start=Pump.Instance.Start(()=>HeadlessRun.StartNew("IRONCLAD",0,"CHOICECHECK"));
        Pump.Instance.RunUntilIdle();
        if(start.IsFaulted)throw start.Exception!;
        var state=RunSession.State;
        var me=state.Players[0];
        var rm=RunManager.Instance;
        var ready=Pump.Instance.Start(async ()=>{
            if(mode=="event"){
                foreach(var id in new[]{"VULNERABLE_POTION","FIRE_POTION","EXPLOSIVE_AMPOULE"})
                    me.AddPotionInternal(ModelDb.GetById<PotionModel>(new ModelId("POTION",id)).ToMutable(),silent:true);
                var ev=ModelDb.GetById<EventModel>(new ModelId("EVENT","THE_FUTURE_OF_POTIONS"));
                await rm.EnterRoomDebug(MegaCrit.Sts2.Core.Rooms.RoomType.Event,model:ev);
            }else{
                me.Deck.Clear(silent:true);
                foreach(var id in new[]{"STRIKE_IRONCLAD","LUMINESCE","DEMON_FORM","PYRE","ETERNAL_ARMOR"})
                    me.Deck.AddInternal(state.CreateCard(ModelDb.GetById<CardModel>(new ModelId("CARD",id)),me),silent:true);
                var encounter=state.Act.AllWeakEncounters.First();
                await rm.EnterRoomDebug(encounter.RoomType,model:encounter.ToMutable());
            }
        });
        Pump.Instance.RunUntilIdle();
        if(ready.IsFaulted)throw ready.Exception!;
        var view=(RunSession)AccessTools.Constructor(typeof(RunSession),new[]{typeof(bool)}).Invoke(new object[]{true});
        var bridge=typeof(SpireLabBridge);
        if(mode=="energy")me.PlayerCombatState!.Energy=1;
        var decision=mode=="event"
           ?(Decision)AccessTools.Method(typeof(RunSession),"EventDecision").Invoke(null,new object[]{rm.EventSynchronizer.GetEventForPlayer(me)})
           :(Decision)AccessTools.Method(bridge,"LocalCombat").Invoke(null,new object[]{view,me});
        var obs=(Observation)AccessTools.Method(bridge,"Observe").Invoke(null,new object[]{state,me,view,decision,false});
        Console.WriteLine(obs.Extra);
        using var json=System.Text.Json.JsonDocument.Parse(obs.Extra!);
        if(mode=="energy")Check(json.RootElement.GetProperty("energyOnly").GetArrayLength()==3,"energy-locked powers");
        else Check(json.RootElement.GetProperty("events").EnumerateObject().Count()==3,"three separate events");
        File.WriteAllBytes($"pathcheck/{mode}.bin",obs.Serialize());
        Console.WriteLine("PASS "+mode);
    }
    static void MapPreview(){
        Bootstrap.Init();
        Vocab.Load("package/SpireLab/vocab.txt");
        var start=Pump.Instance.Start(()=>HeadlessRun.StartNew("IRONCLAD",0,"ROUTECHECK"));
        Pump.Instance.RunUntilIdle();
        if(start.IsFaulted)throw start.Exception!;
        var state=RunSession.State;
        var fork=state.Map.GetAllMapPoints().First(p=>p.Children.Count==2);
        state.AddVisitedMapCoord(fork.coord);
        // Headless mode stubs Godot UI properties. Supply the open map's links
        // while leaving the underlying event active.
        var view=(RunSession)AccessTools.Constructor(typeof(RunSession),new[]{typeof(bool)}).Invoke(new object[]{true});
        foreach(bool enabled in new[]{false,true}){
            var bridge=typeof(SpireLabBridge);
            var me=state.Players[0];
            var d=(Decision)AccessTools.Method(bridge,"Capture").Invoke(null,new object[]{state,view,me,fork.Children});
            Check(d.Kind==DecisionKind.Map && d.Choices.Count(c=>c.Kind==ActionKind.MapMove)==2,"two branches");
            var obs=(Observation)AccessTools.Method(bridge,"Observe").Invoke(null,new object[]{state,me,view,d,enabled});
            Check((obs.Extra!=null)==!enabled,"map preview flag");
            File.WriteAllBytes($"pathcheck/route-{enabled}.bin",obs.Serialize());
            Console.WriteLine($"PASS two branches, travel enabled={enabled}");
        }
    }
    static void Coop(int size){
        Bootstrap.Init();
        Vocab.Load("package/SpireLab/vocab.txt");
        var names=new[]{"IRONCLAD","SILENT","DEFECT","NECROBINDER"};
        if(size==3)names[2]="REGENT";
        var players=names.Take(size).Select((name,i)=>Player.CreateForNewRun(
            ModelDb.AllCharacters.First(c=>c.Id.Entry==name),UnlockState.all,(ulong)(i+1))).ToArray();
        var acts=ActModel.GetRandomList(new Rng(317uL,"act_selection"),UnlockState.all,size>1);
        var state=RunState.CreateForNewRun(players,acts.Select(a=>a.ToMutable()).ToList(),
            Array.Empty<ModifierModel>(),GameMode.Standard,0,"COOPCHECK");
        var rm=RunManager.Instance;
        rm.SetUpNewSingleplayer(state,shouldSave:false);
        if(size>1){
            var guest=players[1];
            guest.Deck.Clear(silent:true);
            var lift=ModelDb.GetById<CardModel>(new ModelId("CARD","LIFT"));
            guest.Deck.AddInternal(state.CreateCard(lift,guest),silent:true);
            guest.AddPotionInternal(ModelDb.GetById<PotionModel>(new ModelId("POTION","BLOCK_POTION")).ToMutable(),silent:true);
        }
        var start=Pump.Instance.Start(async ()=>{
            await rm.FinalizeStartingRelics();
            rm.Launch();
            var encounter=state.Act.AllWeakEncounters.First();
            await rm.EnterRoomDebug(encounter.RoomType,model:encounter.ToMutable());
        });
        Pump.Instance.RunUntilIdle();
        if(start.IsFaulted)throw start.Exception!;
        var bridge=typeof(SpireLabBridge);
        var local=AccessTools.Method(bridge,"LocalPlayer");
        var combat=AccessTools.Method(bridge,"LocalCombat");
        var observe=AccessTools.Method(bridge,"Observe");
        var view=(RunSession)AccessTools.Constructor(typeof(RunSession),new[]{typeof(bool)}).Invoke(new object[]{true});
        if(size>1){
            LocalContext.NetId=null;
            Check(local.Invoke(null,new object[]{state})==null,"missing local identity");
            LocalContext.NetId=99;
            Check(local.Invoke(null,new object[]{state})==null,"unmatched local identity");
        }
        foreach(var player in players){
            LocalContext.NetId=player.NetId;
            Check(local.Invoke(null,new object[]{state})==player,"seat");
            var decision=(Decision)combat.Invoke(null,new object[]{view,player});
            Check(decision!=null&&decision.Kind==DecisionKind.Combat,"turn "+player.Character.Id.Entry);
            var cards=decision.Choices.Select(ch=>ch.A).OfType<CardModel>().ToList();
            Check(cards.Count>0&&cards.All(c=>c.Owner==player),"hand ownership");
            var o=(Observation)observe.Invoke(null,new object[]{state,player,view,decision,false});
            Check(o.Header[8]==player.Creature.CurrentHp&&o.Header[10]==player.Gold,"local stats");
            Check(o.TI[1]==Vocab.Id(player.Character)&&o.TP.All(x=>x==0),"public local observation");
            Check((o.Extra!=null)==(size>1),"party metadata");
            if(size>1 && player==players[1]){
                Check(cards.Count==size-1,"one legal support target per teammate");
                var support=decision.Choices.FindIndex(ch=>ch.A is CardModel && ch.B==players[0].Creature);
                var pot=decision.Choices.FindIndex(ch=>ch.A is PotionModel && ch.B==players[0].Creature);
                Check(support>=0 && pot>=0,"ally actions");
                foreach(int i in new[]{support,pot}){
                    Check(o.CF[i*Observation.CandFeats+8]==0,"ally block credited locally");
                    Check(o.CI[i*Observation.CandInts+2]>=0,"missing teammate token");
                }
            }
            File.WriteAllBytes($"pathcheck/coop-{size}-{player.Character.Id.Entry}.bin",o.Serialize());
            Console.WriteLine($"PASS {size}P {player.Character.Id.Entry}, {cards.Count} plays, format {o.Header[0]}");
        }
        if(size>1){
            CombatManager.Instance.SetReadyToEndTurn(players[^1],true);
            Check(combat.Invoke(null,new object[]{view,players[^1]})==null,"waiting for team");
        }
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
