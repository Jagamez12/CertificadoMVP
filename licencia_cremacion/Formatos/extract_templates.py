import os, zipfile, json, re, sys
root = os.path.dirname(__file__)
result = {}
for fname in os.listdir(root):
    if fname.lower().endswith('.docx'):
        path = os.path.join(root, fname)
        try:
            with zipfile.ZipFile(path) as z:
                with z.open('word/document.xml') as f:
                    xml = f.read().decode('utf-8')
                    texts = re.findall(r'<w:t[^>]*>(.*?)</w:t>', xml, flags=re.DOTALL)
                    plain = ' '.join(texts)
                    result[fname] = plain
        except Exception as e:
            result[fname] = f'ERROR: {e}'
print(json.dumps(result, ensure_ascii=False, indent=2))
