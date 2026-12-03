import sys
sys.path.insert(0, '/app')
import asyncio
import httpx
import re
import json

def extract_fixed(html):
    for m in re.findall(r'<script\b[^>]*>(.*?)</script>', html, re.DOTALL):
        if 'results' in m and 'status' in m:
            try:
                data = json.loads(m)
                if isinstance(data, dict) and 'body' in data:
                    body = json.loads(data['body'])
                    return body.get('results', {}).get('items', [])
            except Exception as e:
                pass
    return []

async def test():
    async with httpx.AsyncClient(headers={'User-Agent': 'Mozilla/5.0'}) as client:
        resp = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search')
        items = extract_fixed(resp.text)
        print('Extracted items count:', len(items))

asyncio.run(test())
