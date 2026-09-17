#!/usr/bin/env python3
"""Verify application-only UF2 identity/layout and agreement with ELF and BIN.
Usage: python verify_image.py KNOWN_GOOD BUILD_ZEPHYR_DIR [BASELINE_ZEPHYR_DIR]
Requires pyelftools (the Zephyr build environment already has it).
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
from elftools.elf.elffile import ELFFile

APP_START, APP_END = 0x1000, 0xD4000
FAMILY = 0xADA52840

def sha(b): return hashlib.sha256(b).hexdigest()

def uf2(path):
    blob = Path(path).read_bytes()
    assert blob and len(blob) % 512 == 0
    count = len(blob)//512
    blocks = {}
    numbers = set()
    for offset in range(0,len(blob),512):
        block=blob[offset:offset+512]
        m0,m1,flags,address,size,number,total,family=struct.unpack_from('<8I',block)
        assert (m0,m1)==(0x0A324655,0x9E5D5157)
        assert struct.unpack_from('<I',block,508)[0]==0x0AB16F30
        assert flags==0x2000 and family==FAMILY
        assert size==256 and address%256==0 and total==count
        assert number not in numbers and 0<=number<count
        assert APP_START<=address<address+size<=APP_END
        assert address not in blocks
        numbers.add(number); blocks[address]=block[32:32+size]
    addresses=sorted(blocks)
    assert addresses==list(range(APP_START,APP_START+count*256,256))
    # Require conventional sequential file order as used by the known-good UF2.
    for number,address in enumerate(addresses):
        assert struct.unpack_from('<I',blob,number*512+12)[0]==address
        assert struct.unpack_from('<I',blob,number*512+20)[0]==number
    payload=b''.join(blocks[a] for a in addresses)
    sp,reset=struct.unpack_from('<II',payload)
    assert 0x20000000<=sp<=0x20040000 and sp%8==0
    assert reset&1 and APP_START<=reset-1<APP_START+len(payload)
    return payload,dict(sha256=sha(blob),bytes=len(blob),blocks=count,
        payload_sha256=sha(payload),start=hex(APP_START),end_exclusive=hex(APP_START+len(payload)),
        family=hex(FAMILY),initial_sp=hex(sp),reset_vector=hex(reset))

known_good=Path(sys.argv[1]); build=Path(sys.argv[2])
known,known_result=uf2(known_good)
assert known_result['sha256']=='b13e5c82545de4247189c179955aae9dae58cf2a0d267ca82cdfdda27f1eb18a'
payload,result=uf2(build/'zmk.uf2')
bin_data=(build/'zmk.bin').read_bytes()
assert payload[:len(bin_data)]==bin_data
assert not any(payload[len(bin_data):]) # Zephyr UF2 padding only.
conf=(build/'.config').read_text()
expected={
 'SHIELD_KEYCHRON_B6_US_N':'y','USB_DEVICE_VID':'0x3434','USB_DEVICE_PID':'0x076B',
 'BT_DIS_PNP_VID':'0x3434','BT_DIS_PNP_PID':'0x076B','ADAPATIVE_NKRO':'y',
 'EN_FIX_CAPS_ALT_DEL':'y','BT_DIS_FW_REV_STR':'"v1.0.91-cmdleft2"','SOC_NRF52840_QIAA':'y','ZMK_USB':'y','ZMK_BLE':'y',
 'ZMK_NRF_24G':'y','ZMK_NRF_24G_ECB':'y','BT_BAS':'y','ZMK_BATTERY':'y',
 'ZMK_BATTERY_REPORTING':'y','USE_DT_CODE_PARTITION':'y','FLASH_LOAD_OFFSET':'0x1000',
 'FLASH_LOAD_SIZE':'0xd3000','BUILD_OUTPUT_UF2':'y','BUILD_OUTPUT_UF2_FAMILY_ID':'"0xada52840"'}
for key,value in expected.items(): assert f'CONFIG_{key}={value}\n' in conf,key
assert '# CONFIG_ZMK_BLE_CLEAR_BONDS_ON_START is not set' in conf
assert '# CONFIG_BOOTLOADER_MCUBOOT is not set' in conf
with (build/'zmk.elf').open('rb') as f:
    elf=ELFFile(f)
    assert elf['e_machine']=='EM_ARM' and elf.elfclass==32 and elf.little_endian
    segments=[]
    covered=set()
    for segment in elf.iter_segments():
        if segment['p_type']!='PT_LOAD' or segment['p_filesz']==0: continue
        start=segment['p_paddr']; end=start+segment['p_filesz']
        assert APP_START<=start<end<=APP_END, (hex(start),hex(end))
        # objcopy fills alignment gaps with 0xFF; compare every actual allocated
        # section to its physical load address instead of ELF segment padding.
        for section in elf.iter_sections():
            if not section['sh_flags'] & 2 or section['sh_type']=='SHT_NOBITS': continue
            if not segment.section_in_segment(section): continue
            address=start+section['sh_addr']-segment['p_vaddr']
            offset=address-APP_START
            assert section.data()==payload[offset:offset+section['sh_size']],section.name
            covered.update(range(offset,offset+section['sh_size']))
        segments.append({'start':hex(start),'end_exclusive':hex(end)})
    assert all(value==0xFF for offset,value in enumerate(bin_data) if offset not in covered)
    symbols=elf.get_section_by_name('.symtab')
    names={s.name for s in symbols.iter_symbols()}
    for name in ('fix_caps_alt_del_check','keyboard_os_is_mac','fix_option_cmd_left',
                 'bt_bas_set_battery_level_fix','zmk_kscan_process_msgq'):
        assert name in names,name
    result['elf_load_segments']=segments
# Locate real USB device descriptor records, not arbitrary VID/PID strings.
def descriptors(data):
    found=[]
    for offset in range(len(data)-18):
        if data[offset:offset+2]==b'\x12\x01' and data[offset+7] in (8,16,32,64):
            vid,pid,bcd=struct.unpack_from('<HHH',data,offset+8)
            if vid==0x3434:
                found.append(dict(address=hex(APP_START+offset),vid=hex(vid),pid=hex(pid),bcdDevice=hex(bcd)))
    return found
result['usb_descriptors']=descriptors(payload)
known_result['usb_descriptors']=descriptors(known)
assert result['usb_descriptors'] and all(d['pid']=='0x76b' for d in result['usb_descriptors'])
assert b'B6N_v1.0' in payload and b'v1.0.91-cmdleft2' in payload
result['binary_bytes']=len(bin_data)
result['binary_sha256']=sha(bin_data)
result['checked_config']=expected
if len(sys.argv)>3:
    baseline=Path(sys.argv[3])
    base_config=(baseline/'.config').read_text() if (baseline/'.config').exists() else (baseline/'build.config').read_text()
    expected_config=base_config.replace('CONFIG_BT_DIS_FW_REV_STR="v1.0.1"','CONFIG_BT_DIS_FW_REV_STR="v1.0.91-cmdleft2"')
    def config_values(text):
        return [line for line in text.splitlines() if line.startswith(('CONFIG_', '# CONFIG_'))]
    assert config_values(expected_config)==config_values(conf)
    assert (baseline/'zephyr.dts').read_bytes()==(build/'zephyr.dts').read_bytes()
    result['v1_config_identical_except_firmware_version']=True
    result['v1_devicetree_identical']=True
print(json.dumps({'known_good':known_result,'experimental':result,
 'verified_no_writes_to':['MBR [0x0,0x1000)','settings [0xD4000,0xF4000)',
                         'bootloader [0xF4000,0x100000)','UICR'],
 'limitations':'Static image checks and host simulation, not on-device runtime validation.'},indent=2))
