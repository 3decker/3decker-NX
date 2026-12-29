// The hid service itself, for a nn::hid call of the SDK's that hle_hid.c does not take over (3DECKER-NX). Refused by sm, the SDK's client object stayed null and the next line read it: Super Mario
// Party (SDK 9.4) at sdk+0x3526bc, reports #4415 and #4416. The host's controllers are not here: they are hle_hid.c's. A command that only sets something the host has no such thing for, or
// that asks for a device it never has, succeeds with zeroed output (ok 1); any other is refused as a command the service does not know, and either way the log says its name once.
// Numbers, names, inputs and outputs: https://switchbrew.org/wiki/HID_services. The named lines stay on the phone (Feedback.java KIND_HID); a refused command also writes the line reports
// have always had for this service (hle_sf.c h_sf_Connect)
#pragma once
static const struct { uint16_t cmd; uint8_t ok; const char *name; } g_hid_cmds[] = {
    {0, 0, "CreateAppletResource"}, {1, 0, "ActivateDebugPad"}, {11, 0, "ActivateTouchScreen"}, {21, 0, "ActivateMouse"}, {26, 0, "ActivateDebugMouse"}, {31, 0, "ActivateKeyboard"},
    {32, 1, "SendKeyboardLockKeyEvent"}, {40, 0, "AcquireXpadIdEventHandle"}, {41, 0, "ReleaseXpadIdEventHandle"}, {51, 0, "ActivateXpad"}, {55, 0, "GetXpadIds"},
    {56, 0, "ActivateJoyXpad"}, {58, 0, "GetJoyXpadLifoHandle"}, {59, 0, "GetJoyXpadIds"}, {60, 0, "ActivateSixAxisSensor"}, {61, 0, "DeactivateSixAxisSensor"},
    {62, 0, "GetSixAxisSensorLifoHandle"}, {63, 0, "ActivateJoySixAxisSensor"}, {64, 0, "DeactivateJoySixAxisSensor"}, {65, 0, "GetJoySixAxisSensorLifoHandle"},
    {66, 0, "StartSixAxisSensor"}, {67, 0, "StopSixAxisSensor"}, {68, 0, "IsSixAxisSensorFusionEnabled"}, {69, 0, "EnableSixAxisSensorFusion"},
    {70, 1, "SetSixAxisSensorFusionParameters"}, {71, 0, "GetSixAxisSensorFusionParameters"}, {72, 1, "ResetSixAxisSensorFusionParameters"}, {73, 1, "SetAccelerometerParameters"},
    {74, 0, "GetAccelerometerParameters"}, {75, 1, "ResetAccelerometerParameters"}, {76, 1, "SetAccelerometerPlayMode"}, {77, 0, "GetAccelerometerPlayMode"},
    {78, 1, "ResetAccelerometerPlayMode"}, {79, 1, "SetGyroscopeZeroDriftMode"}, {80, 0, "GetGyroscopeZeroDriftMode"}, {81, 1, "ResetGyroscopeZeroDriftMode"},
    {82, 0, "IsSixAxisSensorAtRest"}, {83, 1, "IsFirmwareUpdateAvailableForSixAxisSensor"}, {84, 0, "EnableSixAxisSensorUnalteredPassthrough"},
    {85, 0, "IsSixAxisSensorUnalteredPassthroughEnabled"}, {86, 0, "StoreSixAxisSensorCalibrationParameter"}, {87, 0, "LoadSixAxisSensorCalibrationParameter"},
    {88, 0, "GetSixAxisSensorIcInformation"}, {89, 0, "ResetIsSixAxisSensorDeviceNewlyAssigned"}, {91, 0, "ActivateGesture"}, {92, 0, "SetGestureOutputRanges"},
    {100, 0, "SetSupportedNpadStyleSet"}, {101, 0, "GetSupportedNpadStyleSet"}, {102, 0, "SetSupportedNpadIdType"}, {103, 0, "ActivateNpad"}, {104, 0, "DeactivateNpad"},
    {106, 0, "AcquireNpadStyleSetUpdateEventHandle"}, {107, 0, "DisconnectNpad"}, {108, 0, "GetPlayerLedPattern"}, {109, 0, "ActivateNpadWithRevision"},
    {120, 0, "SetNpadJoyHoldType"}, {121, 0, "GetNpadJoyHoldType"}, {122, 0, "SetNpadJoyAssignmentModeSingleByDefault"}, {123, 0, "SetNpadJoyAssignmentModeSingle"},
    {124, 0, "SetNpadJoyAssignmentModeDual"}, {125, 0, "MergeSingleJoyAsDualJoy"}, {126, 0, "StartLrAssignmentMode"}, {127, 0, "StopLrAssignmentMode"},
    {128, 0, "SetNpadHandheldActivationMode"}, {129, 0, "GetNpadHandheldActivationMode"}, {130, 0, "SwapNpadAssignment"}, {131, 0, "IsUnintendedHomeButtonInputProtectionEnabled"},
    {132, 0, "EnableUnintendedHomeButtonInputProtection"}, {133, 0, "SetNpadJoyAssignmentModeSingleWithDestination"}, {134, 1, "SetNpadAnalogStickUseCenterClamp"},
    {135, 1, "SetNpadCaptureButtonAssignment"}, {136, 1, "ClearNpadCaptureButtonAssignment"}, {137, 0, "SetNpadGcAnalogStick8bitRawValue"}, {138, 0, "SetSceneIdForPrivateApp"},
    {139, 0, "GetSceneIdForPrivateApp"}, {200, 0, "GetVibrationDeviceInfo"}, {201, 0, "SendVibrationValue"}, {202, 0, "GetActualVibrationValue"},
    {203, 0, "CreateActiveVibrationDeviceList"}, {204, 0, "PermitVibration"}, {205, 0, "IsVibrationPermitted"}, {206, 0, "SendVibrationValues"}, {207, 1, "SendVibrationGcErmCommand"},
    {208, 0, "GetActualVibrationGcErmCommand"}, {209, 1, "BeginPermitVibrationSession"}, {210, 1, "EndPermitVibrationSession"}, {211, 0, "IsVibrationDeviceMounted"},
    {212, 0, "SendVibrationValueInBool"}, {213, 0, "SendVibrationValueInMode"}, {214, 0, "SendVibrationValuesInMode"}, {220, 0, "IsOunceVibrationDeviceMounted"},
    {300, 1, "ActivateConsoleSixAxisSensor"}, {301, 1, "StartConsoleSixAxisSensor"}, {302, 1, "StopConsoleSixAxisSensor"}, {303, 0, "ActivateSevenSixAxisSensor"},
    {304, 0, "StartSevenSixAxisSensor"}, {305, 0, "StopSevenSixAxisSensor"}, {306, 0, "InitializeSevenSixAxisSensor"}, {307, 0, "FinalizeSevenSixAxisSensor"},
    {308, 1, "SetSevenSixAxisSensorFusionStrength"}, {309, 0, "GetSevenSixAxisSensorFusionStrength"}, {310, 0, "ResetSevenSixAxisSensorTimestamp"}, {320, 0, "EnableNpadImu"},
    {321, 0, "DisableNpadImu"}, {400, 1, "IsUsbFullKeyControllerEnabled"}, {401, 1, "EnableUsbFullKeyController"}, {402, 1, "IsUsbFullKeyControllerConnected"}, {403, 0, "HasBattery"},
    {404, 0, "HasLeftRightBattery"}, {405, 0, "GetNpadInterfaceType"}, {406, 0, "GetNpadLeftRightInterfaceType"}, {407, 0, "GetNpadOfHighestBatteryLevel"},
    {408, 0, "GetNpadOfHighestBatteryLevelForJoyRight"}, {500, 0, "GetPalmaConnectionHandle"}, {519, 0, "GetPalmaOperationResult"}, {522, 1, "SetIsPalmaAllConnectable"},
    {523, 1, "SetIsPalmaPairedConnectable"}, {524, 0, "PairPalma"}, {525, 1, "SetPalmaBoostMode"}, {526, 0, "CancelWritePalmaWaveEntry"}, {527, 1, "EnablePalmaBoostMode"},
    {528, 0, "GetPalmaBluetoothAddress"}, {529, 1, "SetDisallowedPalmaConnection"}, {550, 0, "GetGlGrButtonConfigState"}, {1000, 0, "SetNpadCommunicationMode"},
    {1001, 0, "GetNpadCommunicationMode"}, {1002, 1, "SetTouchScreenConfiguration"}, {1003, 1, "IsFirmwareUpdateNeededForNotification"}, {1004, 0, "SetTouchScreenOutputRanges"},
    {1005, 0, "EnableNxTouchScreenEmulationForTouchEnter"}, {2000, 0, "ActivateDigitizer"}, {3110, 0, "InitializeJcms"}, {3111, 0, "FinalizeJcms"}, {3112, 0, "StartJcms"},
    {3113, 0, "StopJcms"}, {3130, 0, "InitializeNmouse"}, {3131, 0, "FinalizeNmouse"}, {3132, 0, "SetNmousePointerRanges"}, {3133, 0, "GetNmousePointerRanges"},
    {3135, 0, "EnableShowingCursor"}, {3136, 0, "SetNmouseButtonConfigJoyLeftJcms"}, {3137, 0, "SetNmouseButtonConfigJoyRightJcms"}, {3138, 0, "SetMergedNmouseSourceTypes"},
    {3139, 0, "InitializeNmouse2"}, {3140, 0, "SetNmousePointerPosition"}, {3141, 0, "EnableNmousePointer"}, {3142, 0, "RestrictNmousePointer"}, {3150, 0, "SetMouseLibraryVersion"},
};
static Result hid_service_answer(unsigned cmd, uint32_t *copy) {
    static _Atomic uint8_t said[sizeof g_hid_cmds / sizeof *g_hid_cmds + 1], refused;   // the last: a command without a name
    (void)copy;
    size_t n = sizeof g_hid_cmds / sizeof *g_hid_cmds, i = 0;
    while (i < n && g_hid_cmds[i].cmd != cmd) i++;
    int ok = i < n && g_hid_cmds[i].ok;
    if (!atomic_exchange(&said[i], 1))
        LOG("hid service: command %u (%s) %s", cmd, i < n ? g_hid_cmds[i].name : "no name known", ok ? "accepted: nothing on the host changes with it" : "is not served: refused");
    if (ok) return RES_OK;
    if (!atomic_exchange(&refused, 1)) LOG("[RED] sf: the game connects to service hid itself, which the host does not serve");
    return 0x1ba0au;   // sf: unknown command
}
