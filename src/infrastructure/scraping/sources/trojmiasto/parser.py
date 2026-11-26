import re
from urllib.parse import urlparse

_IMP_RE = re.compile(r'-imp(\d+)\.html$')

def extract_external_id(url: str) -> str :
    path = urlparse(url).path.rstrip('/')
    m = _IMP_RE.search(path)
    if m:
        return f'imp:{m.group(1)}'
    return f'path:{path}'
