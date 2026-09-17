#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "version.h"
_Static_assert(USB_BCD_VER == 0x0191, "Expected USB version 1.91");
_Static_assert(ZMK_VERSION == 0x01005b, "Expected launcher version 1.0.91");
int main(void) {
    assert(strcmp(APP_VERSION_STRING, "v1.0.91-cmdleft2") == 0);
    printf("PASS: application %s; USB bcdDevice 0x%04x; launcher 0x%06x\n", APP_VERSION_STRING, USB_BCD_VER, ZMK_VERSION);
}
