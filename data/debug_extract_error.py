import sys
sys.path.insert(0, '/app')
import asyncio
import httpx
import re
import json

async def run():
    async with httpx.AsyncClient(headers={'User-Agent': 'Mozilla/5.0'}) as client:
        resp = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search')
        matches = re.findall(r'<script\b[^>]*>(.*?)</script>', resp.text, re.DOTALL)
        for i, content in enumerate(matches):
            if 'results' in content:
                print(f'Checking match {i}, length {len(content)}')
                try:
                    data = json.loads(content)
                    print('data parsed as json successfully. Keys:', data.keys() if isinstance(data, dict) else type(data))
                    if isinstance(data, dict) and 'body' in data:
                        body = json.loads(data['body'])
                        print('body keys:', body.keys())
                        items = body.get('results', {}).get('items', [])
                        print('Items found:', len(items))
                except Exception as e:
                    print('ERROR parsing match:', type(e), e)

asyncio.run(run())
