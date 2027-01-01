package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** 3DECKER-NX: TurnipMode on the JVM: which drivers are Turnip, and one TU_DEBUG line with a game option's flushall. Prints "ok" or throws */
public final class TurnipModeJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    public static void main(String[] args) {
        check(TurnipMode.isTurnip("Turnip_A6xx_A7xx_P1-Fix", "Turnip Peanuts Native", "Mesa", "vulkan.ad0xxx.so"), "Alliance-Sky");
        check(TurnipMode.isTurnip("Turnip a6xx UBWC v3 (Mesa 27.0-devel)", "", "Mesa", "libvulkan_freedreno.so"), "seph1709");
        check(TurnipMode.isTurnip("T30", "PurpleVK 26.3", "Mesa", "vulkan.adreno.so"), "Mr. Purple");
        check(TurnipMode.isTurnip("Driver", "", "", "libvulkan_freedreno.so"), "by its library");
        check(!TurnipMode.isTurnip("Qualcomm 819", "Adreno driver", "Qualcomm", "vulkan.adreno.so"), "Qualcomm");
        check(!TurnipMode.isTurnip("Mesa PanVK", "for Mali", "Mesa", "libvulkan_panfrost.so"), "PanVK");

        List<String> env = new ArrayList<>(List.of("DM_A=1"));
        TurnipMode.merge(env, null);
        check(env.equals(List.of("DM_A=1")), "no mode: nothing");
        TurnipMode.merge(env, "rm -rf");
        check(env.equals(List.of("DM_A=1")), "an unknown mode: nothing");
        TurnipMode.merge(env, "sysmem");
        check(env.equals(List.of("DM_A=1", "TU_DEBUG=sysmem")), "alone: " + env);

        env = new ArrayList<>(List.of("DM_VK_TU_FLUSHALL=1", "TU_DEBUG=flushall", "DM_B=2"));
        TurnipMode.merge(env, "noubwc");
        check(env.equals(List.of("DM_VK_TU_FLUSHALL=1", "DM_B=2", "TU_DEBUG=flushall,noubwc")), "with flushall: " + env);
        TurnipMode.merge(env, "noubwc");
        check(env.get(env.size() - 1).equals("TU_DEBUG=flushall,noubwc"), "no flag twice: " + env);
        // Super Mario Galaxy's option (DM_VK_TU_SYSMEM, recommended on the Adreno 830) asks for sysmem; a render mode the player picks replaces it
        env = new ArrayList<>(List.of("DM_VK_TU_SYSMEM=1", "TU_DEBUG=sysmem"));
        TurnipMode.merge(env, "gmem");
        check(env.equals(List.of("DM_VK_TU_SYSMEM=1", "TU_DEBUG=gmem")), "gmem replaces the option's sysmem: " + env);
        // DOOM Eternal's (DM_VK_TU_NOUBWC, recommended on the Adreno 840) stays beside the mode the player picks
        env = new ArrayList<>(List.of("DM_VK_TU_NOUBWC=1", "TU_DEBUG=noubwc"));
        TurnipMode.merge(env, "sysmem");
        check(env.equals(List.of("DM_VK_TU_NOUBWC=1", "TU_DEBUG=noubwc,sysmem")), "sysmem beside the option's noubwc: " + env);
        env = new ArrayList<>(List.of("TU_DEBUG=flushall,sysmem"));
        TurnipMode.merge(env, "noubwc");
        check(env.equals(List.of("TU_DEBUG=flushall,sysmem,noubwc")), "another mode keeps it: " + env);
        env = new ArrayList<>(List.of("TU_DEBUG=gmem"));
        TurnipMode.merge(env, "sysmem");
        check(env.equals(List.of("TU_DEBUG=sysmem")), "sysmem replaces gmem: " + env);
        // the measured choice is no TU_DEBUG flag: a line of its own, with the other flags kept and a forced way dropped
        env = new ArrayList<>(List.of("DM_A=1"));
        TurnipMode.merge(env, "profiled");
        check(env.equals(List.of("DM_A=1", "TU_AUTOTUNE_ALGO=profiled")), "profiled alone: " + env);
        env = new ArrayList<>(List.of("TU_DEBUG=flushall,sysmem"));
        TurnipMode.merge(env, "profiled");
        check(env.equals(List.of("TU_AUTOTUNE_ALGO=profiled", "TU_DEBUG=flushall")), "profiled drops sysmem: " + env);
        env = new ArrayList<>(List.of("TU_DEBUG=gmem"));
        TurnipMode.merge(env, "profiled");
        check(env.equals(List.of("TU_AUTOTUNE_ALGO=profiled")), "no empty TU_DEBUG: " + env);
        check(TurnipMode.label("profiled").contains("profiled"), "its short value");
        check(TurnipMode.LABELS.length == TurnipMode.MODES.length + 1, "a label each, and the driver's default");
        System.out.println("ok");
    }
}
