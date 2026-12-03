import sys
sys.path.insert(0, '/app')
import asyncio
import httpx
import re
from crous_bot.crous_client import DEFAULT_HEADERS

async def run():
    url = 'https://trouverunlogement.lescrous.fr/tools/48/search'
    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        resp = await client.get(url)
        print('Status code:', resp.status_code)
        print('Content length:', len(resp.text))
        scripts = re.findall(r'<script\b[^>]*>(.*?)</script>', resp.text, re.DOTALL)
        print('Scripts count:', len(scripts))
        for i, s in enumerate(scripts):
            if 'results' in s or 'items' in s:
                print(f'Script {i} contains results/items, len={len(s)}')
                print(s[:300])

asyncio.run(run())
