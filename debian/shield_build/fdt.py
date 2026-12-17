"""Bounded read-only FIT/DTB property parsing for payload comparison."""
import struct


def properties(path):
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Unexpectedly large FIT/DTB")
    data = path.read_bytes()
    if len(data) < 40:
        raise ValueError('Truncated FDT header')
    magic, total, start, strings_at, _, _, _, _, strings_size, structure_size = struct.unpack_from(">10I", data)
    if (magic != 0xD00DFEED or total > len(data) or total < 40 or
            start < 40 or strings_at < 40 or start + structure_size > total or
            strings_at + strings_size > total):
        raise ValueError("Invalid FDT header")
    strings = data[strings_at:strings_at + strings_size]
    cursor, stack, result = start, [], {}
    end_structure = start + structure_size
    finished = False
    while cursor < start + structure_size:
        if cursor + 4 > end_structure:
            raise ValueError('Truncated FDT token')
        token = struct.unpack_from(">I", data, cursor)[0]
        cursor += 4
        if token == 1:
            end = data.index(0, cursor, end_structure)
            stack.append(data[cursor:end].decode())
            cursor = (end + 4) & ~3
        elif token == 2:
            if not stack:
                raise ValueError('Unbalanced FDT nodes')
            stack.pop()
        elif token == 3:
            if not stack or cursor + 8 > end_structure:
                raise ValueError('Truncated FDT property')
            size, offset = struct.unpack_from(">II", data, cursor)
            cursor += 8
            if cursor + size > end_structure or offset >= len(strings):
                raise ValueError('FDT property outside declared bounds')
            name = strings[offset:strings.index(0, offset)].decode()
            result[("/" + "/".join(stack[1:]), name)] = data[cursor:cursor + size]
            cursor = (cursor + size + 3) & ~3
        elif token == 4:
            continue
        elif token == 9:
            if stack:
                raise ValueError('Unclosed FDT nodes')
            finished = True
            break
        else:
            raise ValueError("Invalid FDT token")
    if not finished:
        raise ValueError('Missing FDT end token')
    return result

