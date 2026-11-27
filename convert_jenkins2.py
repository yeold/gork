#!/usr/bin/env python3
"""
Convert Jenkinsfile parallel stages to use triple-double-quote with escaped $.
Keep options stage as triple-single-quote.
"""
import re

with open('Jenkinsfile', 'r') as f:
    content = f.read()

# Strategy: Replace all sh '''...''' blocks that are inside the packages stage
# with sh """...""" where $ is escaped as \\$

# First, let's find the packages stage and process it
# We'll use a state machine to track where we are

lines = content.split('\n')
output = []
in_packages = False
in_parallel = False
in_sh_block = False
sh_block_lines = []
sh_block_indent = 0

for line in lines:
    # Detect stage boundaries
    if 'stage(\'packages\')' in line:
        in_packages = True
    if in_packages and 'parallel {' in line:
        in_parallel = True
    if in_parallel and line.strip() == '}' and not in_sh_block:
        # Check if this closes parallel (next non-empty line is not a stage)
        in_parallel = False
    if in_packages and not in_parallel and line.strip().startswith('stage(') and 'packages' not in line:
        in_packages = False
    
    # Detect sh ''' blocks in parallel stages
    if in_parallel and line.strip().startswith('sh \'\'\''):
        in_sh_block = True
        sh_block_lines = []
        sh_block_indent = len(line) - len(line.lstrip())
        # Convert opening
        output.append(line.replace('sh \'\'\'', 'sh """'))
        continue
    
    if in_sh_block:
        sh_block_lines.append(line)
        # Check for closing '''
        if line.strip() == '\'\'\'':
            in_sh_block = False
            # Process the block: escape $ signs
            block_content = '\n'.join(sh_block_lines[:-1])  # exclude closing '''
            # Escape $ as \\$ but not \$ (already escaped)
            # Also escape ${ as \\${ 
            block_content = re.sub(r'(?<!\\)\$(?![{$])', r'\\$', block_content)
            block_content = re.sub(r'(?<!\\)\$\{', r'\\${', block_content)
            # Add processed lines
            for bl in block_content.split('\n'):
                output.append(' ' * sh_block_indent + bl)
            # Add closing """
            output.append(' ' * sh_block_indent + '"""')
            sh_block_lines = []
        continue
    
    if not in_sh_block:
        output.append(line)

# Write result
with open('Jenkinsfile.new', 'w') as f:
    f.write('\n'.join(output))

print("Conversion done")