#!/usr/bin/env python3
"""
Convert Jenkinsfile parallel stages from triple-single-quote to triple-double-quote
with escaped $ signs.
"""
import re

with open('Jenkinsfile', 'r') as f:
    content = f.read()

# Find all sh '''...''' blocks in the packages stage (after line 82)
# We need to be careful to only convert the parallel stages, not the options stage

# Split the content into lines
lines = content.split('\n')
in_packages = False
in_parallel = False
new_lines = []

for i, line in enumerate(lines):
    # Detect entering packages stage
    if 'stage(\'packages\')' in line:
        in_packages = True
    # Detect entering parallel block
    if in_packages and 'parallel {' in line:
        in_parallel = True
    # Detect exiting parallel block (but not nested stages)
    if in_parallel and line.strip() == '}' and i+1 < len(lines) and 'stage(' not in lines[i+1]:
        # Check if this closes the parallel block
        pass
    
    # Convert sh ''' to sh """ for parallel stages
    if in_parallel and line.strip().startswith('sh \'\'\''):
        # This is a sh ''' block in parallel - convert to sh """
        line = line.replace('sh \'\'\'', 'sh """')
        # Also need to escape $ signs in the content
        # But we'll do that in a second pass
    
    # Convert closing ''' to """
    if in_parallel and line.strip() == '\'\'\'':
        line = line.replace('\'\'\'', '"""')
    
    new_lines.append(line)

# Now we need to escape $ signs in the triple-double-quote blocks
# This is complex - let's do a different approach: rewrite the whole file
# using the known-working format from the earliest commits

content2 = '\n'.join(new_lines)

# Write intermediate
with open('Jenkinsfile.tmp', 'w') as f:
    f.write(content2)

print("First pass done")