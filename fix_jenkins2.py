with open('Jenkinsfile', 'r') as f:
    content = f.read()

# Replace two backslashes followed by backtick with one backslash followed by backtick
# In the file, this appears as \\` (two chars: backslash, backtick)
# But in Python string repr, it shows as \\\\`
old = '\\\\`'
new = '\\`'
count = content.count(old)
content = content.replace(old, new)
print(f'Replacements made: {count}')

with open('Jenkinsfile', 'w') as f:
    f.write(content)
print('Done')