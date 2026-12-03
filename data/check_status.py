import sys
sys.path.insert(0, '/app')
import asyncio
from crous_bot.crous_client import CrousClient

async def run():
    c = CrousClient()
    items_idf = await c.fetch_available_listings(bounds='1.40_49.30_3.60_48.10')
    print('IDF items count:', len(items_idf))
    for it in items_idf:
        print('  IDF:', it.get('id'), it.get('residence', {}).get('label'))

    items_empty = await c.fetch_available_listings(bounds='')
    print('Empty bounds items count:', len(items_empty))
    for it in items_empty[:5]:
        print('  All:', it.get('id'), it.get('residence', {}).get('label'))
    await c.close()

asyncio.run(run())
