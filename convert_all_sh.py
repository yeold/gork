#!/usr/bin/env python3
# Convert ALL sh ''' blocks to sh """ with escaped $.
import re

with open('Jenkinsfile', 'r') as f:
    content = f.read()

def convert_sh_block(match):
    indent = match.group(1)
    block_content = match.group(2)
    # Escape $ as \\$ but not already escaped \$
    block_content = re.sub(r'(?<!\\)\$(?![{$])', r'\\$', block_content)
    block_content = re.sub(r'(?<!\\)\$\{', r'\\${', block_content)
    # Normalize indentation
    lines = block_content.split('\n')
    min_indent = None
    for l in lines:
        if l.strip():
            indent_len = len(l) - len(l.lstrip())
            if min_indent is None or indent_len < min_indent:
                min_indent = indent_len
    if min_indent and min_indent > 0:
        lines = [l[min_indent:] if l.startswith(' ' * min_indent) else l for l in lines]
    block_content = '\n'.join(lines)
    return indent + 'sh """\n' + indent + block_content + '\n' + indent + '"""'

# Pattern: sh ''' ... ''' (with proper handling of nested quotes)
pattern = r'(\s*)sh \'\'\'\n(.*?)\n\1\'\'\''
new_content = re.sub(pattern, convert_sh_block, content, flags=re.DOTALL)

with open('Jenkinsfile.new', 'w') as f:
    f.write(new_content)

print("Conversion done")