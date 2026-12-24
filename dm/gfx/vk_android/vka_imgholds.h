// 3DECKER-NX: which holders of an image keep img_storage_upgrade (vka_tex.c) from remaking it with storage use. The remake swaps the VkImage inside the vka_img; the old one and its
// views live on while any hold stands (zold), so a hold whose user has already taken the handle does not stand in the way: a readback's (rb), and, with DM_VK_IMG_UPGRADE_HELD=1, a
// present's or frame generation's once its commands are recorded (rec). One still to be recorded does: it reads the VkImage unlocked.
// The rings keep the last three presents' window textures, so with two or three window textures every one of them is always held: a game that writes the window texture from a
// compute shader without NVN's image flag never got the binding (Mortal Kombat 11, player report #561: a 1920x1080 display texture "has no view of shape 0x1 (storage)").
// No Vulkan here: tests/t_android_imgholds.c
#pragma once
// The holds that count
static inline int vkih_blocking(int holds, int rb, int rec, int held_ok) { int n = holds - rb - (held_ok ? rec : 0); return n > 0 ? n : 0; }
// The remake may run now. The binding holds the image once itself; decl: the declared-format remake, which has always taken one more (the present's)
static inline int vkih_may_remake(int holds, int rb, int rec, int held_ok, int decl) { return vkih_blocking(holds, rb, rec, held_ok) <= 1 + (decl != 0); }
