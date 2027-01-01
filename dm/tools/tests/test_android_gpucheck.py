"""The GPU check before a Prepare (ApkGate, GpuCheck), run on the JVM with the app's own ApkGate, GpuCheck, ApkFit, Readiness, Recommend, DriverAdvice, DriverLaunch and the facts'
part of Prefs; Android and the rest are stand-ins with a clock of their own. What a player is told comes from an answer of this check or of the same system, never from an older or
another phone's; a page that is gone does nothing; no tap is lost; and what the check reads beyond the older facts is in no report. Skipped without a JDK."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
MAIN = REPO / 'android/app/src/main/java'
NX = MAIN / 'dev/nxnative/android'
REAL = ('ApkGate', 'GpuCheck', 'ApkFit', 'Readiness', 'Recommend', 'DriverLaunch', 'MaliApkTip', 'Upscalers', 'FrameCap', 'SettingKeys')

STANDINS = {
 'android.content.Context': 'public class Context { public static final int BIND_AUTO_CREATE=1; public Context getApplicationContext(){return this;} public void unbindService(ServiceConnection c){} public boolean bindService(Intent i,ServiceConnection c,int f){ sim.S.binds++; sim.S.c=c; return sim.S.okBind; } public void startActivity(Intent i){} }',
 'android.content.ActivityNotFoundException': 'public class ActivityNotFoundException extends RuntimeException {}',
 'android.content.ComponentName': 'public class ComponentName {}',
 'android.content.Intent': 'public class Intent { public static final String ACTION_VIEW="v"; public Intent(Context c,Class<?> k){} public Intent(String a,android.net.Uri u){} }',
 'android.net.Uri': 'public class Uri { public static Uri parse(String s){return new Uri();} }',
 'android.content.ServiceConnection': 'public interface ServiceConnection { void onServiceConnected(ComponentName n,android.os.IBinder b); void onServiceDisconnected(ComponentName n); }',
 'android.content.DialogInterface': 'public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d,int w); } }',
 'android.content.SharedPreferences': '''public class SharedPreferences { public static java.util.Map<String,Object> m=new java.util.HashMap<>();
  public long getLong(String k,long d){return m.containsKey(k)?(Long)m.get(k):d;} public int getInt(String k,int d){return d;} public boolean getBoolean(String k,boolean d){return d;} public String getString(String k,String d){return m.containsKey(k)?(String)m.get(k):d;}
  public Editor edit(){return new Editor();} public static class Editor { public Editor putLong(String k,long v){m.put(k,v);return this;} public Editor putInt(String k,int v){return this;} public Editor putBoolean(String k,boolean v){return this;} public Editor putString(String k,String v){m.put(k,v);return this;} public void apply(){} public boolean commit(){return true;} } }''',
 'android.app.Activity': 'public class Activity extends android.content.Context { public boolean fin,dead; public boolean isFinishing(){return fin;} public boolean isDestroyed(){return dead;} }',
 'android.app.Service': 'public class Service extends android.content.Context { public void onDestroy(){} public android.os.IBinder onBind(android.content.Intent i){return null;} }',
 'android.app.AlertDialog': '''public class AlertDialog { public static class Builder { public String t,m; Activity a; public java.util.Map<String,android.content.DialogInterface.OnClickListener> on=new java.util.LinkedHashMap<>();
  public Builder(Activity a){this.a=a;} public Builder setTitle(String s){t=s;return this;} public Builder setMessage(String s){m=s;return this;} Builder p(String s,android.content.DialogInterface.OnClickListener l){on.put(s,l);return this;}
  public Builder setPositiveButton(String s,android.content.DialogInterface.OnClickListener l){return p(s,l);} public Builder setNegativeButton(String s,android.content.DialogInterface.OnClickListener l){return p(s,l);} public Builder setNeutralButton(String s,android.content.DialogInterface.OnClickListener l){return p(s,l);}
  public AlertDialog show(){ if(a.fin||a.dead) throw new RuntimeException("BadTokenException"); sim.S.last=this; sim.S.log("DIALOG"); return null; } } }''',
 'android.os.Bundle': 'public class Bundle { java.util.Map<String,String> m=new java.util.HashMap<>(); public void putString(String k,String v){m.put(k,v);} public String getString(String k){return m.get(k);} }',
 'android.os.IBinder': 'public interface IBinder {}',
 'android.os.Looper': 'public class Looper { public static Looper getMainLooper(){return null;} }',
 'android.os.RemoteException': 'public class RemoteException extends Exception {}',
 'android.os.Message': 'public class Message { public Messenger replyTo; Bundle b; public static Message obtain(){return new Message();} public void setData(Bundle x){b=x;} public Bundle getData(){return b;} }',
 'android.os.Messenger': 'public class Messenger { Handler h; public static Messenger reply; public Messenger(Handler h){this.h=h;} public Messenger(IBinder b){} public IBinder getBinder(){return null;} public void send(Message m) throws RemoteException { if(h==null) reply=m.replyTo; else h.cb.handleMessage(m); } }',
 'android.os.Handler': '''public class Handler { public interface Callback { boolean handleMessage(Message m); } Callback cb; java.util.List<Object[]> mine=new java.util.ArrayList<>(); public Handler(Looper l){} public Handler(Looper l,Callback c){cb=c;}
  public void removeCallbacksAndMessages(Object o){ sim.S.q.removeAll(mine); } public void postDelayed(Runnable r,long ms){ Object[] x={sim.S.now+ms,r}; mine.add(x); sim.S.q.add(x); } }''',
 'android.os.Process': 'public class Process { public static void killProcess(int p){} public static int myPid(){return 1;} }',
 'android.os.Build': 'public class Build { public static String FINGERPRINT="phone/1"; public static class VERSION { public static int SDK_INT=35; } }',
 'android.util.Log': 'public class Log { public static int i(String t,String m){return 0;} public static int w(String t,String m){return 0;} }',
 'android.widget.Toast': 'public class Toast { public static final int LENGTH_SHORT=0,LENGTH_LONG=1; public void show(){} }',
 'dev.peanuts.PeanutsPrefs': 'public class PeanutsPrefs { public static boolean setupDone(Object a){return true;} }',
 'dev.peanuts.ui.Toasts': 'public class Toasts { public static android.widget.Toast makeText(android.content.Context c,String s,int l){sim.S.log("toast"); return new android.widget.Toast();} }',
 'dev.peanuts.ui.Lang': 'public class Lang { public static String any(android.content.Context c,String s){return s;} public static String format(android.content.Context c,String s,String v){return s.replace("{}",v);} }',
 'dev.peanuts.ui.Sheet': 'public class Sheet extends android.app.AlertDialog.Builder { public Sheet(android.app.Activity a){super(a);} }',
 'dev.peanuts.ui.MaliDriver': 'public class MaliDriver { public static boolean arm(java.util.Map<String,String> f){ return "0x13b5".equals(f.get("gpu.vendor")); } }',
 'dev.peanuts.ui.DriverActivity': 'public class DriverActivity { public static void openNeeded(android.app.Activity a,String need,String game){ sim.S.log("driver page "+need+" "+game); } }',
 'dev.nxnative.android.MainActivity': 'public class MainActivity extends android.app.Activity { void openLink(String s){} }',
 'dev.nxnative.android.Updater': 'class Updater { static void switchFlavor(Object a,String f,Runnable r){} }',
 'dev.nxnative.android.GpuGl': 'class GpuGl { static String name(){return null;} }',
 'dev.nxnative.android.LightMode': 'class LightMode { static final String GPU_KEY="gpu"; }',
 'dev.nxnative.android.UpdateCheck': 'class UpdateCheck { static class P { String page=""; } static final java.util.List<P> SOURCES=java.util.List.of(new P()); static String latestPage(){return "";} }',
 'dev.nxnative.android.Profile': 'class Profile { String titleId; static Profile first(){return new Profile();} }',
 'dev.nxnative.android.Native': 'class Native { static void load(String s){} static String readiness(String[] s){return null;} }',
 'dev.nxnative.android.GpuDriver': '''public class GpuDriver { public static class Info { public java.io.File dir; public String name; Info(String n){name=n;dir=new java.io.File(n);} } static Info pick; static String line; static java.util.List<Info> inst=new java.util.ArrayList<>(); static java.util.List<Info> installed(Object c){return inst;}
  static Info selected(Object c){return pick;} static java.util.Map<String,Info> game=new java.util.HashMap<>(); static Info selected(Object c,String t){return game.containsKey(t)?game.get(t):pick;} static String choice(Object c,String t){return !game.containsKey(t)?null:game.get(t)==null?"":game.get(t).name;} static boolean needsAndroid11(Info i){return android.os.Build.VERSION.SDK_INT<30&&!i.name.startsWith("Mesa-PanVK");} static String lineDriver(Object c,String t){return DriverLaunch.line(line==null?java.util.List.of():java.util.List.of(line));} static String gpu(android.content.Context c){return Prefs.of(c).getString("gpu",null);} static String madeForOther(Object c,Info i){return null;} }''',
 'dev.nxnative.android.BuildConfig': 'public final class BuildConfig { public static final String NX_FLAVOR=System.getProperty("flavor","mali"); public static final int VERSION_CODE=1; }',
 'sim.S': '''public class S { public static long now; public static int binds; public static boolean okBind=true; public static java.util.List<Object[]> q=new java.util.ArrayList<>(); public static android.app.AlertDialog.Builder last; public static android.content.ServiceConnection c; public static StringBuilder out=new StringBuilder();
  public static void log(String s){ out.append(out.length()==0?"":", ").append(s); }
  public static void run(long to){ while(true){ Object[] b=null; for(Object[] x:q) if((Long)x[0]<=to&&(b==null||(Long)x[0]<(Long)b[0])) b=x; if(b==null) break; q.remove(b); now=(Long)b[0]; ((Runnable)b[1]).run(); } now=to; }
  public static void answer(String f){ c.onServiceConnected(null,null); android.os.Message m=android.os.Message.obtain(); android.os.Bundle b=new android.os.Bundle(); b.putString("facts",f); m.setData(b); try { android.os.Messenger.reply.send(m); } catch(Exception e){ throw new RuntimeException(e); } } }''',
}

TEST = r'''package dev.nxnative.android;
import sim.S; import android.app.Activity; import java.util.*;
public class GateTest {
  static String facts(String v,String gpu,String api,int t,int d,int e){ return "gpu.name="+gpu+"\ngpu.vendor="+v+"\nvk.api="+api+"\nmemory.placedUsable=0\nstart.timelineSemaphore="+t+"\nstart.dynamicRendering="+d+"\nstart.extendedDynamicState="+e+"\n"; }
  static final String G57="Mali-G57 MC2", BAD=facts("0x13b5",G57,"1.1.177",1,0,0), GOOD=facts("0x13b5",G57,"1.3.277",1,1,1);
  static void reset(String gpu,String old) throws Exception { S.now=0; S.q.clear(); S.binds=0; S.okBind=true; S.last=null; S.out.setLength(0); android.os.Build.FINGERPRINT="phone/1"; android.content.SharedPreferences.m.clear(); GpuDriver.pick=null; GpuDriver.line=null; GpuDriver.inst.clear(); GpuDriver.game.clear(); android.os.Build.VERSION.SDK_INT=35;
    android.content.SharedPreferences.m.put("gpu",gpu); if(old!=null) Prefs.rememberFacts(null,Recommend.SYSTEM,old);
    try { var f=ApkGate.class.getDeclaredField("silent"); f.setAccessible(true); f.set(null,false); } catch(NoSuchFieldException x){} }
  static Runnable go(String n){ return () -> S.log(n); }
  static int bad; static void is(String what,Object have,Object want){ if(!Objects.equals(""+have,""+want)){ bad++; System.out.println("FAIL "+what+": "+have+" instead of "+want); } }
  static void anyway(){ S.last.on.get("Prepare anyway").onClick(null,0); }
  static void press(String b){ S.last.on.get(b).onClick(null,0); }
  /** The standard and Legacy APK on a Mali phone, and every Adreno: the notice and the driver page say the same */
  static void others(String fl) throws Exception {
    String own=facts("0x13b5","Mali-G715","1.3.277",1,1,1), pan=own.replace("placedUsable=0","placedUsable=1")+"ext.VK_EXT_map_memory_placed=1\nfeature.memoryMapPlaced=1\n";
    for (String fp : new String[]{"phone/1","phone/2"}) for (int k=0;k<2;k++) { reset("Mali-G715",own); GpuDriver.inst.add(new GpuDriver.Info("PanVK Mali x")); Prefs.rememberFacts(null,"PanVK Mali x",pan); android.os.Build.FINGERPRINT=fp;
      ApkGate.ask(new Activity(),null,go("all")); if(!S.q.isEmpty()) { if(k==0) S.answer(own); else S.run(9000); } is(fl+" a driver with maps for some games, "+fp+" "+k,S.out.toString().endsWith("all")&&S.last==null,true); }
    for (int n : new int[]{540,610,618,642,650,660,710,725,735,740,750,810,812,825,829,830,840,850}) for (int sdk : new int[]{29,30,35}) { String g="Adreno (TM) "+n, w=fl+" "+g+" sdk "+sdk;
      String need=ApkFit.forPhone("driver",g,sdk,fl); var page=dev.peanuts.ui.DriverAdvice.needed(need,g,sdk,fl); if(page==null) page=dev.peanuts.ui.DriverAdvice.advise(g,sdk,fl);
      is(w+" "+page.en,page.system,"driver-none".equals(need)); if(sdk<30) is(w,need,"driver-none".equals(need)||n==830||n==840||n==825?need:"driver-none"); else if(n==810||n==812||n==829||n==850) is(w+" "+page.en,need+" "+page.en.startsWith("Turnip Gen8"),"driver true"); }
    reset("Adreno (TM) 650",null); android.os.Build.VERSION.SDK_INT=29; ApkGate.ask(new Activity(),"g",go("g")); S.answer(facts("0x5143","Adreno (TM) 650","1.1.128",0,0,0));
    if(fl.equals("legacy")) { is("650 on Android 10",S.last.on.keySet(),"[Prepare anyway, Back]"); is("names no driver",S.last.m.contains("Turnip"),false);
      reset("Adreno (TM) 650",null); android.os.Build.VERSION.SDK_INT=29; GpuDriver.inst.add(new GpuDriver.Info("Turnip 27.0.0-R2")); ApkGate.ask(new Activity(),"g",go("g")); S.answer(facts("0x5143","Adreno (TM) 650","1.1.128",0,0,0)); is("one that cannot load is no help",S.last.m.contains("already on this phone"),false); }
  }
  public static void main(String[] x) throws Exception {
    if (!BuildConfig.NX_FLAVOR.equals("mali")) { others(BuildConfig.NX_FLAVOR); System.out.println(bad==0?"ok":bad+" wrong"); if(bad>0) System.exit(1); return; }
    // an old "no" is not today's when this check got no answer
    reset(G57,BAD); ApkGate.ask(new Activity(),"g",go("g")); S.answer(GOOD); is("good answer",S.out,"toast, g");
    reset(G57,BAD); ApkGate.ask(new Activity(),"g",go("g")); S.run(9000); is("too late",S.out,"toast, g");
    reset(G57,BAD); ApkGate.ask(new Activity(),"g",go("g")); S.c.onServiceDisconnected(null); is("the process died",S.out,"toast, g");
    for (String f : new String[]{"error=vkCreateInstance returned -1\n","unchecked=The host cannot be loaded",""}) { reset(G57,BAD); ApkGate.ask(new Activity(),"g",go("g")); S.answer(f); is("answer "+f,S.out,"toast, g"); }
    reset(G57,BAD); S.okBind=false; ApkGate.ask(new Activity(),"g",go("g")); is("no service",S.out,"g");
    reset(G57,BAD); ApkGate.ask(new Activity(),"g",go("g")); S.answer(BAD); is("still no",S.out,"toast, DIALOG");
    // facts of another system or phone are void, for every notice that reads them
    reset(G57,BAD); is("same system",ApkFit.lacks("mali",Prefs.factsHere(null,Recommend.SYSTEM)),true);
    android.os.Build.FINGERPRINT="phone/2"; is("after an update",Prefs.factsHere(null,Recommend.SYSTEM).isEmpty(),true);
    Prefs.rememberFacts(null,Recommend.SYSTEM,BAD); is("read again",ApkFit.lacks("mali",Prefs.factsHere(null,Recommend.SYSTEM)),true);
    reset(G57,GOOD); android.os.Build.FINGERPRINT="phone/2"; ApkGate.ask(new Activity(),"g",go("g")); is("an update: a yes is asked again",S.binds,1); S.answer(GOOD);
    // a page that is gone
    for (String f : new String[]{BAD,GOOD}) for (int k=0;k<2;k++) { reset(G57,null); Activity a=new Activity(); ApkGate.ask(a,"g",go("g")); if(k==0) a.dead=true; else a.fin=true; S.answer(f); is("gone "+k,S.out,"toast"); }
    // two taps
    reset(G57,null); Activity a=new Activity(); ApkGate.ask(a,"g1",go("g1")); ApkGate.ask(a,"g2",go("g2")); ApkGate.ask(a,"g2",go("g2")); S.answer(GOOD); is("two games",S.out,"toast, toast, toast, g1, g2"); is("one check",S.binds,1);
    reset(G57,null); ApkGate.ask(a,"g1",go("g1")); ApkGate.ask(a,"g2",go("g2")); S.answer(BAD); is("two games, one notice",S.out,"toast, toast, DIALOG"); anyway(); is("both go on",S.out,"toast, toast, DIALOG, g1, g2");
    reset(G57,null); Activity b=new Activity(); ApkGate.ask(a,"g1",go("g1")); ApkGate.ask(b,"g2",go("g2")); b.dead=true; S.answer(BAD); is("a notice on the page that is left",S.out,"toast, toast, DIALOG"); anyway(); is("its game only",S.out,"toast, toast, DIALOG, g1");
    reset(G57,null); ApkGate.ask(a,"g",() -> ApkGate.ask(a,"g",go("g"))); S.run(30000); is("asked twice",S.out,"toast, g"); is("one check a run",S.binds,1);
    ApkGate.ask(a,"h",go("h")); is("no answer once: not again",S.out+" "+S.binds,"toast, g, h 1");
    // the player's own driver line
    reset(G57,BAD); GpuDriver.line="DM_VK_DRIVER=/d/panvk"; ApkGate.ask(a,"g",go("g")); is("a driver line",S.out+" "+S.binds,"g 0");
    reset(G57,null); GpuDriver.pick=new GpuDriver.Info("p"); GpuDriver.line="DM_VK_DRIVER=system"; ApkGate.ask(a,"g",go("g")); S.answer(BAD); is("a system line over a picked driver",S.out,"toast, DIALOG");
    // a driver that is installed is picked, not fetched
    reset(G57,null); ApkGate.ask(a,"g",go("g")); S.answer(BAD); is("get",S.last.on.keySet(),"[Get the driver, Prepare anyway, Back]");
    reset(G57,null); GpuDriver.inst.add(new GpuDriver.Info("FristOneRR v4.0.1")); Prefs.rememberFacts(null,"FristOneRR v4.0.1",GOOD.replace("placedUsable=0","placedUsable=1")); ApkGate.ask(a,"g",go("g")); S.answer(BAD);
    is("pick",S.last.on.keySet(),"[Pick a GPU driver, Prepare anyway, Back]"); is("words",S.last.m.contains("already on this phone"),true);
    reset(G57,null); GpuDriver.inst.add(new GpuDriver.Info("FristOneRR v4.0.1")); Prefs.rememberFacts(null,"FristOneRR v4.0.1",BAD); ApkGate.ask(a,"g",go("g")); S.answer(BAD); is("one that lacks it too",S.last.on.containsKey("Get the driver"),true);
    // Android 10: only the driver whose library loads there is named, and one that cannot load is not "already on this phone"
    for (String gpu : new String[]{G57,"Mali-G78","Mali-G710"}) for (int k=0;k<3;k++) { reset(gpu,null); android.os.Build.VERSION.SDK_INT=29; if(k==1) { GpuDriver.inst.add(new GpuDriver.Info("FristOneRR v4.0.1")); GpuDriver.inst.add(new GpuDriver.Info("PanVK Mali x")); } if(k==2) GpuDriver.inst.add(new GpuDriver.Info("Mesa-PanVK-27.0.0-devel"));
      ApkGate.ask(a,"g",go("g")); S.answer(BAD.replace(G57,gpu)); String w="Android 10 "+gpu+" "+k; is(w,S.last.m.contains("FristOneRR")||S.last.m.contains("JimVulkan"),false); is(w+" words",S.last.m.contains(k==2?"already on this phone":"zenithblue"),true);
      press(k==2?"Pick a GPU driver":"Get the driver"); is(w+" page",S.out,"toast, DIALOG, driver page panvk-10 null");
      for (String t : new String[]{ApkFit.driverDo("panvk-10"),dev.peanuts.ui.DriverAdvice.advise(gpu,29,"mali").altEn}) is(w+" "+t,t.contains("zenithblue")&&!t.contains("FristOneRR")&&!t.contains("JimVulkan"),true); }
    is("its source",dev.peanuts.ui.DriverAdvice.needed("panvk-10").repo,"zenithblue-oss/panvk-kbase-android");
    // another button of the same game is another tap
    reset(G57,null); ApkGate.ask(a,"g","build",go("build")); ApkGate.ask(a,"g","mods",go("mods")); ApkGate.ask(a,"g","mods",go("mods")); S.answer(GOOD); is("build, then build with mods",S.out,"toast, toast, toast, build, mods");
    // the page of the game that has a pick of its own; the driver of all games would change nothing there
    for (int k=0;k<3;k++) { reset(G57,null); GpuDriver.Info d=new GpuDriver.Info("FristOneRR v4.0.1"); GpuDriver.inst.add(d); if(k<2) { GpuDriver.pick=d; GpuDriver.game.put("g",null); GpuDriver.game.put("h",null); } ApkGate.ask(a,"g",go("g")); if(k==1) ApkGate.ask(a,"h",go("h")); S.answer(BAD);
      press("Pick a GPU driver"); is("own pick "+k,S.out.toString().replace("toast, ",""),"DIALOG, driver page panvk-57 "+(k==0?"g":k==1?"h":"null")); }
    // "no other APK changes that" only where it is true; the notices agree with each other
    String[][] p={{"0x5143","Adreno (TM) 540"},{"0x19e5","Maleoon 910"},{"0x13b5","Mali-T880"},{"0x13b5",G57},{"0x1010","PowerVR BXM-8-256"},{"0x5143","Adreno (TM) 618"}};
    for (String[] g : p) for (String fl : new String[]{"standard","legacy","mali"}) for (int s=0;s<8;s++) {
      Map<String,String> f=Readiness.facts(facts(g[0],g[1],"1.1.128",s&1,s>>1&1,s>>2&1)); String n=ApkFit.driverNeed(fl,f,g[1]), w=fl+" "+g[1]+" "+s+" "+n;
      if ("no-start".equals(n)) is(w,ApkFit.lacks("mali",f),true);
      if ("mali-try".equals(n)) { is(w,ApkFit.lacks("mali",f)||fl.equals("mali"),false); is(w,ApkFit.driverDo(n).contains("may open")||ApkFit.driverDo(n).contains("may"),true); }
      if (("0x13b5".equals(g[0])||"0x1010".equals(g[0])) && !fl.equals("mali") && ApkFit.lacks(fl,f)) is(w+" and the tip","mali-gpu".equals(n),MaliApkTip.wanted(fl,g[1],f));
    }
    is("540",ApkFit.driverNeed("standard",Readiness.facts(facts("0x5143","Adreno (TM) 540","1.1.128",1,0,1)),"Adreno (TM) 540"),"mali-try");
    is("T880",ApkFit.driverNeed("legacy",Readiness.facts(facts("0x13b5","Mali-T880","1.1.97",0,0,0)),"Mali-T880"),"no-start");
    // what is sent
    Map<String,String> f=Readiness.merge(BAD,7.2,33); String r=Readiness.report("head",f,new ArrayList<>());
    is("start.* in the report",r.contains("start."),false); is("the older facts stay",r.contains("vk.api=1.1.177\n"),true);
    f=new HashMap<>(f); f.put("vk_build@0x1","phone/1"); f.put("vk_build@","phone/1"); String t=Readiness.told(f), rr=Readiness.report("head",f,new ArrayList<>());
    is("what stays on the phone",t.contains("start.")||t.contains("vk_build")||rr.contains("start.")||rr.contains("vk_build"),false); is("the rest is told",t.contains("vk.api=1.1.177"),true);
    is("driver line",DriverLaunch.line(List.of("A=1"))+DriverLaunch.line(List.of("DM_VK_DRIVER="))+DriverLaunch.line(List.of("DM_VK_DRIVER=/a","DM_VK_DRIVER = /b")),"nullsystem/b");
    System.out.println(bad==0?"ok":bad+" wrong"); if(bad>0) System.exit(1);
  } }
'''


def method(text, head):
    """A method of a class with its body"""
    at = text.index(head); i = text.index('{', at); depth = 0
    for k in range(i, len(text)):
        depth += {'{': 1, '}': -1}.get(text[k], 0)
        if not depth: return text[at:k + 1]


class GpuCheckTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_gate(self):
        prefs = (NX / 'Prefs.java').read_text(encoding='utf-8')
        cut = '\n'.join(method(prefs, h) for h in ('static void rememberFacts(', 'static java.util.Map<String, String> facts(', 'static java.util.Map<String, String> factsHere('))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); files = [NX / f'{n}.java' for n in REAL] + [MAIN / 'dev/peanuts/ui/DriverAdvice.java', MAIN / 'dev/peanuts/online/OnlineEnv.java', MAIN / 'dev/peanuts/LogTags.java']
            own = dict(STANDINS); own['dev.nxnative.android.GateTest'] = None
            own['dev.nxnative.android.Prefs'] = 'import android.content.*;\nclass Prefs { static SharedPreferences of(Context c){return new SharedPreferences();}\n' + cut + '}'
            for name, body in own.items():
                f = d / 'src' / (name.replace('.', '/') + '.java'); f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(TEST if body is None else f'package {name.rpartition(".")[0]};\n{body}\n', encoding='utf-8'); files.append(f)
            (d / 'args').write_text('\n'.join('"' + str(f).replace('\\', '/') + '"' for f in files), encoding='utf-8')
            r = javarun.run(['javac', '-nowarn', '-d', str(d / 'out'), '@' + str(d / 'args')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            for flavor in ('mali', 'standard', 'legacy'):
                with self.subTest(flavor):
                    r = javarun.run(['java', '-Dflavor=' + flavor, '-cp', str(d / 'out'), 'dev.nxnative.android.GateTest'], capture_output=True, text=True)
                    self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout[-3000:] + r.stderr[-2000:])

    def test_reports(self):
        """Every list of facts that leaves the phone goes through Readiness.told; the system's build is read where the facts are kept and compared, nowhere else; the check's process is not in a build's exit list"""
        told = (NX / 'ReadinessActivity.java').read_text(encoding='utf-8')
        self.assertRegex(told, r'"-- facts --\\n"\);\s*rep\.append\(Readiness\.told\(f\)\)')
        users = [p.name for p in MAIN.rglob('*.java') if 'vk_build@' in p.read_text(encoding='utf-8')]
        self.assertEqual(users, ['Prefs.java'])
        self.assertIn('":gpucheck").equals(e.getProcessName())', method((MAIN / 'dev/peanuts/build/BuildLogShare.java').read_text(encoding='utf-8'), 'static void exits('))
        lines = (NX / 'NewLines.java').read_text(encoding='utf-8')
        for text in re.findall(r'Log\.[iw]\(TAG, "([^"]+)"', (NX / 'GpuCheck.java').read_text(encoding='utf-8')): self.assertIn(f'"{text.strip()}"', lines)


if __name__ == '__main__':
    unittest.main()
