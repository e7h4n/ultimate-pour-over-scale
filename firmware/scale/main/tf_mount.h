// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
// Owned exclusively by the TF writer.
const char *tf_mount(void);
bool tf_unmount(void);
