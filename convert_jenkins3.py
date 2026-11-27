#!/usr/bin/env python3
# Convert ALL sh ''' blocks in parallel stages to sh """ with escaped $.
import re

with open('Jenkinsfile', 'r') as f:
    content = f.read()

# Find the packages stage and everything after it until the end of parallel
packages_start = content.find("stage('packages')")
if packages_start == -1:
    print("ERROR: packages stage not found")
    exit(1)

# Find the opening brace of packages stage
brace_pos = content.find('{', packages_start)
if brace_pos == -1:
    print("ERROR: packages stage brace not found")
    exit(1)

# Find the parallel { inside packages
parallel_start = content.find('parallel {', brace_pos)
if parallel_start == -1:
    print("ERROR: parallel block not found")
    exit(1)

# Find the matching closing brace for parallel
brace_count = 1
pos = parallel_start + len('parallel {')
while pos < len(content) and brace_count > 0:
    if content[pos] == '{':
        brace_count += 1
    elif content[pos] == '}':
        brace_count -= 1
    pos += 1

parallel_end = pos - 1

before_parallel = content[:parallel_start]
parallel_content = content[parallel_start:parallel_end+1]
after_parallel = content[parallel_end+1:]

print("Parallel block: {} to {}".format(parallel_start, parallel_end))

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

pattern = r'(\s*)sh \'\'\'\n(.*?)\n\1\'\'\''
parallel_content = re.sub(pattern, convert_sh_block, parallel_content, flags=re.DOTALL)

new_content = before_parallel + parallel_content + after_parallel

with open('Jenkinsfile.new', 'w') as f:
    f.write(new_content)

print("Conversion done")