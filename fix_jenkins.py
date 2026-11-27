with open('Jenkinsfile', 'r') as f:
    content = f.read()
content = content.replace('\\\\`', '\\`')
with open('Jenkinsfile', 'w') as f:
    f.write(content)
print('Done')