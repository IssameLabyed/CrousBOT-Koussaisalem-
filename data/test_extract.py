import sys
sys.path.insert(0, '/app')
import asyncio
from crous_bot.crous_client import CrousClient

async def run():
    c = CrousClient()
    client = await c.get_client()

    resp1 = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search')
    items1 = c._extract_listings_from_html(resp1.text)
    print('No params items:', len(items1))

    resp2 = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search', params={'bounds': ''})
    items2 = c._extract_listings_from_html(resp2.text)
    print('bounds empty items:', len(items2))

    resp3 = await client.get('https://trouverunlogement.lescrous.fr/tools/48/search', params={'bounds': '1.40_49.30_3.60_48.10'})
    items3 = c._extract_listings_from_html(resp3.text)
    print('IDF bounds items:', len(items3))

    await c.close()

asyncio.run(run())
