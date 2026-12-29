// Bionic's <sys/system_properties.h> for the arm64 tests: no property is set
#pragma once
#define PROP_VALUE_MAX 92
static inline int __system_property_get(const char *name, char *value) { (void)name; value[0] = 0; return 0; }
