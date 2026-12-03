import sys
sys.path.insert(0, '/app')
import asyncio
import httpx
from crous_bot.crous_client import CrousClient

async def run():
    c = CrousClient()
    client = await c.get_client()
    resp = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search')
    import re
    matches = re.findall(r'<script\b[^>]*>(.*?)</script>', resp.text, re.DOTALL)
    for i, m in enumerate(matches):
        cond1 = '" results\' in m
 cond2 = '\items\' in m
 print(f'Match {i}: len={len(m)}, cond1={cond1}, cond2={cond2}')

asyncio.run(run())
