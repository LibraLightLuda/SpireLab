using MegaCrit.Sts2.Core.Nodes.Events.Custom.CrystalSphere;
using MegaCrit.Sts2.Core.Events.Custom.CrystalSphereEvent;
using MegaCrit.Sts2.Core.Entities.Creatures;
using MegaCrit.Sts2.Core.Nodes.Cards.Holders;
using MegaCrit.Sts2.Core.Nodes.Rooms;
using MegaCrit.Sts2.Core.Nodes.Combat;
using Godot;
using MegaCrit.Sts2.Core.Modding;
using MegaCrit.Sts2.Core.Nodes.Screens.CardSelection;
using MegaCrit.Sts2.Core.Nodes.Screens.Map;
using MegaCrit.Sts2.Core.Nodes.Screens.Overlays;
using MegaCrit.Sts2.Core.Nodes.Screens;
using MegaCrit.Sts2.Core.Nodes;
using MegaCrit.Sts2.Core.Nodes.CommonUi;
using MegaCrit.Sts2.Core.Runs;
using MegaCrit.Sts2.Core.Combat;
using MegaCrit.Sts2.Core.Models;
using MegaCrit.Sts2.Core.Rooms;
using MegaCrit.Sts2.Core.Rewards;
using MegaCrit.Sts2.Core.Map;
using System.Reflection;
using System.Collections;
using System.Text.Json;
namespace Sts2Headless;

[ModInitializer("Init")]
public static class SpireLabBridge {
 static string dir=Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData),"SpireLab");
 static ulong next;

 static byte[]? last;
 static long seq;
 static string? error;
 static Control? hud,marks;
 static AdvicePanel? panel;
 static AnalysisHost? analyzer;
 static bool hidden, f8Down;
 static string? notice;
 static Decision? shown;

 static int[] indices=Array.Empty<int>();
 static int mapChoice=-1;
 static long expires;
 static string session=Guid.NewGuid().ToString("N");
 static void Attach(){
  var layer=new CanvasLayer{Layer=108,Name="SpireLabAdvice"};
  ((SceneTree)Engine.GetMainLoop()).Root.AddChild(layer);
  marks=new Control{MouseFilter=Control.MouseFilterEnum.Ignore};
  layer.AddChild(marks);
  marks.Draw+=DrawMarks;
  hud=new Control{MouseFilter=Control.MouseFilterEnum.Ignore};
  layer.AddChild(hud);hud.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
  panel=new AdvicePanel(hud,dir);
  hud.Draw+=Draw;
 }
 static IEnumerable<T> Find<T>(Node root) where T:Node{
  if(root is T item)yield return item;
  foreach(var c in root.GetChildren())foreach(var x in Find<T>(c))yield return x;
 }
 static Control? CardBox(CardModel card){
  NCardHolder? holder=null;
  if(NOverlayStack.Instance?.Peek() is Node top)
   holder=Find<NCardHolder>(top).FirstOrDefault(h=>h.CardModel==card&&h.IsVisibleInTree());
  holder??=NPlayerHand.Instance?.ActiveHolders.FirstOrDefault(h=>GodotObject.IsInstanceValid(h)&&h.CardNode?.Model==card);
  if(holder?.CardNode?.Body is { } body && body.Size.X>5 && body.Size.Y>5)return body;
  return holder?.Hitbox;
 }
 static void Outline(Control? c,string label,Color color){
  if(c==null||marks==null||!GodotObject.IsInstanceValid(c)||!c.IsVisibleInTree())return;
  var transform=marks.GetGlobalTransformWithCanvas().AffineInverse()*c.GetGlobalTransformWithCanvas();
  var x=transform.X*c.Size.X;
  var y=transform.Y*c.Size.Y;
  if(x.Length()<5||y.Length()<5)return;
  var left=transform.Origin;
  marks.DrawPolyline(new[]{left,left+x,left+x+y,left+y,left},color,4,true);
  var origin=left+x.Normalized()*17+y.Normalized()*17;
  marks.DrawCircle(origin,17,color);
  marks.DrawString(ThemeDB.FallbackFont,origin+new Vector2(-8,8),label,HorizontalAlignment.Left,-1,22,Colors.Black);
 }
 static void Draw(){
  try{
   if(hud==null||hidden){panel?.Hide();return;}
   if(notice!=null){panel?.Draw(SaveRouting.Storage,notice);return;}
   if(shown==null||expires<DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()){panel?.Hide();return;}
   panel?.Draw(SaveRouting.Storage);
  }catch(Exception ex){error=ex.Message;}
 }
 static void DrawMarks(){
  try{
   if(hidden||shown==null||notice!=null||expires<DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())return;
   if(mapChoice>=0 && mapChoice<shown.Choices.Count && shown.Choices[mapChoice].A is MapPoint destination
      && NMapScreen.Instance is { IsOpen:true } map
      && Field(map,"_mapPointDictionary") is Dictionary<MapCoord,NMapPoint> nodes
      && nodes.TryGetValue(destination.coord,out var point) && map.IsNodeOnScreen(point))
    Outline(point,"★",new Color("72ffd1"));
   int order=0;
   foreach(int n in indices.Take(5)){
    if(n<0||n>=shown.Choices.Count)break;
    var ch=shown.Choices[n];order++;
    if(ch.A is CardModel card)Outline(CardBox(card),order.ToString(),order==1?new Color("72ffd1"):new Color("ffde7d"));
    if(order==1&&ch.B is Creature target)Outline(NCombatRoom.Instance?.GetCreatureNode(target)?.Hitbox,"!",new Color("ff9477"));
   }
  }catch(Exception ex){error=ex.Message;}
 }
 static void ReadAdvice(Decision d){
  shown=null;indices=Array.Empty<int>();
  notice="AI 분석 중";
  try{
   var reply=Path.Combine(dir,"advice.json");
   if(!File.Exists(reply))return;
   using var doc=JsonDocument.Parse(File.ReadAllBytes(reply));var a=doc.RootElement;
   if(a.GetProperty("session").GetString()!=session||a.GetProperty("seq").GetInt64()!=seq)return;
   expires=a.GetProperty("expires").GetInt64();
   if(expires<=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())return;
   if(a.TryGetProperty("notice",out var status)){notice=status.GetString();return;}
   indices=a.GetProperty("order").EnumerateArray().Take(5).Select(i=>i.GetInt32()).ToArray();
   mapChoice=a.TryGetProperty("mapChoice",out var move)?move.GetInt32():-1;
   if(indices.Length==0||indices.Any(n=>n<0||n>=d.Choices.Count))return;
   panel?.Read(a,indices.Length);
   notice=null;
   shown=d;
  }catch{}finally{hud?.QueueRedraw();}
 }
 static bool Publish(string name,byte[] bytes){
  string p=Path.Combine(dir,name);
  try{
   File.WriteAllBytes(p+".next",bytes);File.Move(p+".next",p,true);return true;
  }catch(IOException){return false;}catch(UnauthorizedAccessException){return false;}
 }
 static void Report(string status,string character=""){
   if(status!="ok"){shown=null;notice=null;hud?.QueueRedraw();}
   Publish("current.json",JsonSerializer.SerializeToUtf8Bytes(new {status,character,seq,session,hidden,storage=SaveRouting.Storage,hash=frameHash,game="v0.111.1",at=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),encodeMs}));
 }
 static double encodeMs;
 static string frameHash="";
 public static void Init(){
  try {
   Directory.CreateDirectory(dir);
   var path=Path.GetDirectoryName(typeof(SpireLabBridge).Assembly.Location)!;
   Vocab.Load(Path.Combine(path,"vocab.txt"));
   if(Vocab.Count!=2287)throw new Exception("vocab mismatch");
   var file=Path.Combine(AppContext.BaseDirectory,"sts2.dll");
   if(!File.Exists(file))file=typeof(RunManager).Assembly.Location;
   if(!File.Exists(file))file=Path.Combine(Path.GetDirectoryName(System.Environment.ProcessPath!)!,"data_sts2_windows_x86_64","sts2.dll");
   if(!Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(file))).Equals("3FB1FA1BF0249087B706A5D0F062A60579E2F5B08DF4EE477DDD6F2607F654D5"))throw new Exception("game mismatch");
   SaveRouting.Install();
   analyzer=new AnalysisHost(path,session);
   Observation.Privileged=false; Observation.FutureContent=false;
   ((SceneTree)Engine.GetMainLoop()).ProcessFrame+=Tick;
   Callable.From(Attach).CallDeferred();Report("모드 준비 완료");
  }catch(Exception ex){GD.PushWarning("SpireLab: "+ex.Message);try{Report(ex.Message);}catch{}}
 }
 static object? Field(object obj,string key){
  for(Type? t=obj.GetType();t!=null;t=t.BaseType) {
   var v=t.GetField(key,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
   if(v!=null)return v.GetValue(obj);
   var p=t.GetProperty(key,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);
   if(p!=null)return p.GetValue(obj);
  }
  return null;
 }
 static IEnumerable<object> Items(object obj,string key)=>(Field(obj,key) as IEnumerable)?.Cast<object>()??Enumerable.Empty<object>();
 static Task NoInput()=>Task.CompletedTask;
 static Decision? Capture(RunState s,RunSession view){
  var top=NOverlayStack.Instance?.Peek();
  if(top is NCardRewardSelectionScreen cards){
   var d=new Decision(DecisionKind.CardReward);
   foreach(var opt in Items(cards,"_options"))
    if(Field(opt,"Card") is CardModel card)d.Add(ActionKind.PickCardReward,card.Id.Entry,NoInput,card);
   foreach(var opt in Items(cards,"_extraOptions")){
    if(Field(opt,"OptionId") is string id)d.Add(ActionKind.CardRewardAlt,id,NoInput,key:Vocab.Alt(id));
   }
   return d;
  }
  if(top is NRewardsScreen rw && Field(rw,"_rewardsSet") is RewardsSet set){
   var d=new Decision(DecisionKind.Rewards);
   bool fullOffer=false;
   foreach(var reward in set.Rewards){
    if(reward.SuccessfullySelected)continue;
    if(reward is PotionReward { Potion:not null } potion && !s.Players[0].HasOpenPotionSlots){
     d.Shown.Add((potion,Zone.Offer,0));
     fullOffer=true;
     continue;
    }
    d.Add(ActionKind.TakeReward,reward.GetType().Name,NoInput,reward);
   }
   if(!set.DisallowSkipping || d.Choices.Count==0)d.Add(ActionKind.Leave,"계속",NoInput);
   RunSession.AddPotionActions(d);
   if(fullOffer)RunSession.AddPotionDiscards(d);
   return d;
  }
  if(top is NDeckUpgradeSelectScreen forge){
   var selected=Items(forge,"_selectedCards").OfType<CardModel>().ToHashSet();
   var d=new Decision(DecisionKind.CardSelect){Selected=selected.Count};
   if(Field(forge,"_prefs") is {} prefs && Field(prefs,"MaxSelect") is int max && selected.Count>=max)
    return null;
   foreach(var card in Items(forge,"_cards").OfType<CardModel>().Distinct()){
    if(!selected.Contains(card) && Observation.UpgradedCopy(card) is {} preview)
     d.Add(ActionKind.SelectCard,card.Id.Entry,NoInput,card,preview);
   }
   if(d.Choices.Count>0)return d;
  }
  if(top is NCrystalSphereScreen crystal && Field(crystal,"_entity") is CrystalSphereMinigame grid && grid.DivinationCount>0){
   typeof(FakeScreens).GetProperty("CrystalSphere")!.SetValue(null,grid);
   return RunSession.CrystalSphereDecision(grid);
  }
  if(top is NChooseABundleSelectionScreen bundles){
   var d=new Decision(DecisionKind.Bundle);int k=0;
   foreach(var group in Items(bundles,"_bundles").OfType<IEnumerable>()){
    var cardsInGroup=group.Cast<object>().OfType<CardModel>().ToList();
    if(cardsInGroup.Count==0)continue;
    foreach(var card in cardsInGroup)d.Shown.Add((card,k==0?Zone.Pack1:Zone.Pack2,0));
    d.Add(ActionKind.PickBundle,"카드 묶음 "+(k+1),NoInput,cardsInGroup[0],f0:k++);
   }
   if(Field(bundles,"_canSkip") is true)d.Add(ActionKind.Leave,"건너뛰기",NoInput);
   return d;
  }
  var hand=NPlayerHand.Instance;
  if((top is Node screen && screen.GetType().Name.Contains("Select") && screen.GetType().Name.Contains("Card")) ||
      (top==null&&hand!=null&&hand.IsInCardSelection)){
   Node ui=(top as Node)??hand!;
   var selected=Items(ui,"_selectedCards").OfType<CardModel>().ToHashSet();
   var d=new Decision(DecisionKind.CardSelect){Selected=selected.Count};
   bool up=ui.GetType().Name.Contains("Upgrade");
   foreach(var holder in Find<NCardHolder>(ui).Where(h=>h.IsVisibleInTree()&&h.CardModel!=null)){
    var card=holder.CardModel!;
    if(selected.Contains(card)||d.Choices.Any(x=>x.A==card)||Field(holder,"IsEnabled") is false||Field(holder,"IsSelectable") is false)continue;
    d.Add(ActionKind.SelectCard,card.Id.Entry,NoInput,card,up?Observation.UpgradedCopy(card):null);
   }
   if(Field(ui,"_confirmButton") is {} ok&&Field(ok,"IsEnabled") is true)d.Add(ActionKind.ConfirmSelection,"선택 확정",NoInput);
   return d;
  }
  if(NMapScreen.Instance is {IsOpen:true} map){
   if(!map.IsTravelEnabled)return null;
   if(Field(map,"_mapPointDictionary") is Dictionary<MapCoord,NMapPoint> nodes){
    var d=new Decision(DecisionKind.Map);
    foreach(var node in nodes.Values.Where(n=>n.State==MapPointState.Travelable).OrderBy(n=>n.Point.coord.col))
     d.Add(ActionKind.MapMove,node.Point.PointType.ToString(),NoInput,node.Point);
    if(d.Choices.Count>0){
     RunSession.AddPotionActions(d);
     return d;
    }
   }
   return view.MapDecision();
  }
  if(top!=null)return null;
  var rm=RunManager.Instance;
  if(CombatManager.Instance.IsInProgress){
    if(rm.ActionExecutor.IsRunning)return null;
    return view.CombatDecision();
  }
  switch(s.CurrentRoom){
   case EventRoom:return RunSession.EventDecision(rm.EventSynchronizer.GetEventForPlayer(s.Players[0]));
   case RestSiteRoom:return view.RestDecision();
   case MerchantRoom m:return view.ShopDecision(m);
   case TreasureRoom:
    var d=new Decision(DecisionKind.Treasure);
    if(rm.TreasureRoomRelicSynchronizer.CurrentRelics is {} relics)
     foreach(var r in relics)d.Add(ActionKind.PickRelic,r.Id.Entry,NoInput,r);
    if(d.Choices.Count>0)d.Add(ActionKind.SkipRelic,"건너뛰기",NoInput);
    return d;
  }
  return null;
 }
 static void Tick(){
  bool pressed=Input.IsPhysicalKeyPressed(Key.F8);
  if(pressed&&!f8Down){
   hidden=!hidden;
   next=0;
   shown=null;notice=null;hud?.QueueRedraw();
  }
  f8Down=pressed;
  // Hand animations run independently of the slower observation refresh.
  if(shown!=null||Time.GetTicksMsec()>=next)marks?.QueueRedraw();
  if(Time.GetTicksMsec()<next)return;
  next=Time.GetTicksMsec()+350;
  try{
   if(hidden){Report("오버레이 숨김");return;}
   if(analyzer?.EnsureRunning() is string issue){
    Report(issue);notice=issue;return;
   }
   var start=Time.GetTicksUsec();
   var state=RunManager.Instance?.DebugOnlyGetState();
   if(state==null||state.Players.Count!=1||state.IsGameOver){Report("싱글 플레이 대기");return;}
   var view=new RunSession(true);
   var d=Capture(state,view);
   if(d==null||d.Choices.Count==0){Report("선택 화면 대기");return;}
   Observation o;
   try{o=Observation.Build(view,d,true);}
   finally{if(d.Kind==DecisionKind.Minigame)typeof(FakeScreens).GetProperty("CrystalSphere")!.SetValue(null,null);}
   if(o.TP.Any(x=>x!=0))throw new Exception("private data");
   var bytes=o.Serialize();
   if(last==null||!bytes.AsSpan().SequenceEqual(last)){
    if(!Publish("live.bin",bytes)){Report("상태 갱신 중");return;}
    last=bytes;frameHash=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(bytes));seq++;
   }
   encodeMs=(Time.GetTicksUsec()-start)/1000.0; ReadAdvice(d);
   Report("ok",state.Players[0].Character.Id.Entry);
  }catch(Exception e){
   try{Report("상태 판독 대기");if(error!=e.Message){error=e.Message;File.WriteAllText(Path.Combine(dir,"bridge-error.log"),e.ToString());}}catch{}
  }
 }
}
