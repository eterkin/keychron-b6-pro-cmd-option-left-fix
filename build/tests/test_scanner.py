#!/usr/bin/env python3
"""Compile and exercise the actual scanner/debouncer with simulated GPIO reads.
Usage: python3 test_scanner.py ZMK_ROOT [--scanner FILE] [--order zephyr|identity|reverse]
No keyboard or Zephyr runtime is accessed. Requires a host C compiler.
"""
import os
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

parser=argparse.ArgumentParser()
parser.add_argument('repo',type=Path)
parser.add_argument('--scanner',type=Path)
parser.add_argument('--order',choices=['zephyr','identity','reverse'],default='zephyr')
args=parser.parse_args()
repo=args.repo.resolve()
scanner=args.scanner or repo / 'app/module/drivers/kscan/kscan_gpio_matrix.c'
s = scanner.read_text()
# Extract verbatim functions, not a reimplementation of the scan/ghost algorithm.
indexes = s[s.index('static int state_index_rc('):s.index('static int kscan_matrix_set_all_outputs(')]
scan = s[s.index('static inline bool check_more_than_one('):s.index('static void kscan_matrix_work_handler(')]
debounce = (repo / 'app/module/lib/zmk_debounce/debounce.c').read_text().replace('#include <zmk/debounce.h>', '')
header = (repo / 'app/module/include/zmk/debounce.h').read_text().replace('#pragma once', '').replace('#include <zephyr/sys/util.h>', '')
stubs = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#define BIT(n) (1U << (n))
#define BIT_MASK(n) (BIT(n)-1U)
#define BUILD_ASSERT(c, m) _Static_assert(c, m)
#define __ASSERT(c, ...) assert(c)
#define LOG_ERR(...) ((void)0)
#define LOG_DBG(...) ((void)0)
#define CONFIG_SHIELD_KEYCHRON_B6_US_N 1
#define CONFIG_USB_DEVICE_VID 0x3434
#define CONFIG_USB_DEVICE_PID 0x076B
#define CONFIG_EN_FIX_CAPS_ALT_DEL 1
#define USE_INTERRUPTS 1
#define KSCAN_ROW2COL 0
#define KSCAN_COL2ROW 1
#define GPIO_OUTPUT 1
#define GPIO_INPUT 0
struct device { void *data; const void *config; const char *name; };
struct gpio_dt_spec { const struct device *port; int pin; };
struct kscan_gpio { struct gpio_dt_spec spec; int index; };
struct kscan_gpio_list { struct kscan_gpio *gpios; int len; };
struct kscan_gpio_port_state { int unused; };
static uint32_t physical[18], sensed[18];
static bool reported[8][18], mac_mode = true;
static int active_col, downs[8][18], ups[8][18], scans;
bool fix_caps_alt_del_en, fix_ctrl_shift_tab_en, fix_option_cmd_left;
uint8_t caps_alt_del_pressed, ctrl_shift_tab_pressed;
bool keyboard_os_is_mac(void) { return mac_mode; }
static int gpio_pin_configure_dt(const struct gpio_dt_spec *p, int f) { return 0; }
static int gpio_pin_set_dt(const struct gpio_dt_spec *p, int v) { if (v) active_col=p->pin; return 0; }
static int kscan_gpio_pin_get(const struct kscan_gpio *g, struct kscan_gpio_port_state *s) {
    return !!(sensed[active_col] & BIT(g->index));
}
static void kscan_matrix_interrupt_enable(const struct device *d) {}
static void kscan_matrix_read_continue(const struct device *d) {}
'''
sort_source=(repo/'zephyr/lib/libc/minimal/source/stdlib/qsort.c').read_text()
sort_source=sort_source.replace('#include <zephyr/sys/util.h>', '')
sort_source=sort_source.replace('void qsort_r(', 'void zephyr_qsort_r(').replace('void qsort(', 'void zephyr_qsort(')
sort_support=r'''
static void byteswp(void *a, void *b, size_t size) {
    unsigned char *x=a,*y=b;
    while(size--) { unsigned char tmp=*x; *x++=*y; *y++=tmp; }
}
'''
# Pull the actual equal-port comparator/sort wrapper from the driver support.
sort_wrapper=(repo/'app/module/drivers/kscan/kscan_gpio.c').read_text()
sort_wrapper=sort_wrapper[sort_wrapper.index('static int compare_ports('):sort_wrapper.index('int kscan_gpio_pin_get(')]
sort_wrapper=sort_wrapper.replace('qsort(', 'zephyr_qsort(')
structs = r'''
struct kscan_matrix_data {
    struct kscan_gpio_list inputs;
    struct zmk_debounce_state *matrix_state;
    uint32_t *rows;
    void (*callback)(const struct device *, uint32_t, uint32_t, bool);
};
struct kscan_matrix_config {
    struct kscan_gpio_list outputs;
    size_t rows, cols;
    int diode_direction;
};
static struct {
    struct zmk_debounce_config debounce_config;
    uint32_t debounce_scan_period_ms;
} user_debounce = {{5,5},1};
static uint8_t slow_poll;
'''
harness = r'''
static struct kscan_gpio inputs[8], outputs[18];
static struct zmk_debounce_state states[144];
static uint32_t raw[18];
static void event(const struct device *d, uint32_t r, uint32_t c, bool pressed) {
    if (pressed) { assert(!reported[r][c]); downs[r][c]++; }
    else { ups[r][c]++; }
    reported[r][c] = pressed;
}
static struct kscan_matrix_config config = {{outputs,18},8,18,KSCAN_COL2ROW};
static struct kscan_matrix_data data = {{inputs,8},states,raw,event};
static struct device dev = {&data,&config,"simulated"};
// Electrical oracle: with unselected columns floating and no diodes, any
// connected rows/columns conduct. Compute closure independently of firmware.
static void step(void) {
    memcpy(sensed, physical, sizeof(sensed));
    bool changed;
    do {
        changed=false;
        for (int a=0;a<18;a++) for (int b=0;b<18;b++) {
            if (sensed[a] & sensed[b]) {
                uint32_t both=sensed[a] | sensed[b];
                if (sensed[a]!=both || sensed[b]!=both) changed=true;
                sensed[a]=sensed[b]=both;
            }
        }
    } while(changed);
    assert(kscan_matrix_read(&dev)==0);
    // Model the queued event consumer between completed scans. Modifier
    // recognition intentionally does not run synchronously inside callback.
    fix_option_cmd_left=reported[3][10] && reported[6][17];
    scans++;
}
static void settle(void) { for(int i=0;i<16;i++) step(); }
static void key(int r,int c,bool on) {
    if(on) physical[c]|=BIT(r); else physical[c]&=~BIT(r);
    settle();
}
static void clear(void) {
    memset(physical,0,sizeof(physical)); settle();
    for(int r=0;r<8;r++) for(int c=0;c<18;c++) assert(!reported[r][c]);
    memset(downs,0,sizeof(downs)); memset(ups,0,sizeof(ups));
    mac_mode=true;
}
static void mods(int order) {
    if(order) { key(6,17,true); key(3,10,true); }
    else { key(3,10,true); key(6,17,true); }
    assert(reported[3][10] && reported[6][17]);
}
int main(void) {
    for(int i=0;i<8;i++) {inputs[i].index=i;inputs[i].spec.port=&dev;}
    SORT_INPUTS
    printf("Input row order:");for(int i=0;i<8;i++) printf(" %d",inputs[i].index);puts("");
    for(int i=0;i<18;i++) { outputs[i].index=i; outputs[i].spec.pin=i; }
    int cases=0;
    // Every physical matrix switch individually, including non-key positions.
    for(int r=0;r<8;r++) for(int c=0;c<18;c++) {
        clear(); key(r,c,true); assert(reported[r][c]); key(r,c,false); cases++;
    }
    int perms[6][3]={{0,1,2},{0,2,1},{1,0,2},{1,2,0},{2,0,1},{2,1,0}};
    for(int page=0;page<2;page++) for(int order=0;order<2;order++) for(int p=0;p<6;p++) {
        clear(); mods(order);
        int rr[3]={3,6,page?6:3}, cc[3]={10,17,page?10:17};
        key(rr[2],cc[2],true);
        assert(reported[3][17]); assert(!reported[6][10]);
        assert(downs[3][17]==1 && downs[6][10]==0);
        settle(); assert(downs[3][17]==1);
        for(int k=0;k<3;k++) key(rr[perms[p][k]],cc[perms[p][k]],false);
        for(int r=0;r<8;r++) for(int c=0;c<18;c++) assert(!reported[r][c]);
        if(!page) assert(downs[6][10]==0); // No phantom Page Down on release.
        cases++;
    }
    // Existing known-working right/left modifier and arrow combinations.
    for(int rightmods=0;rightmods<2;rightmods++) for(int right=0;right<2;right++) {
        if(!rightmods && !right) continue;
        clear();
        if(rightmods) { key(4,0,true);key(2,9,true); } else mods(0);
        key(right?7:3,17,true); assert(reported[right?7:3][17]); cases++;
    }
    clear();mac_mode=false;mods(0);key(3,17,true);
    assert(!reported[3][17] && !reported[6][10]); cases++;
    // Extra keys present before entering the ambiguity must not be exempted.
    for(int r=0;r<8;r++) for(int c=0;c<18;c++) {
        if((r==3||r==6)&&(c==10||c==17)) continue;
        clear();mods(0);key(r,c,true);key(3,17,true);
        assert(!reported[3][17] && !reported[6][10]); cases++;
    }
    // Once Left is reported, unrelated presses must not invent Page Down.
    clear();mods(0);key(3,17,true);key(0,1,true);
    assert(reported[3][17] && !reported[6][10]);
    key(0,1,false);key(3,17,false);assert(!reported[3][17]);cases++;
    // Contact bounce shorter than the press threshold must not emit either corner.
    clear();mods(0);
    for(int i=0;i<10;i++){physical[17]|=BIT(3);step();physical[17]&=~BIT(3);step();}
    assert(!reported[3][17] && !reported[6][10]);
    key(3,17,true);assert(reported[3][17]);cases++;
    // Simultaneous ambiguous startup must retain ghost protection.
    clear();physical[10]=BIT(3);physical[17]=BIT(6)|BIT(3);settle();
    assert(!reported[3][17] && !reported[6][10]);cases++;
    clear();
    printf("PASS: %d scanner scenarios; %d actual scan/debounce cycles; no stuck keys\n",cases,scans);
}
'''
orders={'zephyr':'kscan_gpio_list_sort_by_port(&data.inputs);',
        'identity':'/* no sort */',
        'reverse':'for(int i=0;i<8;i++) inputs[i].index=7-i;'}
harness=harness.replace('SORT_INPUTS',orders[args.order])
with tempfile.TemporaryDirectory(prefix='b6pro-scanner-test-') as td:
    generated=Path(td)/'scanner_test.c'
    generated.write_text(stubs+'\n'+sort_support+'\n'+sort_source+'\n'+sort_wrapper+'\n'+header+'\n'+debounce+'\n'+structs+'\n'+indexes+'\n'+scan+'\n'+harness)
    binary=Path(td)/'scanner_test'
    subprocess.run([os.environ.get('CC','cc'),'-std=c11','-Wall','-Wextra','-Wno-unused-parameter','-Wno-sign-compare','-Wno-unused-function','-fsanitize=undefined','-g',str(generated),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=30)
