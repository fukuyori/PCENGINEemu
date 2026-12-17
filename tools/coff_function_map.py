"""Match COFF function sections to a linked PE using all non-relocation bytes.

Only unique full matches are accepted. This recovers function ranges, not source
lines or inlined calls; unmatched/folded/ambiguous functions remain unresolved.
"""
import struct


def function_map(executable, object_file):
    pe, obj = executable.read_bytes(), object_file.read_bytes()
    header = struct.unpack_from('<I', pe, 0x3c)[0]
    if pe[header:header+4] != b'PE\0\0' or struct.unpack_from('<H', pe, header+4)[0] != 0x8664:
        raise ValueError('expected x64 PE')
    if struct.unpack_from('<H', obj)[0] != 0x8664:
        raise ValueError('expected x64 COFF')
    count = struct.unpack_from('<H', pe, header+6)[0]
    optional = struct.unpack_from('<H', pe, header+20)[0]
    images = []
    for index in range(count):
        off = header+24+optional+index*40
        virtual_size, rva, size, raw = struct.unpack_from('<IIII', pe, off+8)
        if struct.unpack_from('<I', pe, off+36)[0] & 0x20000000:
            images.append((rva, pe[raw:raw+min(size, virtual_size)]))
    n_sections, table, n_symbols, optional = (struct.unpack_from('<H', obj, 2)[0],
        struct.unpack_from('<I', obj, 8)[0], struct.unpack_from('<I', obj, 12)[0], struct.unpack_from('<H', obj, 16)[0])
    strings = table+n_symbols*18
    sections = {}
    index = 0
    while index < n_symbols:
        off = table+index*18
        raw_name, value, section, kind, storage, auxiliary = struct.unpack_from('<8sIhHBB', obj, off)
        if raw_name[:4] == b'\0'*4:
            start = strings+struct.unpack_from('<I', raw_name, 4)[0]
            name = obj[start:obj.index(b'\0', start)].decode('utf-8', errors='replace')
        else:
            name = raw_name.rstrip(b'\0').decode('utf-8', errors='replace')
        if section > 0 and kind & 0x20:
            sections.setdefault(section, []).append((name, value))
        index += 1+auxiliary
    mapped, rejected = [], {}
    widths = {1: 8, 2: 4, 3: 4, 4: 4, 5: 4, 6: 4, 7: 4, 8: 4, 9: 4, 10: 2, 11: 4}
    for section, functions in sections.items():
        names = {name for name, value in functions}
        if len(names) != 1 or any(value for name, value in functions):
            rejected['non_single_function_section'] = rejected.get('non_single_function_section', 0)+1
            continue
        off = 20+optional+(section-1)*40
        size, raw, reloc = struct.unpack_from('<III', obj, off+16)
        n_reloc = struct.unpack_from('<H', obj, off+32)[0]
        flags = struct.unpack_from('<I', obj, off+36)[0]
        if not flags & 0x20000000 or size < 8 or flags & 0x01000000:
            rejected['non_code_or_tiny_or_extended_relocations'] = rejected.get('non_code_or_tiny_or_extended_relocations', 0)+1
            continue
        data = obj[raw:raw+size]
        mask = bytearray(b'\1'*size)
        valid = True
        for i in range(n_reloc):
            address, symbol, kind = struct.unpack_from('<IIH', obj, reloc+i*10)
            width = widths.get(kind)
            if width is None or address+width > size:
                valid = False
                break
            mask[address:address+width] = b'\0'*width
        if not valid:
            rejected['unsupported_relocation'] = rejected.get('unsupported_relocation', 0)+1
            continue
        chunks = []
        pos = 0
        while pos < size:
            if not mask[pos]:
                pos += 1
                continue
            end = pos+1
            while end < size and mask[end]:
                end += 1
            chunks.append((pos, data[pos:end]))
            pos = end
        anchor_off, anchor = max(chunks, key=lambda p: len(p[1]), default=(0, b''))
        if len(anchor) < 8:
            rejected['weak_anchor'] = rejected.get('weak_anchor', 0)+1
            continue
        hits = []
        for base, image in images:
            pos = image.find(anchor)
            while pos >= 0:
                start = pos-anchor_off
                if start >= 0 and start+size <= len(image) and all(image[start+a:start+a+len(b)] == b for a, b in chunks):
                    hits.append(base+start)
                pos = image.find(anchor, pos+1)
        if len(hits) == 1:
            mapped.append({'function': next(iter(names)), 'rva': hits[0], 'size': size,
                           'compared_bytes': sum(map(len, (b for _, b in chunks))), 'masked_relocation_bytes': size-sum(mask)})
        else:
            reason = 'not_linked_or_changed' if not hits else 'ambiguous'
            rejected[reason] = rejected.get(reason, 0)+1
    mapped.sort(key=lambda f: f['rva'])
    unique = []
    for item in mapped:
        if unique and unique[-1]['rva'] == item['rva'] and unique[-1]['size'] == item['size']:
            unique[-1].setdefault('aliases', []).append(item['function'])
        else:
            unique.append(item)
    for a, b in zip(unique, unique[1:]):
        if a['rva']+a['size'] > b['rva']:
            raise ValueError('non-identical overlapping ranges; cannot assign samples')
    return {'method': 'unique whole COFF section match against executable code; relocation bytes masked',
            'limits': 'function ranges only, no line or inline attribution; ambiguous/changed/unlinked functions rejected',
            'functions': unique, 'rejected': rejected}
