# 3DECKER-NX: R8 rules of the release build type (build.gradle: minifyEnabled, -PnxMinify=false builds without R8).
# R8 shrinks and optimizes the libraries the APK carries (Kotlin, AndroidX, Compose, Material, the emulators' Maven dependencies); the app's own code and
# the emulators' AARs are kept whole, because native code, other processes and names in strings reach into them.

# No renaming. Stack traces in game logs, crash notices and the reports players send (FeedbackFlow, the report Worker) stay readable without a mapping
# file; native code finds classes by name (FindClass, Java_<package>_<class>_<method> symbols); the Switch 2 side, the emulator modules and the JVM test
# seams name classes in strings (Class.forName); AllGamesPlay and EmuMenus compare activity class names.
-dontobfuscate
-keepattributes SourceFile,LineNumberTable,Signature,InnerClasses,EnclosingMethod,*Annotation*,Exceptions

# The app's own code, every class and member: JNI both ways (dm/host/android/jni_android.c and android/app/src/main/cpp/nxlaunch.c call back into
# GameActivity, TextInput, UserPicker, CtrlScreen, WebApplet by FindClass/GetMethodID; dm/peanuts/import/nximport_jni.c calls Progress.on on a Java
# object; Java_dev_nxnative_android_Native_*, Java_dev_peanuts_Bridge_*, Java_dev_peanuts_importer_Native_*), the reflection that stays (S2.java into
# the optional Switch 2 module, Profile <-> dev.peanuts.build.Kits for their JVM tests, Gc/OtherGames/EmuMenus into the optional emulator AARs),
# the processes started by class name, and the control interface (dev.peanuts.ctl, its adb Command activity).
-keep class dev.nxnative.android.** { *; }
-keep class dev.peanuts.** { *; }
# The Switch 2 side (android/s2lib, generated from s2/): its own JNI (Java_dev_nxnative_android_s2_*, FindClass of s2/PackService, s2/CtrlScreen,
# s2/TextInput, s2/UserPicker), its S2Hooks and S2Dirs fields and NxApp.init set or read by name from S2.java, its call of MainActivity.fromSwitch2 by name.
# Covered by dev.nxnative.android.** above; named here so it is not lost if that rule narrows.
-keep class dev.nxnative.android.s2.** { *; }
# Mistel's .mncf reader (dm/third_party/mistel/java), shipped unchanged
-keep class io.github.davdxpx.mistel.** { *; }

# The emulators, each built as an AAR from its own app with no consumer rules: their native libraries call back into their Java/Kotlin by name
# (NativeLibrary and the classes it hands to C++), their activities and settings are started by class name and their models cross processes as
# Parcelables. Kept whole, as their own builds do not shrink them either.
-keep class org.dolphinemu.dolphinemu.** { *; }
-keep class info.cemu.cemu.** { *; }
-keep class org.citra.citra_emu.** { *; }
# Azahar's settings (SettingsFile): ini4j makes its own parser, writer and handlers from their class names (org.ini4j.spi.ServiceFinder). R8 merged them into other classes, so
# every change of a 3DS setting ended in "Error saving config.ini: Provider coil.util.-Lifecycles could not be instantiated" (report 968)
-keep class org.ini4j.** { *; }
# Its bean methods name java.beans, which Android does not have and Azahar does not call
-dontwarn java.beans.**
# OtherGames.azaharGame: Json.Default.decodeFromString(Game.serializer(), json) by name (the 3DS AAR is optional at compile time)
-keep class kotlinx.serialization.json.Json { *; }
-keep class kotlinx.serialization.json.Json$Default { *; }
-keep interface kotlinx.serialization.DeserializationStrategy { *; }
# EmuMenus.Azahar: NavigationView.getMenu by name (Material is a dependency of the emulator AARs only)
-keepclassmembers class com.google.android.material.navigation.NavigationView { public android.view.Menu getMenu(); }

# WiiUPad: Cemu's view model found in its activity's store, and the values of its state flows, by name
-keep class androidx.lifecycle.ViewModelStore { *; }
-keepclassmembers class * implements kotlinx.coroutines.flow.StateFlow { public java.lang.Object getValue(); }

# Generic Android rules (the app's own classes are kept above; these cover the libraries)
-keepclasseswithmembernames,includedescriptorclasses class * { native <methods>; }
-keepclassmembers class * { @android.webkit.JavascriptInterface <methods>; }
-keepclassmembers class * implements android.os.Parcelable { public static final ** CREATOR; }
-keepclassmembers class * implements java.io.Serializable {
    static final long serialVersionUID;
    private static final java.io.ObjectStreamField[] serialPersistentFields;
    private void writeObject(java.io.ObjectOutputStream);
    private void readObject(java.io.ObjectInputStream);
    java.lang.Object writeReplace();
    java.lang.Object readResolve();
}
-keepclassmembers enum * { public static **[] values(); public static ** valueOf(java.lang.String); }

# Azahar's models carry @Parcelize, an annotation its own build applies at compile time (kotlin-parcelize); not in the APK and not needed at run time
-dontwarn kotlinx.parcelize.Parcelize

# Classes the emulators' native libraries look up by name (JNI FindClass): R8 cannot see those uses.
# Dolphin's libmain.so JNI_OnLoad caches androidx.core.util.Pair and aborts the :gc process without it.
# Found by scanning every arm64 .so in the APK for class names outside the packages kept above.
-keep class androidx.core.util.Pair { *; }
-keep class androidx.graphics.path.** { *; }

# Game Boy (android/gbalib): LibretroDroid's liblibretrodroid.so reads its Java classes' fields and calls their methods by name (Variable.key,
# GLRetroView callbacks); its GLRetroView observes the lifecycle through @OnLifecycleEvent methods found by reflection.
-keep class com.swordfish.libretrodroid.** { *; }
-keepclassmembers class * { @androidx.lifecycle.OnLifecycleEvent <methods>; }
